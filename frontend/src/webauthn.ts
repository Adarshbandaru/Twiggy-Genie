/**
 * Browser-side WebAuthn (ES256 / P-256) helpers.
 * Uses real navigator.credentials APIs with ZERO mock/fallback paths.
 */

export function isWebAuthnSupported(): boolean {
  return (
    typeof window !== "undefined" &&
    typeof window.PublicKeyCredential !== "undefined" &&
    typeof navigator !== "undefined" &&
    typeof navigator.credentials?.create === "function" &&
    typeof navigator.credentials?.get === "function"
  );
}

export function base64UrlEncode(buffer: ArrayBuffer | Uint8Array): string {
  const bytes = buffer instanceof Uint8Array ? buffer : new Uint8Array(buffer);
  let binary = "";
  for (let i = 0; i < bytes.byteLength; i += 1) {
    binary += String.fromCharCode(bytes[i]);
  }
  return btoa(binary).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/g, "");
}

export function base64UrlDecode(value: string): Uint8Array<ArrayBuffer> {
  const normalized = value.replace(/-/g, "+").replace(/_/g, "/");
  const padded = normalized + "=".repeat((4 - (normalized.length % 4)) % 4);
  const binary = atob(padded);
  const out = new Uint8Array(new ArrayBuffer(binary.length));
  for (let i = 0; i < binary.length; i += 1) {
    out[i] = binary.charCodeAt(i);
  }
  return out;
}

export function spkiDerToPem(der: ArrayBuffer): string {
  const bytes = new Uint8Array(der);
  let binary = "";
  for (let i = 0; i < bytes.byteLength; i += 1) {
    binary += String.fromCharCode(bytes[i]);
  }
  const b64 = btoa(binary);
  const lines = b64.match(/.{1,64}/g) || [];
  return `-----BEGIN PUBLIC KEY-----\n${lines.join("\n")}\n-----END PUBLIC KEY-----`;
}

export interface CreatedPasskey {
  credential_id: string;
  public_key_pem: string;
}

export async function createPasskeyCredential(params: {
  challenge: string;
  rpId: string;
  userId: string;
  userEmail: string;
}): Promise<CreatedPasskey> {
  if (!isWebAuthnSupported()) {
    throw new Error("WebAuthn is not supported in this browser. Passkey registration cannot continue.");
  }

  const encoder = new TextEncoder();
  const credential = (await navigator.credentials.create({
    publicKey: {
      challenge: base64UrlDecode(params.challenge),
      rp: { name: "Twiggy Genie", id: params.rpId },
      user: {
        id: encoder.encode(params.userId),
        name: params.userEmail,
        displayName: params.userEmail,
      },
      pubKeyCredParams: [{ type: "public-key", alg: -7 }], // ES256 (P-256)
      authenticatorSelection: {
        userVerification: "required",
        residentKey: "preferred",
      },
      timeout: 60000,
      attestation: "none",
    },
  })) as PublicKeyCredential | null;

  if (!credential) {
    throw new Error("Passkey creation was cancelled or returned no credential.");
  }

  const response = credential.response as AuthenticatorAttestationResponse;
  if (typeof response.getPublicKey !== "function") {
    throw new Error("Browser does not expose SPKI public key bytes (getPublicKey).");
  }
  const spki = response.getPublicKey();
  if (!spki) {
    throw new Error("Authenticator did not return an ES256 public key.");
  }

  return {
    credential_id: base64UrlEncode(credential.rawId),
    public_key_pem: spkiDerToPem(spki),
  };
}

export interface SerializedWebAuthnAssertion {
  credential_id: string;
  client_data_json: string;
  authenticator_data: string;
  signature: string;
  user_handle: string | null;
}

export async function getPasskeyAssertion(params: {
  challenge: string;
  rpId: string;
}): Promise<SerializedWebAuthnAssertion> {
  if (!isWebAuthnSupported()) {
    throw new Error("WebAuthn is not supported in this browser. High-value approval cannot proceed.");
  }

  const credential = (await navigator.credentials.get({
    publicKey: {
      challenge: base64UrlDecode(params.challenge),
      rpId: params.rpId,
      userVerification: "required",
      timeout: 60000,
    },
  })) as PublicKeyCredential | null;

  if (!credential) {
    throw new Error("Passkey assertion was cancelled by the user.");
  }

  const response = credential.response as AuthenticatorAssertionResponse;
  return {
    credential_id: base64UrlEncode(credential.rawId),
    client_data_json: base64UrlEncode(response.clientDataJSON),
    authenticator_data: base64UrlEncode(response.authenticatorData),
    signature: base64UrlEncode(response.signature),
    user_handle: response.userHandle ? base64UrlEncode(response.userHandle) : null,
  };
}
