"""WebAuthn/passkey ES256 challenge & assertion verification using cryptography.

Zero extra dependencies (reuses cryptography already installed with mcp).
Enforces:
- User Present (UP, bit 0x01) AND User Verified (UV, bit 0x04) authenticator flags
- Exact RP ID SHA-256 hash match
- Exact Origin allowlist match
- Exact single-use server-generated challenge match (SHA-256 stored at rest)
- ECDSA P-256 (ES256) signature verification over authenticatorData || SHA-256(clientDataJSON)
- Monotonic sign_count replay/clone check
"""

from __future__ import annotations

import base64
from datetime import timedelta, timezone
import hashlib
import json
import struct
from uuid import UUID

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import generate_opaque_token, hash_token, utc_now
from app.config import settings
from app.models import WebAuthnChallenge, WebAuthnCredential

CHALLENGE_TTL_SECONDS = 120
FLAG_USER_PRESENT = 0x01
FLAG_USER_VERIFIED = 0x04


class WebAuthnError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def _b64url_decode(value: str) -> bytes:
    padding = "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode(value + padding)


def _is_expired(expires_at) -> bool:
    exp = expires_at if expires_at.tzinfo is not None else expires_at.replace(tzinfo=timezone.utc)
    return exp <= utc_now()


def issue_webauthn_challenge(
    db: Session,
    *,
    user_id: UUID,
    purpose: str,
    confirmation_id: UUID | None = None,
    cart_hash: str | None = None,
    total_amount=None,
) -> tuple[str, WebAuthnChallenge]:
    if purpose not in ("register", "approve_high_value"):
        raise ValueError(f"Invalid WebAuthn challenge purpose: {purpose}")

    plaintext = generate_opaque_token()
    now = utc_now()
    row = WebAuthnChallenge(
        user_id=user_id,
        purpose=purpose,
        confirmation_id=confirmation_id,
        cart_hash=cart_hash,
        total_amount=total_amount,
        challenge_hash=hash_token(plaintext),
        created_at=now,
        expires_at=now + timedelta(seconds=CHALLENGE_TTL_SECONDS),
    )
    db.add(row)
    db.flush()
    return plaintext, row


def register_es256_credential(
    db: Session,
    *,
    user_id: UUID,
    challenge: str,
    credential_id: str,
    public_key_pem: str,
) -> WebAuthnCredential:
    ch_row = db.scalar(
        select(WebAuthnChallenge)
        .where(
            WebAuthnChallenge.challenge_hash == hash_token(challenge.strip()),
            WebAuthnChallenge.purpose == "register",
        )
        .with_for_update()
    )
    if ch_row is None or ch_row.user_id != user_id:
        raise WebAuthnError("WEBAUTHN_INVALID", "Invalid or unauthorized registration challenge")
    if ch_row.consumed_at is not None:
        raise WebAuthnError("WEBAUTHN_REPLAY", "Registration challenge already used")
    if _is_expired(ch_row.expires_at):
        raise WebAuthnError("WEBAUTHN_EXPIRED", "Registration challenge expired")

    try:
        key = serialization.load_pem_public_key(public_key_pem.encode("utf-8"))
    except Exception as exc:
        raise WebAuthnError("WEBAUTHN_INVALID", "Invalid public key PEM") from exc
    if not isinstance(key, ec.EllipticCurvePublicKey) or not isinstance(key.curve, ec.SECP256R1):
        raise WebAuthnError("WEBAUTHN_INVALID", "Only ES256 (P-256) public keys are supported")

    ch_row.consumed_at = utc_now()
    cred = WebAuthnCredential(
        user_id=user_id,
        credential_id=credential_id.strip(),
        public_key_pem=public_key_pem.strip(),
        sign_count=0,
    )
    db.add(cred)
    db.flush()
    return cred


def verify_high_value_assertion(
    db: Session,
    *,
    user_id: UUID,
    confirmation_id: UUID,
    cart_hash: str,
    total_amount,
    credential_id: str,
    client_data_json_b64: str,
    authenticator_data_b64: str,
    signature_b64: str,
) -> WebAuthnCredential:
    """Verify a WebAuthn ES256 assertion bound to user, confirmation, cart hash, and total."""
    try:
        client_data_bytes = _b64url_decode(client_data_json_b64)
        auth_data_bytes = _b64url_decode(authenticator_data_b64)
        sig_bytes = _b64url_decode(signature_b64)
        client_data = json.loads(client_data_bytes.decode("utf-8"))
    except Exception as exc:
        raise WebAuthnError("WEBAUTHN_INVALID", "Malformed WebAuthn assertion payload") from exc

    if client_data.get("type") != "webauthn.get":
        raise WebAuthnError("WEBAUTHN_INVALID", "Invalid clientData type")

    origin = str(client_data.get("origin") or "")
    if origin not in set(settings.parsed_webauthn_allowed_origins()):
        raise WebAuthnError("WEBAUTHN_ORIGIN_INVALID", "Disallowed WebAuthn origin")

    challenge_str = str(client_data.get("challenge") or "")
    if not challenge_str:
        raise WebAuthnError("WEBAUTHN_INVALID", "Missing WebAuthn challenge")

    ch_row = db.scalar(
        select(WebAuthnChallenge)
        .where(
            WebAuthnChallenge.challenge_hash == hash_token(challenge_str),
            WebAuthnChallenge.purpose == "approve_high_value",
        )
        .with_for_update()
    )
    if ch_row is None or ch_row.user_id != user_id:
        raise WebAuthnError("WEBAUTHN_INVALID", "Invalid or unauthorized WebAuthn challenge")
    if ch_row.consumed_at is not None:
        raise WebAuthnError("WEBAUTHN_REPLAY", "WebAuthn challenge already consumed")
    if _is_expired(ch_row.expires_at):
        raise WebAuthnError("WEBAUTHN_EXPIRED", "WebAuthn challenge expired")
    if (
        ch_row.confirmation_id != confirmation_id
        or ch_row.cart_hash != cart_hash
        or ch_row.total_amount != total_amount
    ):
        raise WebAuthnError("WEBAUTHN_MISMATCH", "Challenge does not match confirmation/cart/total")

    if len(auth_data_bytes) < 37:
        raise WebAuthnError("WEBAUTHN_INVALID", "authenticatorData too short")

    rp_id_hash = auth_data_bytes[:32]
    expected_rp_hash = hashlib.sha256(settings.webauthn_rp_id.encode("utf-8")).digest()
    if rp_id_hash != expected_rp_hash:
        raise WebAuthnError("WEBAUTHN_RP_INVALID", "RP ID hash mismatch")

    flags = auth_data_bytes[32]
    if not (flags & FLAG_USER_PRESENT) or not (flags & FLAG_USER_VERIFIED):
        raise WebAuthnError("WEBAUTHN_UV_REQUIRED", "Authenticator User Present and User Verified flags required")

    sign_count = struct.unpack(">I", auth_data_bytes[33:37])[0]

    cred = db.scalar(
        select(WebAuthnCredential)
        .where(
            WebAuthnCredential.credential_id == credential_id.strip(),
            WebAuthnCredential.user_id == user_id,
            WebAuthnCredential.revoked_at.is_(None),
        )
        .with_for_update()
    )
    if cred is None:
        raise WebAuthnError("WEBAUTHN_INVALID", "WebAuthn credential not found for user")

    if cred.sign_count > 0 and sign_count <= cred.sign_count:
        raise WebAuthnError("WEBAUTHN_REPLAY", "WebAuthn sign_count did not advance")

    public_key = serialization.load_pem_public_key(cred.public_key_pem.encode("utf-8"))
    signed_data = auth_data_bytes + hashlib.sha256(client_data_bytes).digest()
    try:
        assert isinstance(public_key, ec.EllipticCurvePublicKey)
        public_key.verify(sig_bytes, signed_data, ec.ECDSA(hashes.SHA256()))
    except InvalidSignature as exc:
        raise WebAuthnError("WEBAUTHN_INVALID", "WebAuthn signature verification failed") from exc

    ch_row.consumed_at = utc_now()
    cred.sign_count = sign_count
    db.flush()
    return cred
