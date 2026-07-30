# P0.1 Scope — Move user key custody to a client wallet

**Goal.** The user's signing key must live **client-side and never reach the server**, so
that a "user signature" on an AP2 mandate is cryptographically the user's. This is the
foundation the rest of the trust model (IntentMandate delegation, cart approval,
non-repudiation) depends on.

## Current state (code-grounded)
Good news — most plumbing exists:
- The frontend **already signs SD-JWT mandates/credentials in the browser**
  (`ap2_frontend_updated/app.js`: `signJWT`, `signWithKey`, `pemToJWK` via `crypto.subtle`).
- `POST /api/v1/users/register` (public-key-only) **already exists**
  (`routes/users.py`), and the server verifies user signatures against the registered
  public key (`auth.py::DIDAuth`).

Three violations to fix:
1. **Server generates the private key** — `POST /users/generate-keys` (labeled "DEMO
   ONLY") mints the keypair server-side and **returns the private key** over HTTP.
2. **Browser stores the private key extractable** — app.js saves `private_key` PEM in
   `localStorage` (XSS-exposable) and re-imports it to sign.
3. **Server holds/uses the key** — `generate-keys` also writes `test_keys.json`, and
   `multi_agent_a2a.py` **signs the intent mandate server-side** using
   `test_keys[user_did]["private_key"]`.

Also: `/users/register` does **not** derive/store the user's `did:key` (unlike
`generate-keys`), so it's incomplete for the wallet flow.

## Target design
- Browser **generates** a non-extractable ECDSA P-256 key (`crypto.subtle.generateKey`,
  `extractable:false` for the private key), keeps it as a `CryptoKey` in **IndexedDB**,
  and **exports only the public key**.
- Browser registers via `/users/register` (public key only) → server derives + returns
  the `did:key`.
- Browser signs the IntentMandate/requests with the non-extractable `CryptoKey`.
- The server **never receives, stores, or logs a private key**.

## Concrete changes

### Frontend (`ap2_frontend_updated/app.js`)
- New `generateWallet()`: `crypto.subtle.generateKey({name:'ECDSA',namedCurve:'P-256'},
  extractable=false-for-private, ['sign'])`; store the `CryptoKey` in IndexedDB; export
  the public key (`exportKey('spki')` → PEM/JWK).
- Register via `POST /users/register` with `{user_id, public_key}`; store the returned DID.
- Adapt signing helpers to sign with the **CryptoKey** (not an imported PEM) — mostly a
  parameter swap in `signJWT`/`signWithKey`.
- **Remove**: the `generate-keys` call and the `localStorage` private-key storage.

### Server (`ap2_payment_processor_complete`)
- `routes/users.py::register_user`: derive `did:key` from the submitted public key
  (`DIDManager.generate_did_from_public_key`), store `did` + `did_document`, **return the DID**.
- `routes/users.py::generate_keys_and_register`: gate behind `ALLOW_SERVER_KEYGEN`
  (default off). When off: refuse (or 403) and never write `test_keys.json`.
- **Close the server-signing leak**: in `multi_agent_a2a.py` (and the stream path), stop
  auto-signing the intent mandate from `test_keys.json`. Require a **client-signed
  IntentMandate** submitted via `/api/v1/mandates/intent` (the browser signs it with the
  wallet key). Keep the auto path only under `ALLOW_SERVER_KEYGEN` (dev).

## Verification
- The private key appears in **no** server request/response/DB/log: grep server logs +
  network for `private_key` → none after onboarding.
- A mandate signed by the non-extractable `CryptoKey` **verifies server-side** against the
  registered public key (existing `DIDAuth`/mandate verification).
- Live: complete `/a2a/process` (or the frontend flow) end-to-end using a wallet-generated
  key, with the server never seeing the private key.

## Non-goals
Hardware wallet / passkey, key backup & recovery, cross-device sync. IndexedDB
non-extractable keys are **device-bound** — losing the device loses the key (recovery is a
separate, later concern).

## Effort / risk
M–L. Risk is to the **live demo's onboarding** (frontend + the `/a2a/process` auto-intent
path both change). A `ALLOW_SERVER_KEYGEN` dev flag keeps the old server-keygen path
working for quick demos while the wallet path is the default.

## Decisions (LOCKED 2026-07-30)
1. **Key persistence:** non-extractable `CryptoKey` in **IndexedDB** (device-bound; key
   material never readable, even by XSS).
2. **Server keygen path:** keep `generate-keys` behind **`ALLOW_SERVER_KEYGEN`** (default
   OFF at target; kept ON during transition so the demo keeps working). Off ⇒ refuse +
   never write `test_keys.json`/return a private key.
3. **Intent mandate:** **client-signed by default** (browser signs + submits to
   `/mandates/intent`); the server-auto path stays only under `ALLOW_SERVER_KEYGEN`.

## Implementation order (safe first)
- **Step 1 (server, non-breaking):** `/users/register` derives + stores + returns the
  `did:key`; add `ALLOW_SERVER_KEYGEN` (default ON during transition) gating
  `generate-keys` + the `/a2a/process` server-side intent signing. Unit/live verifiable.
- **Step 2 (frontend):** `generateWallet()` (IndexedDB non-extractable) → register via
  `/users/register`; sign the IntentMandate in-browser; drop `generate-keys` +
  `localStorage` key storage.
- **Step 3:** flip `ALLOW_SERVER_KEYGEN` OFF as the default; verify the private key never
  reaches the server end-to-end.

## Progress
- **Step 1 (server): DONE + live-verified** (commit `d2f2c50`). `/users/register` derives
  the `did:key`; `ALLOW_SERVER_KEYGEN` gates keygen + `/a2a` server-side intent signing.
- **Design PROVEN end-to-end** with browser-parity crypto (`ap2_frontend_updated/wallet_reference.mjs`,
  Node `crypto.subtle`): non-extractable keygen → `/users/register` → in-wallet-signed
  IntentMandate SD-JWT → **server verified it** (`l2_verified:true`) — server never saw a
  private key. `node wallet_reference.mjs` reproduces it against a running processor.
- **Step 2 (frontend) building blocks: DONE + non-breaking** (`app.js`): `signJWT`/`signRawBody`
  now accept a `CryptoKey` (PEM still works); added `generateWallet()` + IndexedDB helpers
  (`walletDB/Put/Get`, `exportPublicKeyPem`), mirrored from the proven reference.

### Step 2 remaining wiring (needs a browser to smoke-test)
In the registration handler (currently `fetch(.../users/generate-keys...)`):
1. Replace the `generate-keys` call with `const w = await generateWallet(userId);`.
2. Store the **CryptoKey** as the signing key: `userKeys[userId] = { did:w.did, user_id:userId,
   private_key:w.privateKey /* CryptoKey */, public_key:w.publicKeyPem, did_document:w.did_document, ... }`.
   All signing already funnels through `signJWT`/`signRawBody`, which now accept the CryptoKey.
3. Persistence: a `CryptoKey` can't go in `localStorage`. In `saveKeys`/`loadKeys`, persist the
   key via `walletPut`/`walletGet` (IndexedDB) and keep the rest of the metadata in localStorage.
Then **Step 3**: set `ALLOW_SERVER_KEYGEN=false` and confirm a full run with the server never
seeing a private key.
