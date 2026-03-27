# UCP Flows — REST and A2A

> This project has **6 flows** in total. This file covers Flows 2 and 3.
> Flow 1 (Streaming Multi-Agent) is the default AI agent flow.
> Flow 4 (UCP + AP2) is in `UCP_AP2_FLOW.md`.
> Flow 5 (UCP + Agent — Autonomous VI) adds real agent key delegation: agent signs L3a+L3b server-side.
> All flows are described in plain language in `UCP_NARRATIVE.md`.

---

## Flow 2 — UCP REST

User picks a product from the catalog. Browser creates a UCP checkout session
and completes it in two direct REST calls to the Merchant Server.
The Merchant Server handles sessions; the Payment Processor handles fraud scoring
and calls Global Payments internally. No mandate chain. No A2A server involved.
All mutating requests are DID-signed (ECDSA P-256, `X-Signature` header).
Authorization goes to the real Global Payments staging API via `payment_network_agent`.

**Credential layer:** The browser presents an SD-JWT PaymentCredential (L1) at
completion. The Merchant verifies the bank's ECDSA signature before passing card
details to the Processor. No Verifiable Intent mandate chain — this flow has no
agent delegation so L2/L3 mandates do not apply.

```mermaid
sequenceDiagram
    actor User
    participant UI as Browser (UI)
    participant CI as Credential Issuer<br/>:8082
    participant Merch as Merchant Server<br/>:8081
    participant PP as Payment Processor<br/>:8080
    participant GP as Global Payments<br/>stagegw.transnox.com
    participant DB as SQLite DB

    User->>UI: Transport: UCP REST → Shop Now
    UI->>Merch: POST /api/v1/ucp/catalog/search { pagination: { limit: 20 } }
    Merch-->>UI: { products: [ { id, title, price_range, variants, metadata } ] }
    UI->>User: Product grid displayed
    User->>UI: Select product (e.g. White Running Shoes $89.99)

    rect rgb(219, 234, 254)
        Note over UI,CI: Step 1 — Create Checkout Session
        UI->>Merch: POST /api/v1/ucp/checkout-sessions<br/>{ line_items: [{ id, name, quantity:1, unit_price }],<br/>  buyer: { user_id, user_did },<br/>  payment: { handler: ap2, modality: human_not_present } }<br/>Headers: UCP-Agent: did="user_did", X-Signature: &lt;ECDSA-P256-hex&gt;,<br/>Idempotency-Key, Request-Id
        Merch->>Merch: enforce_ucp_auth() → verify ECDSA-P256 sig (did:key decode)
        Merch->>Merch: Generate session id cs_...
        Merch->>Merch: Compute totals (subtotal + 8% tax)
        Merch->>Merch: Set status → ready_for_complete
        Merch-->>UI: { id: cs_..., status: ready_for_complete,<br/>currency: USD, totals: [ subtotal, tax, total ] (minor units) }
    end

    rect rgb(219, 234, 254)
        Note over UI,GP: Step 2 — Complete Session
        UI->>Merch: POST /api/v1/ucp/checkout-sessions/{id}/complete<br/>{ payment: { handler: ap2, modality: human_not_present,<br/>  payment_credential: &lt;SD-JWT L1 PaymentCredential&gt; } }<br/>Headers: UCP-Agent: did="user_did", X-Signature: &lt;ECDSA-P256-hex&gt;
        Merch->>Merch: enforce_ucp_auth() → verify ECDSA-P256 sig (did:key decode)
        Merch->>CI: GET /issuer/public-key (cached after first call)
        CI-->>Merch: { public_key_pem, issuer_did }
        Merch->>Merch: verify_payment_credential() →<br/>verify bank ECDSA sig, check _sd hashes,<br/>extract card_number, exp, cvv, card_network
        Merch->>PP: POST /api/v1/payments/authorize<br/>{ user_id, amount, merchant_id, product_name,<br/>  modality, ap2_mandate: null,<br/>  verified_payment: { card_number, exp_month, exp_year, cvv, card_network } }
        PP->>PP: No AP2 mandate → build basic mandate (is_valid=true)
        PP->>PP: MandateValidator.validate_payment_mandate()
        PP->>PP: FraudEngine.calculate_fraud_score()<br/>(no AP2 mandate → base score only)
        alt fraud_score < 0.7
            PP->>PP: payment_network_agent: route_network() → VISA
            PP->>PP: payment_network_agent: optimize_routing() via Gemini LLM
            PP->>GP: Authorize sale<br/>{ amount, currency, card: from verified L1, product, merchant }
            GP-->>PP: { success, authorization_code, transaction_id, response_code }
            PP->>DB: AuditLogger: payment_authorized
            PP-->>Merch: { status: authorized, authorization_code,<br/>transaction_id, network, fraud_score }
            Merch->>Merch: Set session status → completed
            Merch-->>UI: { status: completed,<br/>totals: [ subtotal, tax, total ] (minor units),<br/>order: { order_id, transaction_id, network,<br/>authorization_code, processor_response, fraud_score } }
            UI->>User: Order Confirmed — subtotal + tax breakdown shown<br/>Badge: UCP REST · dev.ucp.checkout
        else fraud_score >= 0.7
            PP-->>Merch: { status: declined, decline_reason, fraud_score }
            Merch->>Merch: Set session status → canceled
            Merch-->>UI: { status: canceled, decline_reason, fraud_score }
            UI->>User: Transaction Declined
        end
    end
```

---

## Flow 3 — UCP A2A

Same UCP checkout flow as REST but all messages are routed through the A2A Server
as typed `dev.ucp.checkout.*` messages. The A2A server maps each type to the
corresponding Merchant Server REST call. Uses a 90s timeout for the complete message
since the merchant then calls the Payment Processor which calls Global Payments.
Requires all three servers running.

**Credential layer:** Same as UCP REST — SD-JWT PaymentCredential (L1) is presented
at completion. The A2A server forwards it transparently; the Merchant verifies it.
No Verifiable Intent mandate chain — no agent delegation in this flow.

**Signature note:** The A2A server does not hold the user's private key, so
`X-Signature` is not forwarded. The Merchant allows unsigned A2A-forwarded
requests (A2A compat path).

```mermaid
sequenceDiagram
    actor User
    participant UI as Browser (UI)
    participant A2A as A2A Server<br/>:9000
    participant CI as Credential Issuer<br/>:8082
    participant Merch as Merchant Server<br/>:8081
    participant PP as Payment Processor<br/>:8080
    participant GP as Global Payments<br/>stagegw.transnox.com
    participant DB as SQLite DB

    User->>UI: Transport: UCP A2A → Shop Now
    UI->>Merch: POST /api/v1/ucp/catalog/search { pagination: { limit: 20 } }
    Merch-->>UI: { products: [ { id, title, price_range, variants, metadata } ] }
    UI->>User: Product grid displayed
    User->>UI: Select product

    rect rgb(220, 252, 231)
        Note over UI,Merch: Step 1 — Send dev.ucp.checkout.create via A2A
        UI->>A2A: POST /ucp/messages/send<br/>{ id: msg_..., type: dev.ucp.checkout.create,<br/>  from_did: user_did,<br/>  body: { line_items, buyer, payment } }
        A2A->>A2A: is_ucp_message() → true
        A2A->>A2A: Log to message_log (timeout: 15s)
        A2A->>Merch: POST /api/v1/ucp/checkout-sessions<br/>Headers: UCP-Agent: did="user_did", Idempotency-Key, Request-Id<br/>(no X-Signature — A2A server doesn't hold user private key)
        Merch->>Merch: enforce_ucp_auth() → DID present, no sig → allow (A2A compat)
        Merch->>Merch: Create session cs_..., compute totals
        Merch-->>A2A: { id: cs_..., status: ready_for_complete, totals (minor units) }
        A2A-->>UI: { status: routed, message_id: msg_..., result: { id: cs_... } }
        UI->>UI: Extract session id from result.result
    end

    rect rgb(220, 252, 231)
        Note over UI,GP: Step 2 — Send dev.ucp.checkout.complete via A2A
        UI->>A2A: POST /ucp/messages/send<br/>{ id: msg_..., type: dev.ucp.checkout.complete,<br/>  from_did: user_did,<br/>  body: { session_id: cs_...,<br/>    payment: { handler, modality,<br/>      payment_credential: &lt;SD-JWT L1 PaymentCredential&gt; } } }
        A2A->>A2A: is_ucp_message() → true
        A2A->>A2A: Log to message_log (timeout: 90s — GP call)
        A2A->>Merch: POST /api/v1/ucp/checkout-sessions/{id}/complete<br/>(no X-Signature — A2A compat)
        Merch->>Merch: enforce_ucp_auth() → DID present, no sig → allow (A2A compat)
        Merch->>CI: GET /issuer/public-key (cached)
        CI-->>Merch: { public_key_pem, issuer_did }
        Merch->>Merch: verify_payment_credential() → verify bank sig, extract card details
        Merch->>PP: POST /api/v1/payments/authorize<br/>{ user_id, amount, merchant_id, product_name,<br/>  modality, ap2_mandate: null,<br/>  verified_payment: { card_number, exp_month, exp_year, cvv, card_network } }
        PP->>PP: FraudEngine.calculate_fraud_score()
        alt fraud_score < 0.7
            PP->>PP: payment_network_agent: route_network() → VISA
            PP->>PP: payment_network_agent: optimize_routing() via Gemini LLM
            PP->>GP: Authorize sale<br/>{ amount, currency, card: from verified L1, product, merchant }
            GP-->>PP: { success, authorization_code, transaction_id, response_code }
            PP->>DB: AuditLogger: payment_authorized
            PP-->>Merch: { status: authorized, authorization_code, fraud_score }
            Merch->>Merch: Set session status → completed
            Merch-->>A2A: { status: completed,<br/>totals: [ subtotal, tax, total ],<br/>order: { order_id, transaction_id, network,<br/>authorization_code, processor_response, fraud_score } }
            A2A-->>UI: { status: routed, result: { status: completed, order: {...} } }
            UI->>User: Order Confirmed — subtotal + tax breakdown shown<br/>Badge: UCP A2A · dev.ucp.checkout
        else fraud_score >= 0.7
            PP-->>Merch: { status: declined, decline_reason, fraud_score }
            Merch->>Merch: Set session status → canceled
            Merch-->>A2A: { status: canceled, decline_reason, fraud_score }
            A2A-->>UI: { status: routed, result: { status: canceled, ... } }
            UI->>User: Transaction Declined
        end
    end
```

---

## Comparison

| | UCP REST | UCP A2A |
|---|---|---|
| Transport | Browser → Merchant direct | Browser → A2A Server → Merchant → Processor |
| Product selection | Catalog grid (`POST /ucp/catalog/search` on :8081) | Catalog grid (`POST /ucp/catalog/search` on :8081) |
| Session owner | Merchant Server (:8081) | Merchant Server (:8081) |
| Message format | JSON REST body | Typed UCP message `{ id, type, from_did, body }` |
| Caller identity | `UCP-Agent: did="..."` + `X-Signature` (ECDSA P-256) | `UCP-Agent: did="..."`, no signature (A2A compat) |
| Signature verified | Yes — Merchant `enforce_ucp_auth()` via did:key decode | No — DID present, no sig, logged as warning |
| Payment credential | SD-JWT L1 PaymentCredential — bank ECDSA signature verified by Merchant | Same — forwarded transparently by A2A server |
| Verifiable Intent (VI) | Not applicable — no agent delegation in this flow | Not applicable — user acts directly |
| Mandate chain | None (basic mandate built on Processor, field validation only) | None (same) |
| Fraud score | Base score (no AP2 mandate) | Base score (no AP2 mandate) |
| Payment authorization | Merchant → Processor /payments/authorize → Global Payments | Merchant → Processor /payments/authorize → Global Payments |
| Card details source | Extracted from verified SD-JWT L1 by Merchant | Same |
| A2A server required | No | Yes (port 9000) |
| Complete timeout | N/A (direct) | 90s (GP call via A2A → Merchant → Processor chain) |
| Key difference | Signed caller identity end-to-end | Demonstrates A2A message routing layer |

Both flows produce the same outcome. The difference is *how* messages reach the
merchant — direct HTTP vs routed through the A2A message bus. Neither flow uses
a Verifiable Intent mandate chain. For agent delegation with fraud reduction, use
**Flow 4 — UCP + AP2** (`UCP_AP2_FLOW.md`).
