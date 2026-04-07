# UCP Flows — How It All Works (Narrative)

This document walks through every UCP flow in plain language.
There are **6 flows** in this project. All share the same registration step and
product catalog. The difference is what happens after the user selects (or the agent selects) a product.

**Two-server architecture.** The Merchant Server (port 8081) owns the product catalog and
checkout sessions. The Payment Processor (port 8080) owns AP2 mandates, fraud scoring, and
the Global Payments call. The Credential Issuer (port 8082) is a mock bank that issues
SD-JWT PaymentCredentials. The browser talks to the Merchant for catalog browsing and checkout;
the Merchant calls the Processor internally at completion time. The browser calls the
Processor directly only for registration and mandate creation (AP2 flow).

---

## The 6 Flows at a Glance

| # | Flow | Transport | Verifiable Intent? | Credential layer |
|---|---|---|---|---|
| 1 | AP2 — Autonomous Shopping | SSE + LangGraph + internal A2A | Not yet (planned) | W3C VC + real ECDSA mandates |
| 2 | UCP REST | Direct REST to Merchant | No — user acts directly | L1 PaymentCredential verified |
| 3 | UCP A2A | Via A2A message bus → Merchant | No — user acts directly | L1 PaymentCredential verified |
| 4 | UCP + AP2 | REST to Merchant + mandates to Processor | Yes — full chain, Immediate Mode (user = agent) | Full VI chain |
| 5 | UCP + Agent | SSE + agent browses UCP catalog, signs with own key | **Yes — full chain, Autonomous Mode (user ≠ agent)** | Full VI chain |

**Why VI only applies to Flows 4 and 5:** Verifiable Intent answers "was an agent authorised to act on the user's behalf?" Flows 2 and 3 have no agent delegation — the user acts directly. AP2 — Autonomous Shopping has autonomous agent decision-making but uses its own W3C VC + ECDSA system rather than the Mastercard VI SD-JWT format. Flows 4 and 5 implement the VI chain. Flow 4 is Immediate Mode (user signs L3 in browser). Flow 5 is Autonomous Mode — the user delegates to the agent via `cnf.jwk` and the agent signs L3 server-side.

---

## Verifiable Credentials, Mandates, and Verifiable Intent

Before walking through each flow it helps to understand these three terms precisely.

### Verifiable Credential (VC)

A credential issued by an authority that proves a **fact about the holder**:
- "This user has a valid Visa card" — issued by a bank
- "This person is over 18" — issued by a government

The credential is signed by the issuer. The holder presents it. The verifier checks the
signature. The holder is *described* by the credential but doesn't do anything beyond presenting it.

In this project, the **L1 PaymentCredential** is the VC. The mock bank signs an SD-JWT
containing payment claims (card number, expiry, CVV, network). The Merchant verifies the
bank's ECDSA signature before trusting any card detail.

### Mandate

A signed authorisation for a **specific action**, created by the delegating party:
- "I authorise my agent to buy White Running Shoes for up to $97.19" — signed by the user

A mandate is *transactional* and typically single-use. It answers not "who are you" but
"what are you allowed to do."

In this project, **L2 IntentMandate** is the user's authorisation to their agent.
**L3a PaymentMandate** and **L3b CheckoutMandate** are the agent's execution proofs —
"I acted within my L2 authorisation, on this specific transaction."

### Verifiable Intent (VI)

The **Mastercard framework** (launched March 2026, co-developed with Google) that chains
VCs and Mandates together into a cryptographically verifiable delegation proof:

```
L1 (Bank → User)         VC:  "User has a Visa card, holder key = user's public key"
L2 (User → Agent)   Mandate:  "Agent may buy X ≤ $Y, agent key = agent's public key"
L3a (Agent → Network) Mandate: "Agent executed payment as transaction_id"
L3b (Agent → Merchant) Mandate: "Agent completed checkout session cs_..., same act"
```

Cross-reference: `sha256(L3a.transaction_id) == L3b.checkout_hash` — proves the payment
and checkout mandates refer to the same transaction, preventing split attacks.

**Simple analogy:**
- VC = passport (who you are)
- Mandate = power of attorney (what you're authorised to do)
- VI = the legal framework that makes the chain enforceable and verifiable

---

## Before Any Flow: User Registration

### Does UCP require a cryptographic identity?

**For UCP + AP2 — yes, by protocol design.**
AP2 mandates are bound to a `user_did`. The intent mandate and cart mandate both carry the
DID as the identity of who authorised the purchase. Without a DID there is no mandate, and
without a mandate there is no AP2 flow.

**For UCP REST and UCP A2A — the spec leaves authentication to the deployment.**
The UCP specification defines a `UCP-Agent` header for caller identification. It has two forms:

- `UCP-Agent: did="did:key:z..."` — cryptographically verifiable (DID encodes the public key)
- `UCP-Agent: profile="https://myagent.example.com/.well-known/ucp"` — identification by URL, not cryptographically verified

**What we chose.** We require a registered DID and a valid ECDSA signature on every
mutating request across all flows. This is stronger than what the spec mandates for
UCP REST and A2A, and equal to what AP2 requires.

**What the user does:** Enters a user ID (e.g. "alice") and clicks Register.

**What happens:** The browser sends the user ID to the Payment Processor
(`POST /api/v1/users/generate-keys`). The Processor generates an ECDSA P-256 key pair
and derives a `did:key:z...` — a self-describing identifier that encodes the public key
directly into the identifier string. Anyone with the DID can derive the public key and
verify signatures — no central directory needed.

The private key is returned to the browser and stored in memory and localStorage.

### L1 Credential Issuance (AP2 flow only)

After registration, in the AP2 flow, the browser immediately calls the Credential Issuer
(mock bank at port 8082) to get an SD-JWT PaymentCredential:

```
POST :8082/credentials/issue
{ user_did, max_amount: 500000, public_key_jwk: { kty:"EC", crv:"P-256", x, y } }
```

The bank issues an SD-JWT where each payment claim (card number, expiry, CVV, network)
is individually selectively-disclosable. The JWT payload includes `cnf.jwk` — the user's
public key as a key confirmation claim (RFC 7800). This anchors L1 to the holder's key
and enables the L2 delegation.

---

## What a Checkout Session Actually Is

This applies to all UCP flows. The session is created and stored entirely inside the
**Merchant Server** process — in a plain Python dictionary in memory
(`checkout_sessions: Dict[str, dict] = {}`). If the Merchant Server restarts, all sessions
are gone. The Payment Processor never touches the checkout session directly.

### What the merchant trusts from the caller — and what it does not

The Merchant computes totals from its own line item prices. It does not accept totals from
the caller. Even a manipulated total from the browser is ignored — the Merchant recalculates
from raw prices. The session's totals are authoritative because the Merchant owns the numbers.

### Three validation layers

**Layer 1 — Caller identity** — runs on the Merchant on every POST/PUT before any
session logic. `enforce_ucp_auth()` verifies the ECDSA signature in `X-Signature` against
the raw request body bytes, using the public key decoded directly from the `did:key` string.
No database lookup needed. If this fails: HTTP 401 immediately.

**Layer 2 — Session structure** — Pydantic validates the request shape. The Merchant
generates the session ID, computes totals, sets status. Fast and cannot fail for business
reasons.

**Layer 3 — Credentials, mandates, fraud, and payment** — runs on the Processor only when
the Merchant calls `/payments/authorize` at completion. This is where the credential chain
is verified (AP2 flow), the fraud engine scores the transaction, and Global Payments is called.

---

## AP2 — Autonomous Shopping

The default flow. The user types a natural language intent (e.g., "buy running shoes under
$100") instead of picking a product. A LangGraph agent backed by Google Vertex AI / Gemini
runs autonomously — it interprets the intent, searches the catalog, compares options, and
selects a product. Each step streams back to the browser via Server-Sent Events (SSE) from
`POST /api/v1/agents/orchestrate-stream` on the Processor.

After the LangGraph steps, the shopping agent sends an A2A message to the merchant agent
internally. The merchant agent chains to fraud scoring and payment — all server-side.

**Why VI matters here most.** This is the canonical Verifiable Intent use case — a fully
autonomous agent making purchase decisions without a human in the loop is exactly who
Mastercard designed VI for. However, this flow currently uses placeholder mandate signatures
(`ucp_sig_...`) rather than real SD-JWT mandates. Integrating VI here requires server-side
agent key management (the LangGraph agent needs its own DID and key pair, not browser
Web Crypto). This is a known gap and a planned next step.

---

## Flow 2 — UCP REST

**The simplest path.** Two calls to the Merchant: create a session, complete it. No mandate
chain. No A2A server. The browser talks directly to the Merchant Server.

### Step 1 — Browse the Catalog

`POST /api/v1/ucp/catalog/search` on the Merchant. Products returned in UCP draft spec
format with prices in minor units (integer cents — $89.99 → `8999`).

### Step 2 — Create a Checkout Session

`POST /api/v1/ucp/checkout-sessions` on the Merchant, signed with `X-Signature`.
The Merchant verifies the ECDSA signature, generates session ID `cs_...`, computes totals,
sets status to `ready_for_complete`.

### Step 3 — Complete the Session

`POST /api/v1/ucp/checkout-sessions/{id}/complete` on the Merchant, signed.
The payment body now includes the SD-JWT PaymentCredential (L1):

```json
{
  "payment": {
    "handler": "ap2",
    "modality": "human_not_present",
    "payment_credential": "<SD-JWT L1>"
  }
}
```

The Merchant:
1. Verifies the L1 ECDSA signature against the bank's public key (fetched from :8082, cached)
2. Checks that all disclosed claim hashes are in the JWT's `_sd` array
3. Extracts `card_number`, `exp_month`, `exp_year`, `cvv`, `card_network`
4. Calls the Processor's `/payments/authorize` with `verified_payment` (the extracted claims)

The Processor runs fraud scoring (base score, no AP2 reduction), routes to VISA via
`payment_network_agent`, and calls Global Payments with the verified card details.

---

## Flow 3 — UCP A2A

**Same outcome as UCP REST, but messages travel through the A2A Server** (port 9000).
The browser sends typed `dev.ucp.checkout.*` messages; the A2A server maps them to
Merchant REST calls. Useful for demonstrating how agents or systems can speak a message
protocol rather than knowing REST URL structure.

The SD-JWT PaymentCredential is included in the `body` of the A2A complete message and
forwarded transparently to the Merchant for the same verification as in UCP REST.

**Signature note:** The A2A server does not hold the user's private key, so `X-Signature`
is not forwarded. The Merchant logs a warning and allows the request (A2A compat path).

---

## Flow 4 — UCP + AP2 (Full Verifiable Intent)

**The full flow.** This adds the complete Verifiable Intent credential chain on top of UCP
checkout. Three cryptographic layers are built, verified, and cross-referenced before
any payment is attempted.

This is the flow relevant to autonomous AI agents. An agent buying on behalf of a user
needs to show cryptographic proof of authorisation before the purchase, not just claim
it did afterward. VI is that proof.

### Registration + L1 Credential

Same as above plus L1 credential issuance from the mock bank.

### Step 0 — Catalog Discovery

`POST /api/v1/ucp/catalog/lookup` on the Merchant with the selected product ID.
Returns the canonical product record — the authoritative title and price used in the
mandate chain. Must be the lookup result, not a cached summary.

### Step 1 — Discovery

`GET /.well-known/ucp` on the Merchant. Verifies the `dev.ucp.shopping.ap2_mandate`
capability is present before proceeding.

### Step 2 — Session Activation with AP2 Mode

`POST /api/v1/ucp/checkout-sessions` with `ap2_mode: true`. The Merchant creates the
session and signs a `checkoutSignature` (HMAC-SHA256 over session state) that binds
the mandate chain to this exact session. Returned alongside session ID and totals.

### Step 3 — Checkout Signature Received

The browser stores the `checkoutSignature`. It anchors mandates to this specific session
state. If the session were altered (different price, different product), the signature
would not match.

### Step 4 — Fraud Preview

`GET .../fraud-preview` → Merchant → Processor. Shows fraud score with and without AP2
before the user commits. Typically: 0.45 without AP2, 0.35 with AP2 (−10% reduction).

### Step 5 — L2 IntentMandate (user signs in browser)

The browser builds a real SD-JWT in Web Crypto:

```
vct = "IntentMandate"
iss = "did:key:zAlice..."
l1_sd_hash = sha256(L1 JWT token part)   ← chains back to L1
cnf.jwk = user's public key              ← agent key delegation
_sd = [ hash(intent), hash(max_amount), hash(currency) ]
Signature: ECDSA P-256 by user's private key
```

Sent to `POST /api/v1/ucp/mandates/intent` on the Processor.
The Processor verifies the ES256 signature against the user's did:key,
checks the `_sd` hashes, and stores the SD-JWT as the mandate's signature value.
Returns `{ l2_verified: true }`.

**This is where the user formally delegates to their agent:** *"I authorise
my agent to buy White Running Shoes for up to $97.19."*

The cart mandate is created separately with the exact line items, linked to the intent mandate ID.

### Step 6 — Attach Mandates to Session

`PUT .../ap2-mandate` on the Merchant. Stores the mandate IDs on the session.
The Merchant does not re-fetch mandates here — full chain validation happens at completion.

### Step 7 — L3 Mandates + Completion

The browser generates a `transaction_id` (UUID) and builds two more SD-JWTs:

**L3a PaymentMandate** — signed by user/agent:
```
vct = "PaymentMandate"
l2_sd_hash = sha256(L2 JWT token part)  ← chains back to L2
_sd = [ hash(transaction_id), hash(amount), hash(currency) ]
```

**L3b CheckoutMandate** — signed by user/agent:
```
vct = "CheckoutMandate"
l2_sd_hash = sha256(L2 JWT token part)
_sd = [ hash(checkout_hash = sha256(transaction_id)), hash(session_id) ]
```

The `checkout_hash = sha256(transaction_id)` is the cross-reference that binds L3a to L3b.

All four documents are sent in the `/complete` request.

**Merchant verification (sessions.py):**
1. Verifies L1 against bank public key → extracts card details
2. Resolves user's public key from `did:key` in session's UCP-Agent header
3. Verifies L3b signature → checks `session_id` matches → extracts `checkout_hash`
4. Forwards L1 details, L2, L3a, and `l3b_checkout_hash` to Processor

**Processor verification (ucp_checkout.py + mandate_verifier.py):**
1. Re-validates AP2 mandate chain from DB
2. Decodes L2 → extracts `cnf.jwk` (agent public key)
3. Verifies L3a ES256 signature using agent key → extracts `transaction_id`
4. Verifies cross-reference: `sha256(transaction_id) == l3b_checkout_hash` ✓
5. Runs fraud engine with valid mandate → score reduced ~10%
6. Routes to VISA via `payment_network_agent` → calls Global Payments

**Response:** Order confirmed with authorization code, fraud score reduction, and subtotal + tax breakdown.

---

## Flow 5 — UCP + Agent (Autonomous Verifiable Intent)

**The complete Mastercard VI autonomous demo.** Combines Flow 4's mandate chain with AP2 — Autonomous Shopping's
AI autonomy — but using real UCP checkout and real agent key delegation (not Immediate Mode).

The key distinction from Flow 4: in Flow 4 the user signs L3a and L3b in the browser — the
`cnf.jwk` in L2 points to the user's own key. In Flow 5 the user embeds the **agent's public
key** in `cnf.jwk`. The agent then runs server-side, autonomously selects a product from the
real UCP catalog (Gemini LLM), and signs L3a and L3b with its own ECDSA private key.

### What happens

1. Browser fetches agent's DID + public JWK from `GET /api/v1/agents/public-key`
2. Browser builds L2 with **agent's JWK in `cnf.jwk`** — user signs, but delegates to agent key
3. L2 registered on Processor (same as Flow 4)
4. Browser calls `POST /api/v1/agents/ucp-autonomous-stream` — SSE stream begins
5. Agent fetches real UCP catalog → Gemini selects product → creates UCP session (AP2 mode)
6. Agent registers cart mandate, attaches chain to session
7. Agent builds L3a + L3b in Python (`sd_jwt_builder.py`) — signed with agent's ECDSA key
8. Agent completes session with full L1+L2+L3a+L3b chain
9. Merchant verifies L3b, Processor verifies L2+L3a+cross-reference

**New backend files:**
- `app/agent/agent_public_key.py` — `GET /api/v1/agents/public-key` endpoint
- `app/agent/sd_jwt_builder.py` — Python equivalent of browser `buildSDJWT` + `buildL3Mandates`
- `app/routes/autonomous_agent.py` — `POST /api/v1/agents/ucp-autonomous-stream`

---

## How the Flows Compare

### Same across all UCP flows

- User registration and DID creation (Processor)
- Product catalog (Merchant Server, UCP draft spec format, minor-unit prices)
- Fraud scoring by `FraudDetectionEngine` (Processor)
- Payment authorization via the real Global Payments staging API (Processor)
- Response totals in UCP spec minor-unit array format

### Different

| | UCP REST | UCP A2A | UCP + AP2 | UCP + Agent |
|---|---|---|---|---|
| Transport | Direct to Merchant | Via A2A → Merchant | Direct to Merchant + Processor | SSE stream → agent → Merchant + Processor |
| Request signing | Yes (X-Signature) | No (A2A compat) | Yes (all endpoints) | Agent signs L3; user signs L2 |
| Payment credential | L1 SD-JWT verified | L1 SD-JWT verified | L1 SD-JWT verified | L1 SD-JWT verified |
| Mandate chain | None | None | Full L2 + L3a + L3b | Full L2 + L3a + L3b |
| Verifiable Intent | No | No | Yes — Immediate Mode | **Yes — Autonomous Mode** |
| L3 signer | NA | NA | User (browser) | **Agent (server-side)** |
| Product selection | Human | Human | Human | **Gemini AI from real catalog** |
| Fraud reduction | None | None | ~10% | ~10% |
| Browser API calls | 3 | 3 | 9 | 4 (then agent does the rest) |
| Servers required | Merchant + Processor | All 4 | All 4 | Merchant + Processor + Issuer |

---

## The Signing Mechanism in Detail

**Browser (`signRawBody` in `app.js`):**
Web Crypto `crypto.subtle.sign` with `{ name: "ECDSA", hash: "SHA-256" }` over the raw
JSON body bytes. Output: IEEE P1363 — 64 bytes (r||s), hex-encoded in `X-Signature`.

**SD-JWT mandate signing (`buildSDJWT` in `app.js`):**
Same Web Crypto key, but the signing input is `base64url(header).base64url(payload)`.
Output: P1363 bytes, base64url-encoded directly as the JWT signature part.

**Merchant (`enforce_ucp_auth` in `merchant_server/app/ucp_auth.py`):**
Reads raw body bytes, decodes public key from `did:key` string (base58 → strip 2-byte
multicodec prefix → `EllipticCurvePublicKey.from_encoded_point`). Converts P1363 hex →
`encode_dss_signature(r, s)` → DER. Calls `public_key.verify(der_sig, raw_body, ECDSA(SHA256()))`.

**Processor (`enforce_ucp_auth` in processor's `ucp_auth.py`):**
Same P1363→DER conversion, but resolves the public key from SQLite DB by DID rather than
decoding from the DID string directly. Both produce the same key — the DB value was derived
from the same `did:key` at registration.

**SD-JWT mandate verification (`mandate_verifier.py`, `sd_jwt_verifier.py`):**
Split `<JWT>~<d1>~...~`, decode header/payload, verify ES256 signature, verify each
disclosure's SHA-256 hash is in the `_sd` array, merge fixed + disclosed claims.
Uses `_jwk_to_public_key()` for agent key from L2 `cnf.jwk`, `_resolve_did_key()` for
user key from DID.
