import assert from "node:assert/strict";
import test from "node:test";
import {
  base64UrlDecode,
  base64UrlEncode,
  createPasskeyCredential,
  getPasskeyAssertion,
  isWebAuthnSupported,
  spkiDerToPem,
} from "../src/webauthn.ts";

test("base64UrlEncode and base64UrlDecode round-trip binary bytes without padding", () => {
  const input = new Uint8Array([0, 1, 251, 252, 253, 254, 255, 62, 63]);
  const encoded = base64UrlEncode(input);
  assert.equal(encoded.includes("="), false);
  assert.equal(encoded.includes("+"), false);
  assert.equal(encoded.includes("/"), false);

  const decoded = base64UrlDecode(encoded);
  assert.deepEqual(Array.from(decoded), Array.from(input));
});

test("base64UrlDecode handles unpadded URL-safe strings", () => {
  const raw = new TextEncoder().encode("twiggy-genie-challenge-1");
  const encoded = base64UrlEncode(raw);
  assert.deepEqual(Array.from(base64UrlDecode(encoded)), Array.from(raw));
});

test("spkiDerToPem wraps DER bytes with standard PEM headers and 64-char lines", () => {
  const der = new Uint8Array(91);
  for (let i = 0; i < der.length; i += 1) {
    der[i] = i;
  }
  const pem = spkiDerToPem(der.buffer);
  const lines = pem.split("\n");
  assert.equal(lines[0], "-----BEGIN PUBLIC KEY-----");
  assert.equal(lines[lines.length - 1], "-----END PUBLIC KEY-----");
  for (let i = 1; i < lines.length - 1; i += 1) {
    assert.ok(lines[i].length <= 64);
  }
});

test("isWebAuthnSupported returns false in non-browser environment", () => {
  assert.equal(isWebAuthnSupported(), false);
});

test("createPasskeyCredential fails closed when WebAuthn is unsupported (no mock fallback)", async () => {
  await assert.rejects(
    () =>
      createPasskeyCredential({
        challenge: base64UrlEncode(new Uint8Array(32)),
        rpId: "localhost",
        userId: "user-1",
        userEmail: "alice@example.com",
      }),
    /WebAuthn is not supported/,
  );
});

test("getPasskeyAssertion fails closed when WebAuthn is unsupported (no mock fallback)", async () => {
  await assert.rejects(
    () =>
      getPasskeyAssertion({
        challenge: base64UrlEncode(new Uint8Array(32)),
        rpId: "localhost",
      }),
    /WebAuthn is not supported/,
  );
});

test("createPasskeyCredential and getPasskeyAssertion serialize WebAuthn fields with Base64URL", async () => {
  const origWindow = globalThis.window;
  const origNavigator = globalThis.navigator;

  const rawId = new Uint8Array([10, 20, 30, 40, 255]).buffer;
  const spki = new Uint8Array([48, 89, 48, 19, 6, 7]).buffer;
  const clientDataJSON = new TextEncoder().encode('{"type":"webauthn.get"}').buffer;
  const authenticatorData = new Uint8Array([1, 2, 3, 4, 5]).buffer;
  const signature = new Uint8Array([9, 8, 7, 6]).buffer;
  const userHandle = new TextEncoder().encode("uid-123").buffer;

  let createOpts = null;
  let getOpts = null;

  Object.defineProperty(globalThis, "window", {
    configurable: true,
    value: { PublicKeyCredential: function PublicKeyCredential() {} },
  });
  Object.defineProperty(globalThis, "navigator", {
    configurable: true,
    value: {
      credentials: {
        create: async (opts) => {
          createOpts = opts;
          return { rawId, response: { getPublicKey: () => spki } };
        },
        get: async (opts) => {
          getOpts = opts;
          return { rawId, response: { clientDataJSON, authenticatorData, signature, userHandle } };
        },
      },
    },
  });

  try {
    assert.equal(isWebAuthnSupported(), true);

    const challenge = base64UrlEncode(new Uint8Array([1, 2, 3, 4]));
    const created = await createPasskeyCredential({
      challenge,
      rpId: "localhost",
      userId: "uid-123",
      userEmail: "alice@example.com",
    });
    assert.equal(created.credential_id, base64UrlEncode(rawId));
    assert.equal(created.public_key_pem, spkiDerToPem(spki));
    assert.equal(createOpts.publicKey.authenticatorSelection.userVerification, "required");
    assert.deepEqual(createOpts.publicKey.pubKeyCredParams, [{ type: "public-key", alg: -7 }]);

    const assertion = await getPasskeyAssertion({ challenge, rpId: "localhost" });
    assert.equal(getOpts.publicKey.userVerification, "required");
    assert.equal(assertion.credential_id, base64UrlEncode(rawId));
    assert.equal(assertion.client_data_json, base64UrlEncode(clientDataJSON));
    assert.equal(assertion.authenticator_data, base64UrlEncode(authenticatorData));
    assert.equal(assertion.signature, base64UrlEncode(signature));
    assert.equal(assertion.user_handle, base64UrlEncode(userHandle));
  } finally {
    if (origWindow === undefined) delete globalThis.window;
    else Object.defineProperty(globalThis, "window", { configurable: true, value: origWindow });
    if (origNavigator === undefined) delete globalThis.navigator;
    else Object.defineProperty(globalThis, "navigator", { configurable: true, value: origNavigator });
  }
});
