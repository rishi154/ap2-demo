# UCP + AP2 Flow — End to End

Full sequence from user registration to completed purchase via the
UCP + AP2 transport (8-step flow per ucp.dev/documentation/ucp-and-ap2/).

```mermaid
sequenceDiagram
    actor User
    participant UI as Browser (UI)
    participant PP as Payment Processor<br/>:8080
    participant GP as Global Payments<br/>stagegw.transnox.com
    participant DB as SQLite DB

    %% ── User Registration ──────────────────────────────────────────────────
    rect rgb(240, 249, 255)
        Note over User,DB: USER REGISTRATION
        User->>UI: Enter user ID → Register User
        UI->>PP: POST /api/v1/users/generate-keys?user_id=alice
        PP->>PP: Generate ECDSA key pair
        PP->>PP: Derive did:key:z... from public key
        PP->>DB: Store User (did, public_key)
        PP->>PP: Save private key → test_keys.json
        PP-->>UI: { did, private_key, public_key }
        UI->>UI: Store keys in userKeys["alice"] + localStorage
    end

    %% ── Shop Now: UCP + AP2 ────────────────────────────────────────────────
    rect rgb(237, 233, 254)
        Note over User,DB: SHOP NOW — UCP + AP2 (transport selector)
        UI->>PP: POST /api/v1/ucp/catalog/search { limit: 20 }
        PP-->>UI: { capability: "dev.ucp.shopping.catalog.search", products: [...] }
        UI->>User: Product grid displayed
        User->>UI: Select product → Shop Now

        %% Step 0
        Note over UI,PP: Step 0 — Catalog Discovery
        UI->>PP: GET /api/v1/ucp/catalog/products/{product_id}
        PP-->>UI: { capability: "dev.ucp.shopping.catalog.lookup",<br/>product: { id, name, price, merchant, emoji, availability, variants } }
        UI->>UI: Confirm product details and price

        %% Step 1
        Note over UI,PP: Step 1 — Discovery
        UI->>PP: GET /.well-known/ucp
        PP-->>UI: capabilities: ["dev.ucp.shopping.ap2_mandate", ...]
        UI->>UI: Verify ap2_mandate capability present

        %% Step 2
        Note over UI,PP: Step 2 — Session Activation (ap2_mode=true)
        UI->>PP: POST /api/v1/ucp/checkout-sessions<br/>{ line_items: [selected product], buyer, payment, ap2_mode: true }<br/>Headers: UCP-Agent, Idempotency-Key
        PP->>PP: Create session cs_...
        PP->>PP: Compute totals (subtotal + 8% tax)
        PP->>PP: HMAC-SHA256 sign checkout state → checkoutSignature
        PP-->>UI: { id: cs_..., checkoutSignature,<br/>ap2_credential_formats: ["sd-jwt"],<br/>totals: { subtotal, tax, total } }

        %% Step 3
        Note over UI,PP: Step 3 — Checkout Signature
        UI->>UI: Receive checkoutSignature<br/>(binds mandates to this exact session state)

        %% Step 4
        Note over UI,PP: Step 4 — Fraud Preview (baseline, no AP2)
        UI->>PP: GET /api/v1/ucp/checkout-sessions/{id}/fraud-preview
        PP->>PP: Run fraud engine (is_valid=false) → score WITHOUT AP2
        PP->>PP: Run fraud engine (is_valid=true)  → score WITH AP2
        PP-->>UI: { fraud_score_without_ap2: 0.45, fraud_score_with_ap2: 0.35,<br/>reduction: 0.10 }

        %% Step 5
        Note over UI,PP: Step 5 — Create AP2 Mandates
        UI->>PP: POST /api/v1/ucp/mandates/intent<br/>{ user_did, intent: product name, max_amount: price }
        PP->>DB: Store IntentMandate (is_valid=true, signature: ucp_sig_...)
        PP-->>UI: { mandate_id: intent_ucp_... }

        UI->>PP: POST /api/v1/ucp/mandates/cart<br/>{ user_did, items, total_price, intent_mandate_id }
        PP->>DB: Store CartMandate linked to IntentMandate
        PP-->>UI: { mandate_id: cart_ucp_... }

        %% Step 6
        Note over UI,PP: Step 6 — Mandate Submission
        UI->>PP: PUT /api/v1/ucp/checkout-sessions/{id}/ap2-mandate<br/>{ cart_mandate_id, intent_mandate_id, modality, credential_ref }
        PP->>DB: Load IntentMandate → verify is_valid=true
        PP->>DB: Load CartMandate → verify is_valid=true, links to intent
        PP->>PP: Store dev.ucp.shopping.ap2_mandate extension on session
        PP-->>UI: { ap2_extension_summary, status: ready_for_complete }

        %% Step 7
        Note over UI,GP: Step 7 — Completion, Verification and Authorization
        UI->>PP: POST /api/v1/ucp/checkout-sessions/{id}/complete<br/>{ payment: { handler: ap2, modality, credential_ref } }
        PP->>PP: Read extensions["dev.ucp.shopping.ap2_mandate"]
        PP->>DB: Re-validate full intent → cart chain
        PP->>PP: FraudEngine.calculate_fraud_score()<br/>mandate.is_valid=true → score reduced by ~10%
        alt fraud_score < 0.7
            PP->>PP: payment_network_agent: route_network() → VISA
            PP->>PP: payment_network_agent: optimize_routing() via Gemini LLM
            PP->>GP: Authorize sale<br/>{ amount, currency, card: 4111..., product, merchant }
            GP-->>PP: { success, authorization_code, transaction_id, response_code }
            PP->>DB: AuditLogger: payment_authorized
            PP->>PP: Set session status → completed
            PP-->>UI: { status: completed,<br/>totals: { subtotal, tax, total },<br/>order: { order_id, transaction_id, network,<br/>authorization_code, fraud_score, ap2_extension } }
            UI->>User: Order Confirmed<br/>Fraud: 0.45 → 0.35 (AP2 reduced by 0.10)<br/>Subtotal + tax breakdown shown
        else fraud_score >= 0.7
            PP->>DB: Update session status → canceled
            PP-->>UI: { status: canceled, decline_reason, fraud_score }
            UI->>User: Transaction Declined
        end
    end
```

## Key Files

| Step | File |
|---|---|
| User registration | `app/routes/users.py` |
| Catalog search | `app/routes/ucp_checkout.py` → `catalog_search()` |
| Catalog lookup | `app/routes/ucp_checkout.py` → `catalog_lookup()` |
| Discovery profile | `app/routes/ucp_profile.py` |
| Session creation + checkoutSignature | `app/routes/ucp_checkout.py` → `create_checkout()` |
| Fraud preview | `app/routes/ucp_checkout.py` → `fraud_preview()` |
| Intent mandate creation | `app/routes/ucp_checkout.py` → `create_ucp_intent_mandate()` |
| Cart mandate creation | `app/routes/ucp_checkout.py` → `create_ucp_cart_mandate()` |
| Mandate attachment + chain validation | `app/routes/ucp_checkout.py` → `attach_ap2_mandate()` |
| AP2 chain validation logic | `app/ap2_extension.py` → `validate_ap2_chain()` |
| Fraud scoring | `app/fraud_detection.py` → `FraudDetectionEngine` |
| Payment authorization | `app/agent/payment_network_agent.py` → `run_payment_network_agent()` |
| Frontend flow | `ap2_frontend_updated/app.js` → `runUCPWithAP2()` |

## Why AP2 Reduces Fraud Score

The `FraudDetectionEngine` applies a -10% reduction when `mandate.is_valid=true`.
A valid AP2 chain proves the user explicitly authorised this specific purchase
(intent → cart → payment credential), reducing the risk signal for autonomous
agent transactions.
