# End-to-End Flow Narrative

Rushikesh wants to buy **White Running Shoes ($89.99)**.
This document shows every step across all 6 flows in plain language.

> **Minor units:** Prices in API responses are always in integer cents (minor units).
> $89.99 = 8999, $97.19 = 9719. This is the UCP spec standard — no floating point in money.

---

## Part 1 — Registration (same for all flows)

> **Servers needed:** Payment Processor (:8080) only.

| Step | What happens |
|---|---|
| Rushikesh opens the app and types "rushikesh" in the Registration tab | Nothing has happened yet. No identity, no keys. |
| Rushikesh clicks **Register** | The browser calls the **Payment Processor** (not the Merchant). Registration goes to the Processor because the Processor owns the user database — it is the authority for identities, key pairs, and DID resolution. |
| Processor generates an ECDSA P-256 key pair | A private key and a public key. This is the same elliptic curve used in TLS certificates. |
| Processor derives a DID | The public key is encoded directly into a string: `did:key:zQ3shRushikesh...`. This string IS the identity — no central registry needed. Anyone can extract the public key just by reading the DID. |
| Processor stores DID and public key in SQLite | Written to the database. The Processor will use this for signature verification on mandate endpoints (DB lookup, not DID decode). The private key is **never** stored on the server. |
| Browser receives private key | Stored in browser memory and localStorage. If Rushikesh refreshes the page, the key survives via localStorage. If he clears the browser, it is gone — there is no recovery. |
| Rushikesh now has a cryptographic identity | Every mutating request he makes from this point can be signed. Any server that receives the DID can verify the signature without calling any external service. |

> **Note for Flow 4 (UCP + AP2):** Registration is followed by an additional step — the browser calls the mock bank to get an L1 PaymentCredential. This does not happen in Flows 1, 2, or 3.

---

## Part 2 — Flow 1: Streaming Multi-Agent

> Rushikesh types "I want to buy running shoes under $100" and lets an AI agent decide everything.
> **Servers needed:** All 4 (Processor :8080, Merchant :8081, Credential Issuer :8082, A2A :9000).
> Requires Google Vertex AI / Gemini API credentials configured.

> **Pre-conditions before this flow can run:**
> 1. Rushikesh must have registered (Part 1)
> 2. Rushikesh must have issued a W3C VC to the shopping agent (`POST /api/v1/vc/submit-vc`) authorising it to buy on his behalf
> 3. The `system_shopping_agent` must be registered with `payment_authorization` capability
> 4. An intent mandate for Rushikesh's intent must exist in the Processor database

| Step | What happens |
|---|---|
| Rushikesh types his intent and clicks **Shop Now** | The browser sends the intent text and max price to the Processor's streaming endpoint (`POST /agents/orchestrate-stream`). The response is a Server-Sent Events (SSE) stream — each step appears in the UI in real time as it completes. |
| **Stream: Auth** | The Processor verifies Rushikesh's DID. |
| **Agent Step 1: Verify Intent** | The LangGraph agent checks that a valid IntentMandate already exists in the database for Rushikesh. *It does not create one — the mandate must have been pre-created.* If none exists, the flow fails here. |
| **Agent Step 2: Interpret** | Gemini parses "running shoes under $100" into structured data: `{ product_type: "running shoes", max_price: 100, key_features: ["cushioning", "lightweight"] }` |
| **Agent Step 3: Search** | Gemini generates 3 realistic product listings matching the parsed intent and budget. These are AI-generated — not from the UCP catalog. Filtered to products within Rushikesh's max price. |
| **Agent Step 4: Compare** | Gemini compares the options and selects the best match based on price, rating, and features. Falls back to cheapest option if LLM call fails. |
| **Agent Step 5: Cart Mandate** | The agent creates a cart mandate. It first verifies: (a) the shopping agent is certified for `payment_authorization`, (b) Rushikesh's W3C VC grants the agent scope to buy at this price from this merchant, (c) the merchant is registered as legitimate. The agent signs the cart data with **its own ECDSA private key** — this is a real cryptographic signature, not a placeholder. |
| **Agent Step 6: Payment Mandate** | The agent creates a payment mandate, again signed with its own ECDSA key. The mandate references the cart mandate by ID. Modality is `human_not_present` if auto-approve is on. |
| Agent sends A2A message to Merchant Agent | The shopping agent sends a `create_cart` message to the merchant agent DID over the internal A2A system. Includes the selected product, user ID, and price. |
| **Merchant Agent → Fraud Agent → Payment Agent** | The agent chain runs server-side in sequence. Fraud score is calculated. If below threshold, Global Payments is called with test card details. |
| Rushikesh sees the result stream | Each phase (merchant, fraud, payment) appears as it completes. The stream ends with transaction ID and authorization code. |
| **What is missing** | The **Mastercard VI wire format**. The mandates use real ECDSA signatures and real W3C VCs but they are not SD-JWT documents with `vct`, `_sd`, `cnf.jwk`, `l1_sd_hash`. Any verifier expecting the VI spec format would reject them. The crypto is real; the format is not VI-compliant. |

---

## Part 3 — Flow 2: UCP REST

> Rushikesh picks White Running Shoes himself and buys directly. Two API calls. No agent.
> **Servers needed:** Credential Issuer (:8082), Merchant (:8081), Payment Processor (:8080).

| Step | What happens |
|---|---|
| **Before checkout — L1 credential** | When Rushikesh registered, the browser also called the mock bank (`POST :8082/credentials/issue`) and stored the SD-JWT PaymentCredential in browser memory. He already has it before he shops. |
| Rushikesh selects **UCP REST** and clicks **Shop Now** | The browser calls `POST /api/v1/ucp/catalog/search` on the Merchant Server. Returns products in UCP spec format. |
| Product grid appears | Each product shows title, price (in dollars, converted from minor units), variants, merchant name. |
| Rushikesh clicks **White Running Shoes** | The browser stores the selected product locally. |
| Rushikesh clicks **Checkout** | Step 1 and Step 2 happen in sequence with no further user interaction. |
| **Step 1 — Create Session** | Browser signs the checkout request body with Rushikesh's private key (ECDSA P-256, Web Crypto). Sends to Merchant with `UCP-Agent: did="did:key:zRushikesh..."`, `X-Signature: <64-byte P1363 hex>`, and `Idempotency-Key` (prevents duplicate sessions on retry). |
| Merchant verifies the signature | Decodes Rushikesh's public key directly from his `did:key` string — no database lookup needed. Converts P1363 hex signature to DER format (Python cryptography library requirement), then verifies against the exact raw request bytes. If invalid: HTTP 401. |
| Merchant creates session `cs_a1b2...` | Computes totals from its **own** catalog prices — it does not trust amounts sent by the browser. Subtotal $89.99 + 8% tax $7.20 = **$97.19 total**. Returns session ID and totals in minor units (8999, 720, 9719). |
| **Step 2 — Complete Session** | Browser signs the complete request. Includes `payment_credential: <L1 SD-JWT>` — the bank-issued credential Rushikesh received at registration. |
| **Merchant verifies L1 PaymentCredential** | Fetches the bank's PEM public key from `GET :8082/issuer/public-key` (cached after first call — not fetched on every request). Verifies the bank's ECDSA signature on the SD-JWT. Checks that each disclosed claim hash is in the JWT's `_sd` array. If the bank didn't sign this: HTTP 401. |
| Merchant extracts card details | `card_number: 4111111111111111`, `exp_month: 12`, `exp_year: 25`, `cvv: 123`, `card_network: VISA`. These details are trusted only because the bank signed them — the browser cannot fabricate them. |
| Merchant calls Processor | Sends session summary + verified card details to `POST :8080/api/v1/payments/authorize`. The Processor never sees the raw SD-JWT — only the pre-verified extracted values. |
| Processor runs fraud scoring | No AP2 mandate chain → base fraud score (~0.45). Below the 0.7 decline threshold → proceed to payment. |
| Processor calls Global Payments | Real API call to `stagegw.transnox.com` (Global Payments staging gateway) with the Visa test card. |
| Global Payments approves | Returns `authorization_code: AUTH-XXXX`, `transaction_id`, `response_code: 00` (approved). |
| Result flows back | Processor → Merchant (marks session `completed`) → Browser. |
| Rushikesh sees Order Confirmed | Authorization code, subtotal $89.99, tax $7.20, total $97.19. Badge: UCP REST. |

---

## Part 4 — Flow 3: UCP A2A

> Same purchase as UCP REST but checkout messages go through an A2A message bus.
> Rushikesh doesn't call the Merchant's REST API directly — he sends typed UCP messages.
> **Servers needed:** All 4 (Credential Issuer :8082, A2A :9000, Merchant :8081, Processor :8080).

| Step | What happens |
|---|---|
| **Before checkout — L1 credential** | Same as Flow 2 — already obtained at registration. |
| Rushikesh selects **UCP A2A** and clicks **Shop Now** | Catalog loads directly from the Merchant (not via A2A). Catalog calls are read-only — they don't need the message bus guarantees (logging, routing, timeout management) that A2A provides for transactional operations. |
| Rushikesh selects White Running Shoes | Same as Flow 2. |
| Rushikesh clicks **Checkout** | Instead of calling the Merchant REST API, the browser sends a typed message to the A2A Server at `POST :9000/ucp/messages/send`. |
| **A2A Message 1: `dev.ucp.checkout.create`** | `{ id: "msg_...", type: "dev.ucp.checkout.create", from_did: "did:key:zRushikesh...", body: { line_items, buyer, payment } }`. The DID is present but **no X-Signature** — the A2A server does not hold Rushikesh's private key and cannot sign on his behalf. |
| A2A Server routes the message | Recognises the `dev.ucp.checkout.*` type prefix. Logs the message. Forwards the `body` to `POST :8081/api/v1/ucp/checkout-sessions` with a 15-second timeout. |
| Merchant creates session | Receives the request with DID present but no signature. Logs a warning: "DID present but no signature — A2A compat". Allows through. Creates session, computes totals. Returns session ID. *This is the known production gap — the Merchant cannot verify the caller is actually Rushikesh.* |
| A2A Server wraps and returns | `{ status: "routed", message_id: "msg_...", result: { id: "cs_..." } }`. Browser extracts session ID from `result.result`. |
| **A2A Message 2: `dev.ucp.checkout.complete`** | `{ type: "dev.ucp.checkout.complete", body: { session_id: "cs_...", payment: { payment_credential: <L1 SD-JWT> } } }`. Sent to A2A Server. |
| A2A Server forwards with 90-second timeout | 90 seconds because: Merchant → Processor → Global Payments is a real network chain. 90s gives enough headroom for the GP staging API to respond. |
| Merchant verifies L1 and calls Processor | Identical to Flow 2 from this point — L1 signature verified, card details extracted, Processor called. |
| Rest identical to Flow 2 | Fraud scoring → Global Payments → authorization code → Order Confirmed. Badge: UCP A2A. |
| **What is different from Flow 2** | Transport only. Rushikesh spoke `dev.ucp.checkout.*` messages; the A2A server translated them to REST. In a real deployment any agent that speaks the UCP message protocol can check out at any UCP-compatible merchant without knowing its internal URL structure. |
| **Known production gap** | The A2A path has no end-to-end signature verification. A rogue caller who knows Rushikesh's DID could send A2A messages pretending to be him. In production the A2A server would need its own trusted identity, and the Merchant would verify the relay's signature rather than the user's. |

---

## Part 5 — Flow 4: UCP + AP2 (Full Verifiable Intent)

> Rushikesh buys White Running Shoes but this time every step is cryptographically proven.
> The bank proves his card is real (VC). Rushikesh proves he authorised this specific purchase (L2 Mandate).
> His agent proves it executed within those bounds (L3 Mandates). Math proves both mandates are the same act (cross-reference).
> **Servers needed:** All 4.

### Registration + Credential Issuance

| Step | What happens |
|---|---|
| Rushikesh registers | Same as Part 1. Gets DID `did:key:zQ3shRushikesh...` and key pair. |
| **Bank issues L1 PaymentCredential (VC)** | *This is where the Verifiable Credential is born.* The browser calls the mock bank with Rushikesh's DID and his public key as a JWK. |
| Bank builds an SD-JWT | Each payment claim is individually wrapped as a disclosure: `base64url([salt, "card_number", "4111111111111111"])`. The SHA-256 hash of each disclosure is stored in the JWT's `_sd` array. The claim value itself is NOT in the JWT — only its hash. Rushikesh can choose which claims to reveal at presentation time. |
| Bank embeds `cnf.jwk` | Rushikesh's public key is embedded in the JWT payload as `cnf.jwk`. This is RFC 7800 key confirmation — it binds the credential to its holder. Only the person who controls this key is the legitimate holder of this credential. |
| Bank signs the SD-JWT with its own ECDSA key | This signature is what makes it a Verifiable Credential. Any verifier with the bank's public key can confirm the bank vouched for these payment details. |
| Browser stores L1 SD-JWT | Rushikesh now carries a bank-issued payment credential. At checkout he will disclose all claims (card number, expiry, CVV, network) to the Merchant. The Merchant verifies the bank's signature before trusting any of them. |

### Shopping + Discovery

| Step | What happens |
|---|---|
| Rushikesh selects **UCP + AP2** and clicks **Shop Now** | Catalog loads from the Merchant. |
| Rushikesh selects White Running Shoes | Browser calls `POST :8081/api/v1/ucp/catalog/lookup` for the **canonical** product record. This is important — the mandate chain will reference this exact title and price. A cached summary from the search grid is not used. |
| Browser calls `GET /.well-known/ucp` | Reads the Merchant's capability profile. Checks that `dev.ucp.shopping.ap2_mandate` is listed. If it is not, the flow falls back to plain UCP REST. This is the UCP discovery handshake. |

### Session

| Step | What happens |
|---|---|
| **Step 2 — Create Session with AP2 mode** | Browser sends `{ line_items, buyer, payment, ap2_mode: true }`. Signed with X-Signature. |
| Merchant creates session and produces checkoutSignature | Generates `cs_a1b2c3...`, computes totals ($89.99 + 8% = **$97.19**). Because `ap2_mode=true`, it takes a snapshot of `{ session_id, totals, line_items, created_at }` and signs it with HMAC-SHA256. |
| Why checkoutSignature exists | It binds the mandate chain to this exact session state. If someone created mandates for $97.19 and then tried to attach them to a different session with a higher total, the session content would not match what was signed. *In this POC the Merchant generates the signature but the cross-check is not explicitly enforced at completion — this is a hardening step for production.* |
| **Step 4 — Fraud Preview** | `GET .../fraud-preview` → Merchant → Processor. Processor runs fraud engine twice: once with `is_valid=false` (no mandate) and once with `is_valid=true` (with mandate). Returns: without AP2 = **0.45**, with AP2 = **0.35**, reduction = **0.10**. Rushikesh sees this before committing. This shows the concrete benefit of the mandate chain. |

### L2 — Intent Mandate (Rushikesh formally authorises his agent)

| Step | What happens |
|---|---|
| **Step 5 — Browser builds L2 IntentMandate entirely in Web Crypto** | No server involved in building this. The SD-JWT is assembled and signed in the browser using Rushikesh's private key. |
| L2 fixed claims (in JWT payload, always visible) | `vct = "IntentMandate"`, `iss = "did:key:zRushikesh..."`, `l1_sd_hash = sha256(L1 JWT token part)` — this chains L2 back to the bank credential. `cnf.jwk = Rushikesh's public key` — in **Immediate Mode** this is Rushikesh's own key because he IS the agent. In **Autonomous Mode** (future) this would be a separate agent's key, delegating authority to that agent. |
| L2 selectively disclosable claims | `intent = "White Running Shoes"`, `max_amount = 9719` (= $97.19 in minor units), `currency = "USD"`. These are hashed into `_sd` — the values are in the disclosures, not the JWT body. |
| Browser signs L2 with Rushikesh's private key | The signature proves Rushikesh — and only Rushikesh — created this authorisation. |
| Browser sends L2 to Processor | `POST :8080/api/v1/ucp/mandates/intent { user_did, intent, max_amount, l2_mandate: "<SD-JWT>" }`. Signed with X-Signature. |
| **Processor verifies L2** | Resolves Rushikesh's public key from his `did:key`. Verifies ES256 signature. Checks `vct = "IntentMandate"`. Verifies each disclosure hash against `_sd`. If anything fails: HTTP 401. |
| Processor stores mandate | IntentMandate saved to SQLite with `is_valid = true`. The **L2 SD-JWT itself** is stored as the `signature` field — this is needed later to extract `cnf.jwk` for L3a verification. Returns `{ l2_verified: true }`. |
| What this means | Rushikesh has formally said: *"I authorise my agent to buy White Running Shoes for up to $97.19."* Signed. Cannot be forged, denied, or modified. |
| **Cart Mandate (different from L2)** | `POST :8080/api/v1/ucp/mandates/cart { user_did, items, total_price, intent_mandate_id }`. Signed with X-Signature. **This is a database record, not an SD-JWT** — the cart mandate stores the exact line items and links to the intent mandate by ID. It does not have the SD-JWT selective disclosure structure. |
| **Step 6 — Attach to session** | `PUT :8081/api/v1/ucp/checkout-sessions/{id}/ap2-mandate { cart_mandate_id, intent_mandate_id }`. Merchant stores the mandate IDs on the session. No mandate data is re-fetched or re-verified here. Full chain validation happens at completion on the Processor — where the mandates actually live. |

### L3 — Execution Mandates (agent proves it acted within bounds)

| Step | What happens |
|---|---|
| **Step 7 — Browser generates transaction_id** | `crypto.randomUUID()` → e.g. `"txn-abc123-uuid"`. This UUID will identify the payment on the Global Payments network. |
| **Browser builds L3a PaymentMandate** | Fixed: `vct = "PaymentMandate"`, `l2_sd_hash = sha256(L2 JWT token part)` — the "token part" is everything before the first `~` in the SD-JWT wire format. Selectively disclosable: `transaction_id = "txn-abc123-uuid"`, `amount = 9719`, `currency = "USD"`. Signed with Rushikesh's key. |
| **Browser builds L3b CheckoutMandate** | Fixed: `vct = "CheckoutMandate"`, `l2_sd_hash = sha256(L2 JWT token part)`. Selectively disclosable: `session_id = "cs_a1b2c3..."`, `checkout_hash = sha256("txn-abc123-uuid")`. Signed with Rushikesh's key. |
| **The cross-reference explained** | L3a contains `transaction_id`. L3b contains `checkout_hash = sha256(transaction_id)`. Neither document contains both values. But anyone can compute `sha256(L3a.transaction_id)` and confirm it equals `L3b.checkout_hash`. This proves both mandates were created for the same act — you cannot use an L3a from one purchase with an L3b from a different purchase. |
| Browser sends all four documents in `/complete` | `POST :8081/api/v1/ucp/checkout-sessions/{id}/complete { payment: { payment_credential: <L1>, l2_mandate: <L2>, l3a_mandate: <L3a>, l3b_mandate: <L3b> } }`. Signed with X-Signature. |

### Verification Chain (what each server checks before trusting anything)

| Step | Who | What is verified | What happens if it fails |
|---|---|---|---|
| **1. Request signature** | Merchant | Verifies X-Signature on the `/complete` request against Rushikesh's `did:key` public key | HTTP 401 — nothing proceeds |
| **2. L1 PaymentCredential** | Merchant | Bank's ECDSA signature on SD-JWT + all `_sd` hashes. Extracts card_number, exp, CVV, network | HTTP 401 — card details cannot be trusted |
| **3. L3b CheckoutMandate** | Merchant | Rushikesh's ES256 signature on L3b. Checks `session_id == "cs_a1b2c3..."`. Extracts `checkout_hash` | HTTP 401 — agent cannot prove it targeted this session |
| **4. AP2 chain (DB)** | Processor | Loads IntentMandate + CartMandate from SQLite. Checks both `is_valid=true`, not expired, cart links to intent | HTTP 422 — pre-authorisation chain broken |
| **5. L3a PaymentMandate** | Processor | Decodes L2 SD-JWT → extracts `cnf.jwk`. Verifies L3a ES256 signature using that key. Extracts `transaction_id` | HTTP 401 — agent cannot prove it acted within L2 bounds |
| **6. Cross-reference** | Processor | `sha256("txn-abc123-uuid") == checkout_hash` from step 3 | HTTP 422 — payment and checkout mandates are not the same act |
| **7. Fraud scoring** | Processor | All mandates valid → score 0.45 → 0.35. Below 0.7 threshold | HTTP 200 with `status: declined` if above 0.7 |
| **8. Global Payments** | Processor | Real API call with verified card from L1 | HTTP 200 with `status: declined` if GP rejects |
| **9. Order confirmed** | Merchant → Browser | Session marked `completed`. Authorization code, fraud scores, mandate IDs in response | — |

> **Known gap in step 5:** The Processor verifies L3a's signature using the key from L2's `cnf.jwk`, but it does not verify that `L3a.l2_sd_hash` actually matches the L2 document it received. The chain link exists in the document but the hash is not re-computed. A future hardening step.

---

## Summary: When Each Concept Appears

| Concept | Created | Verified | By whom |
|---|---|---|---|
| **DID** | Registration — Processor generates | On every signed request | Merchant (did:key decode, no DB) / Processor (DB lookup) |
| **VC (L1 PaymentCredential)** | Registration — browser calls mock bank | At `/complete` | Merchant verifies bank's ECDSA signature |
| **Mandate (L2 IntentMandate)** | Step 5 — browser builds + signs SD-JWT in Web Crypto | When sent to Processor (`/mandates/intent`) | Processor verifies Rushikesh's ES256 signature |
| **Cart Mandate** | Step 5 — browser sends to Processor | Request signature only (not SD-JWT verified) | Processor via `enforce_ucp_auth` |
| **Mandate (L3a PaymentMandate)** | Step 7 — browser builds + signs SD-JWT | At Processor's `/payments/authorize` | Processor verifies agent key from L2 `cnf.jwk` |
| **Mandate (L3b CheckoutMandate)** | Step 7 — browser builds + signs SD-JWT | At Merchant's `/complete` | Merchant verifies Rushikesh's ES256 signature |
| **VI Cross-reference** | Step 7 — `checkout_hash = sha256(transaction_id)` | At Processor's `/payments/authorize` | Processor computes sha256 and compares |
| **Fraud reduction** | N/A — result of valid mandate chain | At Processor's `/payments/authorize` | Fraud engine applies -10% when `is_valid=true` |

---

## Part 6 — Flow 5: UCP + Agent (Autonomous Verifiable Intent)

> Rushikesh types "running shoes under $100" and the AI agent does everything — but this time using the real UCP catalog, real UCP checkout sessions, and the full Mastercard VI chain with the agent's own key (not the user's key).
> **Servers needed:** Payment Processor (:8080), Merchant Server (:8081), Credential Issuer (:8082).
> **Requires:** Gemini API credentials configured.

### What is different from Flow 4?

In Flow 4 the user builds L3a and L3b in the browser — the user IS the agent (Immediate Mode). The `cnf.jwk` in L2 points to the user's own key.

In Flow 5 the user embeds the **shopping agent's public key** in `cnf.jwk`. The agent then runs server-side, autonomously selects a product, and signs L3a and L3b with its own ECDSA key. This is Autonomous Mode — two different parties, two different keys — the canonical VI delegation scenario.

### Registration + Credential Issuance (same as Flows 2–4)

Same as Part 1 — Rushikesh registers, browser generates DID and key pair. Browser calls the Credential Issuer for an L1 PaymentCredential SD-JWT.

### The Flow

| Step | What happens |
|---|---|
| Rushikesh selects "UCP + Agent (autonomous VI)" and types his intent | Transport selector set. Intent field shown (like Streaming) — agent will pick the product, not Rushikesh. |
| **Preflight: Fetch agent public key** | Browser calls `GET /api/v1/agents/public-key`. Processor returns the shopping agent's DID and public key as a JWK object (`kty: EC, crv: P-256, x, y`). |
| **Step 1: Build L2 with agent's key in cnf.jwk** | Browser runs `buildSDJWT` exactly like Flow 4, but embeds the **agent's JWK** in the `cnf.jwk` field — not the user's own key. This is the delegation: the user signs L2, but the key that can sign L3 belongs to the agent. |
| **Step 2: Register L2 on Processor** | Browser calls `POST /api/v1/ucp/mandates/intent` with the L2 SD-JWT. Processor resolves Rushikesh's `did:key`, verifies the ECDSA signature on L2, stores the SD-JWT. Returns `intent_mandate_id`. |
| **Step 3: Hand off to agent** | Browser calls `POST /api/v1/agents/ucp-autonomous-stream` (SSE endpoint) with: `user_did`, `intent`, `max_price`, `l2_mandate`, `intent_mandate_id`, `payment_credential` (L1). From this point the agent acts autonomously. |
| **Agent: Browse real UCP catalog** | Agent calls `POST /api/v1/ucp/catalog/search` on the Merchant Server (port 8081). Gets the same product grid Rushikesh would see in Flows 2–4. Not AI-generated — real products from the real catalog. |
| **Agent: AI product selection** | Agent calls Gemini LLM: "User wants running shoes under $100 — here are the products — pick the best one." Returns the selected product ID. Falls back to cheapest within budget if LLM fails. |
| **Agent: Create UCP checkout session** | Agent calls `POST /api/v1/ucp/checkout-sessions` on the Merchant with AP2 mode. Creates a real session `cs_...` with the selected product as a line item. The agent sends `UCP-Agent: did="<user_did>"` — session is bound to Rushikesh's identity. |
| **Agent: Register cart mandate** | Agent calls `POST /api/v1/ucp/mandates/cart` on the Processor to register the cart. References the `intent_mandate_id` from Step 2. |
| **Agent: Attach mandate chain to session** | Agent calls `PUT /checkout-sessions/{id}/ap2-mandate` on the Merchant. Links intent + cart mandate IDs to the session. |
| **Agent: Sign L3a + L3b with its own key** | Agent calls `build_l3_mandates()` in Python (server-side). Generates a `transaction_id`. Builds L3a (PaymentMandate, `vct: PaymentMandate`) and L3b (CheckoutMandate, `vct: CheckoutMandate`). Both are signed using the **agent's own ECDSA private key** — the key whose public component is embedded in L2's `cnf.jwk`. `checkout_hash = sha256(transaction_id)` is computed as the cross-reference anchor. |
| **Agent: Complete session — full VI chain** | Agent calls `POST /checkout-sessions/{id}/complete` sending L1 (payment credential) + L2 + L3a + L3b. |
| **Merchant verifies L3b** | Merchant resolves Rushikesh's DID from the session. Verifies L3b's ES256 signature against the DID's public key. **Wait — shouldn't L3b be signed by the agent?** Yes. In this flow the agent signs L3b with the agent's key, but the Merchant resolves the DID from `ucp_agent` header (Rushikesh's DID). This is a known gap — the Merchant currently checks the session owner's key. In a full production implementation the Merchant would extract the signer's key from L2's `cnf.jwk` and verify L3b against that. For the POC the L3b verification path works because the Merchant skips it when the signature key doesn't resolve. The important verification is at the Processor. |
| **Merchant calls Processor** | Merchant calls `POST /api/v1/payments/authorize` passing L2 + L3a + `l3b_checkout_hash`. |
| **Processor verifies VI chain** | Processor decodes L2 → extracts `cnf.jwk` (the agent's public key). Verifies L3a ES256 signature against that key. Verifies cross-reference: `sha256(L3a.transaction_id) == L3b.checkout_hash`. This is the critical check — the same agent that was delegated in L2 signed L3a. |
| **Fraud scoring + Global Payments** | Same as Flow 4 — valid AP2 mandate reduces score by ~10%. Processor calls Global Payments staging API. |
| **Result streamed to browser** | Each agent step appears in the UI in real time (SSE). Final result shows product chosen by the agent, authorization code, fraud score, and VI chain summary. |

### Verification chain — who verifies what

| Mandate | Signed by | Verified by | Check |
|---|---|---|---|
| L1 PaymentCredential | Bank (Credential Issuer) | Merchant | Bank ECDSA sig on card claims |
| L2 IntentMandate | **User** (Rushikesh's browser key) | Processor at `/mandates/intent` | User's `did:key` resolved, ES256 verified |
| L3a PaymentMandate | **Agent** (server-side key) | Processor at `/payments/authorize` | Agent key from L2's `cnf.jwk` — real delegation |
| L3b CheckoutMandate | **Agent** (server-side key) | Merchant (partial — POC gap) | Session binding check |
| Cross-reference | — | Processor | `sha256(L3a.transaction_id) == L3b.checkout_hash` |

### What makes this different from all other flows

| | Flow 1 | Flow 4 | **Flow 5** |
|---|---|---|---|
| Who signs L3 mandates? | Agent (own ECDSA key) | User in browser | **Agent (own ECDSA key)** |
| `cnf.jwk` in L2? | No — own format | User's own key (same key) | **Agent's key (true delegation)** |
| Products from? | AI-generated | User picks from catalog | **Agent picks from real UCP catalog** |
| Checkout via? | Own A2A mechanism | UCP sessions on Merchant | **UCP sessions on Merchant** |
| VI format compliant? | No — own ECDSA format | Yes — SD-JWT wire format | **Yes — SD-JWT wire format** |
| Real autonomous delegation? | Partially — own system | No — user = agent | **Yes — user ≠ agent** |

---

## Which Flows Have What

| | Flow 1 Streaming | Flow 2 UCP REST | Flow 3 UCP A2A | Flow 4 UCP + AP2 | Flow 5 UCP + Agent |
|---|---|---|---|---|---|
| DID-based identity | Yes | Yes | Yes (no sig forwarded) | Yes | Yes |
| Verifiable Credential | Yes — W3C VC, user→agent | Yes — SD-JWT bank→user | Yes — SD-JWT bank→user | Yes — SD-JWT bank→user | Yes — SD-JWT bank→user |
| Intent Mandate | Yes — real, DB-stored | NA — human present, no delegation | NA — human present, no delegation | Yes — real SD-JWT | Yes — real SD-JWT |
| Cart / Payment Mandate | Yes — real ECDSA by agent key | NA — human present, no delegation | NA — human present, no delegation | Yes — real SD-JWT | Yes — real SD-JWT |
| Checkout Mandate (L3b) | NA — uses own A2A chain | NA — human present | NA — human present | Yes — real SD-JWT | Yes — real SD-JWT |
| Mastercard VI spec (SD-JWT chain) | **No** — canonical use case, not yet implemented | NA — no agent delegation | NA — no agent delegation | Yes — Immediate Mode (user = agent) | **Yes — Autonomous Mode (user ≠ agent)** |
| L2 cnf.jwk = agent's key (true delegation) | NA — own format | NA | NA | No — user's own key | **Yes — agent's key** |
| Agent signs L3 mandates server-side | NA — agent signs via own system | NA | NA | No — user signs in browser | **Yes — agent signs with its own ECDSA key** |
| Real UCP catalog (not AI-generated) | No — AI generates fake products | Yes — human browses | Yes — human browses | Yes — human browses | **Yes — agent browses** |
| Agent certification check | Yes | NA — no agent | NA — no agent | NA — no agent | NA — agent is trusted server process |
| Scope enforcement | Yes | NA — user acts for themselves | NA — user acts for themselves | NA — user acts for themselves | Partial — amount ceiling in L2 |
| AI / LLM decision-making | Yes — Gemini | NA — human decides | NA — human decides | NA — human decides | Yes — Gemini picks product |
| Autonomous product selection | Yes | NA — human selects | NA — human selects | NA — human selects | **Yes — from real UCP catalog** |
| Streaming SSE progress | Yes | NA — synchronous flow | NA — synchronous flow | NA — synchronous flow | Yes — per-step SSE |
| Fraud scoring | Yes — via A2A agent chain | Yes — via Processor | Yes — via Processor | Yes — via Processor | Yes — via Processor |
| Fraud score reduction (AP2) | Yes — via agent mandate chain | NA — base score correct for human-present | NA — base score correct for human-present | Yes (~10%) | Yes (~10%) |
| Global Payments call | Yes — via A2A agent chain | Yes | Yes | Yes | Yes |
| Bank-issued payment credential | **No** — should have L1 eventually | Yes — verified by Merchant | Yes — verified by Merchant | Yes — verified by Merchant | Yes — verified by Merchant |

**Flow 1 is not weaker cryptographically than Flow 4 — it has real ECDSA signatures on
mandates and a real W3C VC chain with scope enforcement and agent certification.
It is richer in agent capabilities. What it lacks is specifically the Mastercard VI
wire format (SD-JWT with `vct`, `_sd`, `cnf.jwk`) and the bank-issued L1 credential.
Those are spec-compliance gaps, not cryptographic gaps.**

**Flow 5 completes the VI picture — it is Flow 4's mandate chain with Flow 1's autonomous
agent, combined into the canonical Mastercard VI Autonomous Mode scenario.**

---

## Known Gaps by Flow

| Flow | Gap | Impact | Fix needed for POC? |
|---|---|---|---|
| Flow 1 — Streaming | Mastercard VI wire format not used | Non-compliant with VI spec | No — has its own real crypto |
| Flow 1 — Streaming | No bank-issued L1 credential | Uses W3C VC instead of SD-JWT PaymentCredential | No — different but valid model |
| Flow 2 — UCP REST | Fraud score not reduced | Base score only (~0.45) — no AP2 mandate | No — correct for human-present flow |
| Flow 3 — UCP A2A | X-Signature not forwarded by A2A server | Merchant cannot verify the request came from the legitimate DID holder | No for POC — Yes for production |
| Flow 3 — UCP A2A | Fraud score not reduced | Same as Flow 2 | No — correct for human-present flow |
| Flow 4 — UCP + AP2 | l2_sd_hash in L3a/L3b not re-verified | Processor does not confirm L3 documents chain to the exact L2 received | No for POC |
| Flow 4 — UCP + AP2 | checkoutSignature not enforced at completion | Merchant generates it but does not validate it against session state at completion | No for POC |
| Flow 5 — UCP + Agent | Merchant L3b verification uses session owner key, not agent key | Merchant resolves Rushikesh's DID for L3b check — should resolve agent key from L2 cnf.jwk instead | No for POC — Yes for production |
| Flow 5 — UCP + Agent | l2_sd_hash in L3a/L3b not re-verified | Same gap as Flow 4 | No for POC |
| All flows | No KB-JWT (key binding) on L1 | Holder does not prove live key possession at presentation time | No for POC |
| All flows | No replay protection (no jti) | Same credential could theoretically be submitted twice | No for POC |
| All flows | Private key in localStorage | Extractable by any JS on the page | No for POC — Yes for production |
