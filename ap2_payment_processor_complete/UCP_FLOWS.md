# UCP Flows — REST and A2A

## Flow 2 — UCP REST

User picks a product from the catalog. Browser creates a UCP checkout session
and completes it in two direct REST calls to the Payment Processor.
No mandate chain. No A2A server involved.
Authorization goes to the real Global Payments staging API via `payment_network_agent`.

```mermaid
sequenceDiagram
    actor User
    participant UI as Browser (UI)
    participant PP as Payment Processor<br/>:8080
    participant GP as Global Payments<br/>stagegw.transnox.com
    participant DB as SQLite DB

    User->>UI: Transport: UCP REST → Shop Now
    UI->>PP: GET /api/v1/ucp/products
    PP-->>UI: { products: [ { id, name, price, merchant, emoji } ] }
    UI->>User: Product grid displayed
    User->>UI: Select product (e.g. White Running Shoes $89.99)

    rect rgb(219, 234, 254)
        Note over UI,PP: Step 1 — Create Checkout Session
        UI->>PP: POST /api/v1/ucp/checkout-sessions<br/>{ line_items: [{ id, name, quantity:1, unit_price }],<br/>  buyer: { user_id, user_did },<br/>  payment: { handler: ap2, modality: human_not_present } }<br/>Headers: UCP-Agent, Idempotency-Key, Request-Id
        PP->>PP: Generate session id cs_...
        PP->>PP: Compute totals (subtotal + 8% tax)
        PP->>PP: Set status → ready_for_complete
        PP-->>UI: { id: cs_..., status: ready_for_complete,<br/>totals: { subtotal, tax, total } }
    end

    rect rgb(219, 234, 254)
        Note over UI,GP: Step 2 — Complete Session
        UI->>PP: POST /api/v1/ucp/checkout-sessions/{id}/complete<br/>{ payment: { handler: ap2, modality: human_not_present,<br/>  credential_ref: visa_token_default } }
        PP->>PP: No AP2 extension — build basic mandate
        PP->>PP: MandateValidator.validate_payment_mandate()
        PP->>PP: FraudEngine.calculate_fraud_score()<br/>(no AP2 mandate → higher base score)
        alt fraud_score < 0.7
            PP->>PP: payment_network_agent: route_network() → VISA
            PP->>PP: payment_network_agent: optimize_routing() via Gemini LLM
            PP->>GP: Authorize sale<br/>{ amount, currency, card: 4111..., product, merchant }
            GP-->>PP: { success, authorization_code, transaction_id, response_code }
            PP->>DB: AuditLogger: payment_authorized
            PP->>PP: Set session status → completed
            PP-->>UI: { status: completed,<br/>totals: { subtotal, tax, total },<br/>order: { order_id, transaction_id, network,<br/>authorization_code, processor_response, fraud_score } }
            UI->>User: Order Confirmed — subtotal + tax breakdown shown<br/>Badge: UCP REST · dev.ucp.checkout
        else fraud_score >= 0.7
            PP->>PP: Set session status → canceled
            PP-->>UI: { status: canceled, decline_reason, fraud_score }
            UI->>User: Transaction Declined
        end
    end
```

---

## Flow 3 — UCP A2A

Same UCP checkout flow as REST but all messages are routed through the A2A Server
as typed `dev.ucp.checkout.*` messages. The A2A server maps each type to the
corresponding processor REST call. Uses a 90s timeout for the complete message
since it calls Global Payments. Requires both servers running.

```mermaid
sequenceDiagram
    actor User
    participant UI as Browser (UI)
    participant A2A as A2A Server<br/>:9000
    participant PP as Payment Processor<br/>:8080
    participant GP as Global Payments<br/>stagegw.transnox.com
    participant DB as SQLite DB

    User->>UI: Transport: UCP A2A → Shop Now
    UI->>PP: GET /api/v1/ucp/products
    PP-->>UI: { products: [...] }
    UI->>User: Product grid displayed
    User->>UI: Select product

    rect rgb(220, 252, 231)
        Note over UI,PP: Step 1 — Send dev.ucp.checkout.create via A2A
        UI->>A2A: POST /ucp/messages/send<br/>{ id: msg_..., type: dev.ucp.checkout.create,<br/>  from_did: user_did,<br/>  body: { line_items, buyer, payment } }
        A2A->>A2A: is_ucp_message() → true
        A2A->>A2A: Log to message_log (timeout: 15s)
        A2A->>PP: POST /api/v1/ucp/checkout-sessions<br/>Headers: UCP-Agent: did=user_did, Idempotency-Key, Request-Id
        PP->>PP: Create session cs_..., compute totals
        PP-->>A2A: { id: cs_..., status: ready_for_complete, totals }
        A2A-->>UI: { status: routed, message_id: msg_..., result: { id: cs_... } }
        UI->>UI: Extract session id from result.result
    end

    rect rgb(220, 252, 231)
        Note over UI,GP: Step 2 — Send dev.ucp.checkout.complete via A2A
        UI->>A2A: POST /ucp/messages/send<br/>{ id: msg_..., type: dev.ucp.checkout.complete,<br/>  from_did: user_did,<br/>  body: { session_id: cs_..., payment: { handler, modality, credential_ref } } }
        A2A->>A2A: is_ucp_message() → true
        A2A->>A2A: Log to message_log (timeout: 90s — GP call)
        A2A->>PP: POST /api/v1/ucp/checkout-sessions/{id}/complete
        PP->>PP: FraudEngine.calculate_fraud_score()
        alt fraud_score < 0.7
            PP->>PP: payment_network_agent: route_network() → VISA
            PP->>PP: payment_network_agent: optimize_routing() via Gemini LLM
            PP->>GP: Authorize sale<br/>{ amount, currency, card: 4111..., product, merchant }
            GP-->>PP: { success, authorization_code, transaction_id, response_code }
            PP->>DB: AuditLogger: payment_authorized
            PP->>PP: Set session status → completed
            PP-->>A2A: { status: completed,<br/>totals: { subtotal, tax, total },<br/>order: { order_id, transaction_id, network,<br/>authorization_code, processor_response, fraud_score } }
            A2A-->>UI: { status: routed, result: { status: completed, order: {...} } }
            UI->>User: Order Confirmed — subtotal + tax breakdown shown<br/>Badge: UCP A2A · dev.ucp.checkout
        else fraud_score >= 0.7
            PP->>PP: Set session status → canceled
            PP-->>A2A: { status: canceled, decline_reason, fraud_score }
            A2A-->>UI: { status: routed, result: { status: canceled, ... } }
            UI->>User: Transaction Declined
        end
    end
```

---

## Comparison

| | UCP REST | UCP A2A |
|---|---|---|
| Transport | Browser → Processor direct | Browser → A2A Server → Processor |
| Product selection | Catalog grid (`GET /ucp/products`) | Catalog grid (`GET /ucp/products`) |
| Message format | JSON REST body | Typed UCP message `{ id, type, from_did, body }` |
| A2A server required | No | Yes (port 9000) |
| Mandate chain | None (basic mandate, field validation only) | None (same) |
| Fraud score | Base score (no AP2 mandate) | Base score (no AP2 mandate) |
| Payment authorization | Real — Global Payments API | Real — Global Payments API |
| Auth code in response | Yes (`authorization_code`) | Yes (`authorization_code`) |
| Tax breakdown in UI | Yes (subtotal + 8% tax shown) | Yes (subtotal + 8% tax shown) |
| Complete timeout | N/A (direct) | 90s (GP call via A2A handler) |
| Key difference | Simplest UCP path | Demonstrates A2A message routing layer |

Both flows show the same end result. The difference is *how* the messages
reach the processor — direct HTTP vs routed through the A2A message bus
using typed `dev.ucp.checkout.*` messages.

Neither flow uses an AP2 mandate chain. For fraud score reduction via AP2,
use **Flow 4 — UCP + AP2**.
