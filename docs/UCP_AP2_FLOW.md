# UCP + AP2 Flow — End to End

Full sequence from user registration to completed purchase via the
UCP + AP2 transport (8-step flow per ucp.dev/documentation/ucp-and-ap2/).

The Merchant Server (:8081) owns the catalog and checkout sessions.
The Payment Processor (:8080) owns mandates, fraud scoring, and the Global Payments call.
The Credential Issuer (:8082) is a mock bank that issues SD-JWT PaymentCredentials.
At completion, the Merchant calls the Processor's `/payments/authorize` endpoint — the
browser never touches the Payment Processor directly except for registration and mandates.

## Verifiable Intent in This Flow

This flow implements the full **Mastercard Verifiable Intent** three-layer credential chain:

| Layer | Document | `vct` | Signed by | Proves |
|---|---|---|---|---|
| L1 | PaymentCredential (VC) | `PaymentCredential` | Mock Bank (:8082) | User has a real Visa card |
| L2 | IntentMandate | `IntentMandate` | User (browser key) | User authorized agent to buy X ≤ $Y |
| L3a | PaymentMandate | `PaymentMandate` | Agent (= user in Immediate Mode) | Agent charged network as txn-id |
| L3b | CheckoutMandate | `CheckoutMandate` | Agent (= user in Immediate Mode) | Agent completed session cs_..., same act |

Cross-reference: `sha256(L3a.transaction_id) == L3b.checkout_hash` — binds payment and checkout into one verified act.

> **Immediate Mode vs Autonomous Mode.** In this demo the user IS the agent — the same
> browser key signs L2 and L3. This is **Immediate Mode** (Flow 4).
>
> **Flow 5 (UCP + Agent)** implements Autonomous Mode: the user embeds the shopping agent's
> public key in L2's `cnf.jwk`, and the server-side agent signs L3a + L3b with its own ECDSA key.
> The cryptographic structure is identical; only the key holder differs. See `UCP_NARRATIVE.md`
> for the full Flow 5 description.

```mermaid
sequenceDiagram
    actor User
    participant UI as Browser (UI)
    participant CI as Credential Issuer (Bank)<br/>:8082
    participant Merch as Merchant Server<br/>:8081
    participant PP as Payment Processor<br/>:8080
    participant GP as Global Payments<br/>stagegw.transnox.com
    participant DB as SQLite DB

    %% ── User Registration ──────────────────────────────────────────────────
    rect rgb(240, 249, 255)
        Note over User,DB: USER REGISTRATION
        User->>UI: Enter user ID → Register User
        UI->>PP: POST /api/v1/users/generate-keys?user_id=alice
        PP->>PP: Generate ECDSA P-256 key pair
        PP->>PP: Derive did:key:z... from public key
        PP->>DB: Store User (did, public_key)
        PP-->>UI: { did, private_key, public_key }
        UI->>UI: Store keys in userKeys["alice"] + localStorage
    end

    %% ── L1 Credential Issuance ─────────────────────────────────────────────
    rect rgb(254, 243, 199)
        Note over UI,CI: L1 — PaymentCredential (VC) from Mock Bank
        UI->>CI: POST /credentials/issue<br/>{ user_did: "did:key:zAlice...",<br/>  max_amount: 500000,<br/>  public_key_jwk: { kty:"EC", crv:"P-256", x, y } }
        CI->>CI: Build SD-JWT with selectively-disclosable claims:<br/>payment_token, card_number (4111...), exp_month, exp_year,<br/>cvv, card_network (VISA), currency, max_amount
        CI->>CI: Embed cnf.jwk (user public key) in JWT payload
        CI->>CI: Sign JWT with bank's ECDSA P-256 key
        CI-->>UI: { sd_jwt: "&lt;JWT&gt;~&lt;d1&gt;~...~", issuer_did }
        UI->>UI: Store payment_credential (L1 SD-JWT) in userData
    end

    %% ── Shop Now: UCP + AP2 ────────────────────────────────────────────────
    rect rgb(237, 233, 254)
        Note over User,DB: SHOP NOW — UCP + AP2 (transport selector)
        UI->>Merch: POST /api/v1/ucp/catalog/search { pagination: { limit: 20 } }
        Merch-->>UI: { ucp: { version }, products: [ { id, title, price_range, variants, metadata } ] }
        UI->>User: Product grid displayed
        User->>UI: Select product → Shop Now

        %% Step 0
        Note over UI,Merch: Step 0 — Catalog Discovery
        UI->>Merch: POST /api/v1/ucp/catalog/lookup { ids: [product_id] }
        Merch-->>UI: { products: [ { id, title,<br/>price_range: { min/max: { amount (cents), currency } },<br/>variants: [ { id, title, price, availability } ],<br/>metadata: { merchant, emoji } } ] }
        UI->>UI: Confirm canonical title, price, merchant<br/>(used in mandate — must be authoritative)

        %% Step 1
        Note over UI,Merch: Step 1 — Discovery
        UI->>Merch: GET /.well-known/ucp
        Merch-->>UI: capabilities: ["dev.ucp.shopping.ap2_mandate",<br/>"dev.ucp.shopping.checkout", "dev.ucp.shopping.catalog.search", ...]<br/>services: { payment_processor: "http://localhost:8080" }
        UI->>UI: Verify ap2_mandate capability present

        %% Step 2
        Note over UI,Merch: Step 2 — Session Activation (ap2_mode=true)
        UI->>Merch: POST /api/v1/ucp/checkout-sessions<br/>{ line_items: [selected product], buyer, payment, ap2_mode: true }<br/>Headers: UCP-Agent: did="user_did", X-Signature: &lt;ECDSA-P256-hex&gt;,<br/>Idempotency-Key
        Merch->>Merch: enforce_ucp_auth() → verify ECDSA-P256 sig (did:key decode)
        Merch->>Merch: Create session cs_...
        Merch->>Merch: Compute totals (subtotal + 8% tax)
        Merch->>Merch: HMAC-SHA256 sign checkout state → checkoutSignature
        Merch-->>UI: { id: cs_..., checkoutSignature,<br/>ap2_credential_formats: ["sd-jwt"],<br/>currency: USD, totals: [ subtotal, tax, total ] (minor units) }

        %% Step 3
        Note over UI,Merch: Step 3 — Checkout Signature
        UI->>UI: Store checkoutSignature<br/>(binds mandate chain to this exact session state)

        %% Step 4
        Note over UI,PP: Step 4 — Fraud Preview (baseline, no AP2)
        UI->>Merch: GET /api/v1/ucp/checkout-sessions/{id}/fraud-preview
        Merch->>PP: POST /api/v1/payments/fraud-preview { amount, user_id }
        PP->>PP: Run fraud engine (is_valid=false) → score WITHOUT AP2
        PP->>PP: Run fraud engine (is_valid=true)  → score WITH AP2
        PP-->>Merch: { fraud_score_without_ap2: 0.45, fraud_score_with_ap2: 0.35, reduction: 0.10 }
        Merch-->>UI: { fraud_score_without_ap2: 0.45, fraud_score_with_ap2: 0.35, reduction: 0.10 }

        %% Step 5
        Note over UI,PP: Step 5 — L2 IntentMandate (signed by user in browser)
        UI->>UI: Build L2 SD-JWT in browser (Web Crypto):<br/>vct=IntentMandate, l1_sd_hash=sha256(L1 JWT),<br/>cnf.jwk=userPublicKey,<br/>_sd=[intent, max_amount, currency]<br/>Sign with user's ECDSA P-256 private key
        UI->>PP: POST /api/v1/ucp/mandates/intent<br/>{ user_did, intent: "White Running Shoes",<br/>  max_amount: 97.19, l2_mandate: "&lt;L2 SD-JWT&gt;" }<br/>Headers: UCP-Agent: did="user_did", X-Signature: &lt;ECDSA-P256-hex&gt;
        PP->>PP: enforce_ucp_auth() → verify request sig (DB lookup)
        PP->>PP: verify_l2_mandate(l2_sd_jwt, user_did)<br/>→ resolve did:key → verify ES256 sig<br/>→ check vct=IntentMandate, check _sd hashes
        PP->>DB: Store IntentMandate (is_valid=true, signature=L2 SD-JWT)
        PP-->>UI: { mandate_id: intent_ucp_..., l2_verified: true }

        UI->>PP: POST /api/v1/ucp/mandates/cart<br/>{ user_did, items, total_price, intent_mandate_id }<br/>Headers: UCP-Agent: did="user_did", X-Signature: &lt;ECDSA-P256-hex&gt;
        PP->>PP: enforce_ucp_auth() → verify request sig (DB lookup)
        PP->>DB: Store CartMandate linked to IntentMandate
        PP-->>UI: { mandate_id: cart_ucp_... }

        %% Step 6
        Note over UI,Merch: Step 6 — Mandate Submission (attach to session on Merchant)
        UI->>Merch: PUT /api/v1/ucp/checkout-sessions/{id}/ap2-mandate<br/>{ cart_mandate_id, intent_mandate_id, modality,<br/>  credential_ref: "sd-jwt-payment-credential" }<br/>Headers: UCP-Agent: did="user_did", X-Signature: &lt;ECDSA-P256-hex&gt;
        Merch->>Merch: enforce_ucp_auth() → verify ECDSA-P256 sig (did:key decode)
        Merch->>Merch: Store dev.ucp.shopping.ap2_mandate extension on session
        Merch-->>UI: { ap2_extension_summary, status: ready_for_complete }

        %% Step 7
        Note over UI,GP: Step 7 — L3 Mandates + Completion
        UI->>UI: Generate transaction_id (UUID)
        UI->>UI: Build L3a SD-JWT (Web Crypto):<br/>vct=PaymentMandate, l2_sd_hash=sha256(L2 JWT),<br/>_sd=[transaction_id, amount, currency]<br/>Sign with user's ECDSA P-256 key
        UI->>UI: Build L3b SD-JWT (Web Crypto):<br/>vct=CheckoutMandate, l2_sd_hash=sha256(L2 JWT),<br/>_sd=[checkout_hash=sha256(transaction_id), session_id]<br/>Sign with user's ECDSA P-256 key

        UI->>Merch: POST /api/v1/ucp/checkout-sessions/{id}/complete<br/>{ payment: { handler: ap2, modality,<br/>  payment_credential: "&lt;L1 SD-JWT&gt;",<br/>  l2_mandate: "&lt;L2 SD-JWT&gt;",<br/>  l3a_mandate: "&lt;L3a SD-JWT&gt;",<br/>  l3b_mandate: "&lt;L3b SD-JWT&gt;" } }<br/>Headers: UCP-Agent: did="user_did", X-Signature: &lt;ECDSA-P256-hex&gt;

        Merch->>Merch: enforce_ucp_auth() → verify ECDSA-P256 sig (did:key decode)
        Merch->>CI: GET /issuer/public-key (cached)
        CI-->>Merch: { public_key_pem, issuer_did }
        Merch->>Merch: verify_payment_credential(L1)<br/>→ verify bank ECDSA sig, check _sd hashes<br/>→ extract card_number, exp, cvv, network
        Merch->>Merch: resolve did:key → get user public key
        Merch->>Merch: verify_mandate(L3b, "CheckoutMandate", userKey)<br/>→ verify ES256 sig, check session_id == cs_...<br/>→ extract checkout_hash
        Merch->>PP: POST /api/v1/payments/authorize<br/>{ user_id, amount, merchant_id, product_name,<br/>  modality, ap2_mandate: { intent_id, cart_id },<br/>  verified_payment: { card_number, exp_month, exp_year, cvv, network },<br/>  l2_mandate: "&lt;L2 SD-JWT&gt;",<br/>  l3a_mandate: "&lt;L3a SD-JWT&gt;",<br/>  l3b_checkout_hash: "&lt;sha256(transaction_id)&gt;" }

        PP->>PP: validate_ap2_chain() → re-validate intent+cart from DB
        PP->>PP: decode L2 → extract cnf.jwk (agent public key)
        PP->>PP: verify_l3a_mandate(L3a, agent_jwk)<br/>→ verify ES256 sig, check vct=PaymentMandate<br/>→ extract transaction_id
        PP->>PP: verify_cross_reference(transaction_id, l3b_checkout_hash)<br/>→ sha256(transaction_id) == checkout_hash ✓
        PP->>PP: FraudEngine.calculate_fraud_score()<br/>mandate.is_valid=true → score reduced ~10%

        alt fraud_score < 0.7
            PP->>PP: payment_network_agent: route_network() → VISA
            PP->>PP: payment_network_agent: optimize_routing() via Gemini LLM
            PP->>GP: Authorize sale<br/>{ amount, currency, card: from verified L1, product, merchant }
            GP-->>PP: { success, authorization_code, transaction_id, response_code }
            PP->>DB: AuditLogger: payment_authorized
            PP-->>Merch: { status: authorized, authorization_code,<br/>transaction_id, network, fraud_score, ap2_extension }
            Merch->>Merch: Set session status → completed
            Merch-->>UI: { status: completed,<br/>currency: USD, totals: [ subtotal, tax, total ] (minor units),<br/>order: { order_id, transaction_id, network,<br/>authorization_code, fraud_score, ap2_extension } }
            UI->>User: Order Confirmed<br/>Fraud: 0.45 → 0.35 (AP2 reduced by 0.10)<br/>Subtotal + tax breakdown shown
        else fraud_score >= 0.7
            PP-->>Merch: { status: declined, decline_reason, fraud_score }
            Merch->>Merch: Set session status → canceled
            Merch-->>UI: { status: canceled, decline_reason, fraud_score }
            UI->>User: Transaction Declined
        end
    end
```

---

## Key Files

| Step | File |
|---|---|
| User registration | `ap2_payment_processor_complete/app/routes/users.py` |
| L1 credential issuance | `credential_issuer/main.py` → `POST /credentials/issue` |
| L1 credential verification | `merchant_server/app/sd_jwt_verifier.py` → `verify_payment_credential()` |
| L2/L3 mandate building | `ap2_frontend_updated/app.js` → `buildSDJWT()`, `buildL2Mandate()`, `buildL3Mandates()` |
| L2 mandate verification | `ap2_payment_processor_complete/app/mandate_verifier.py` → `verify_l2_mandate()` |
| L3a mandate verification | `ap2_payment_processor_complete/app/mandate_verifier.py` → `verify_l3a_mandate()` |
| L3b mandate verification | `merchant_server/app/sd_jwt_verifier.py` → `verify_mandate()` |
| Cross-reference check | `ap2_payment_processor_complete/app/mandate_verifier.py` → `verify_cross_reference()` |
| Catalog search + lookup (Step 0) | `merchant_server/app/routes/catalog.py` |
| Discovery profile (Step 1) | `merchant_server/app/routes/profile.py` |
| DID auth — Merchant (did:key decode, no DB) | `merchant_server/app/ucp_auth.py` → `enforce_ucp_auth()` |
| DID auth — Processor (DB lookup) | `ap2_payment_processor_complete/app/ucp_auth.py` → `enforce_ucp_auth()` |
| Session creation + checkoutSignature (Step 2) | `merchant_server/app/routes/sessions.py` → `create_checkout()` |
| Fraud preview (Step 4) | `merchant_server/app/routes/sessions.py` → `fraud_preview()` |
| Intent mandate creation + L2 verify (Step 5) | `ap2_payment_processor_complete/app/routes/ucp_checkout.py` → `create_ucp_intent_mandate()` |
| Cart mandate creation (Step 5) | `ap2_payment_processor_complete/app/routes/ucp_checkout.py` → `create_ucp_cart_mandate()` |
| Mandate attachment to session (Step 6) | `merchant_server/app/routes/sessions.py` → `attach_ap2_mandate()` |
| Complete: L1 + L3b verify (Step 7) | `merchant_server/app/routes/sessions.py` → `complete_checkout()` |
| Authorize: L3a + cross-ref verify (Step 7) | `ap2_payment_processor_complete/app/routes/ucp_checkout.py` → `authorize_payment()` |
| Payment network agent | `ap2_payment_processor_complete/app/agent/payment_network_agent.py` |

---

## Why AP2 Reduces Fraud Score

The `FraudDetectionEngine` applies a ~10% reduction when `mandate.is_valid=true`.
A valid AP2 + VI chain proves the user explicitly authorised this specific purchase
(intent → cart → payment credential → cryptographic execution proof), reducing the
risk signal for autonomous agent transactions.

The chain is validated at two points:
- **Step 5** — L2 signature verified by the Processor when the mandate is created
- **Step 7** — AP2 chain re-validated from DB + L3a signature verified + cross-reference checked before fraud scoring

---

## Server Responsibilities

| Server | Port | Owns |
|---|---|---|
| Credential Issuer | 8082 | Issues SD-JWT PaymentCredentials (L1); exposes public key for verifiers |
| Merchant Server | 8081 | Catalog, checkout sessions, /.well-known/ucp, L3b verification, session lifecycle |
| Payment Processor | 8080 | AP2 mandates, L2 verification, L3a verification, fraud engine, /payments/authorize, Global Payments call, user DB |
| A2A Server | 9000 | Message routing — translates `dev.ucp.checkout.*` messages to Merchant REST calls |

---

## POC Status and Known Gaps

This is a working POC. The cryptography is real; the following are known simplifications:

| Gap | Severity | Description |
|---|---|---|
| No Key Binding JWT (KB-JWT) | High | Holder should prove live key possession at presentation with a nonce signature. L1 could be replayed if stolen. |
| No replay protection | High | No `jti` claim or used-token store. Same L3a/L3b could be submitted twice. |
| l2_sd_hash not verified | Medium | L3a/L3b reference L2 via hash but processor doesn't verify the hash matches the L2 received. |
| Amount not cross-checked | Medium | L3a.amount is not verified against the session total. |
| Raw PAN in L1 | High (prod) | In production the bank returns a network token, never a raw card number. |
| Keys in localStorage | High (prod) | Production requires non-extractable Web Crypto keys or a hardware wallet. |
| AP2 — Autonomous Shopping | Medium | The autonomous LangGraph flow — the canonical VI use case — still uses placeholder signatures. Requires server-side agent key management. |
