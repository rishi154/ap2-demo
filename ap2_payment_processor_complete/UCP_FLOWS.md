# UCP Flows — REST and A2A

## Flow 2 — UCP REST

Browser talks directly to the Payment Processor via two REST calls.
No mandate chain. No A2A server involved.
Authorization goes to the real Global Payments staging API via `payment_network_agent`.

```mermaid
sequenceDiagram
    actor User
    participant UI as Browser (UI)
    participant PP as Payment Processor<br/>:8080
    participant GP as Global Payments<br/>stagegw.transnox.com
    participant DB as SQLite DB

    User->>UI: Select intent, budget<br/>Transport: UCP REST → Shop Now

    rect rgb(219, 234, 254)
        Note over UI,PP: Step 1 — Create Checkout Session
        UI->>PP: POST /api/v1/ucp/checkout-sessions<br/>{ line_items, buyer, payment: { handler: ap2, modality: human_not_present } }<br/>Headers: UCP-Agent, Idempotency-Key, Request-Id
        PP->>PP: Generate session id cs_...
        PP->>PP: Compute totals (subtotal + 8% tax)
        PP->>PP: Set status → ready_for_complete
        PP-->>UI: { id: cs_..., status: ready_for_complete, totals }
    end

    rect rgb(219, 234, 254)
        Note over UI,GP: Step 2 — Complete Session
        UI->>PP: POST /api/v1/ucp/checkout-sessions/{id}/complete<br/>{ payment: { handler: ap2, modality: human_not_present, credential_ref: visa_token_default } }
        PP->>PP: No AP2 extension present — build basic mandate
        PP->>PP: MandateValidator.validate_payment_mandate()
        PP->>PP: FraudEngine.calculate_fraud_score()<br/>(no valid mandate → higher base score)
        alt fraud_score < 0.7
            PP->>PP: payment_network_agent: route_network() → VISA
            PP->>PP: payment_network_agent: optimize_routing() via Gemini LLM
            PP->>GP: Authorize sale<br/>{ amount, currency, card: 4111..., product, merchant }
            GP-->>PP: { success, authorization_code, transaction_id, response_code }
            PP->>DB: AuditLogger: payment_authorized
            PP->>PP: Build order { order_id, transaction_id, network, authorization_code, fraud_score }
            PP->>PP: Set session status → completed
            PP-->>UI: { status: completed, order: { order_id, transaction_id, network,<br/>authorization_code, processor_response, fraud_score } }
            UI->>User: Order Confirmed<br/>Badge: UCP REST · dev.ucp.checkout
        else fraud_score >= 0.7
            PP->>PP: Set session status → canceled
            PP-->>UI: { status: canceled, decline_reason, fraud_score }
            UI->>User: Transaction Declined
        end
    end
```

---

## Flow 3 — UCP A2A

Same UCP checkout session flow but messages are routed through the A2A Server
as typed UCP messages. The A2A server maps message types to processor REST calls.
Authorization goes to the real Global Payments staging API via `payment_network_agent`.
Requires both servers running.

```mermaid
sequenceDiagram
    actor User
    participant UI as Browser (UI)
    participant A2A as A2A Server<br/>:9000
    participant PP as Payment Processor<br/>:8080
    participant GP as Global Payments<br/>stagegw.transnox.com
    participant DB as SQLite DB

    User->>UI: Select intent, budget<br/>Transport: UCP A2A → Shop Now

    rect rgb(220, 252, 231)
        Note over UI,A2A: Step 1 — Send dev.ucp.checkout.create via A2A
        UI->>A2A: POST /ucp/messages/send<br/>{ id: msg_..., type: dev.ucp.checkout.create, from_did: user_did,<br/>  body: { line_items, buyer, payment } }
        A2A->>A2A: is_ucp_message("dev.ucp.checkout.create") → true
        A2A->>A2A: Log message to message_log
        A2A->>PP: POST /api/v1/ucp/checkout-sessions<br/>{ line_items, buyer, payment }<br/>Headers: UCP-Agent: did=user_did, Idempotency-Key, Request-Id
        PP->>PP: Create session cs_...
        PP->>PP: Set status → ready_for_complete
        PP-->>A2A: { id: cs_..., status: ready_for_complete, totals }
        A2A-->>UI: { status: routed, message_id: msg_..., result: { id: cs_..., ... } }
        UI->>UI: Extract session from result.result
    end

    rect rgb(220, 252, 231)
        Note over UI,GP: Step 2 — Send dev.ucp.checkout.complete via A2A
        UI->>A2A: POST /ucp/messages/send<br/>{ id: msg_..., type: dev.ucp.checkout.complete, from_did: user_did,<br/>  body: { session_id: cs_..., payment: { handler, modality, credential_ref } } }
        A2A->>A2A: is_ucp_message("dev.ucp.checkout.complete") → true
        A2A->>A2A: Extract session_id from body
        A2A->>A2A: Log message to message_log
        A2A->>PP: POST /api/v1/ucp/checkout-sessions/{id}/complete<br/>{ payment: { handler: ap2, modality, credential_ref } }
        PP->>PP: FraudEngine.calculate_fraud_score()
        alt fraud_score < 0.7
            PP->>PP: payment_network_agent: route_network() → VISA
            PP->>PP: payment_network_agent: optimize_routing() via Gemini LLM
            PP->>GP: Authorize sale<br/>{ amount, currency, card: 4111..., product, merchant }
            GP-->>PP: { success, authorization_code, transaction_id, response_code }
            PP->>DB: AuditLogger: payment_authorized
            PP->>PP: Set session status → completed
            PP-->>A2A: { status: completed, order: { order_id, transaction_id, network,<br/>authorization_code, processor_response, fraud_score } }
            A2A-->>UI: { status: routed, result: { status: completed, order: {...} } }
            UI->>User: Order Confirmed<br/>Badge: UCP A2A · dev.ucp.checkout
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
| Transport | Browser → Processor | Browser → A2A Server → Processor |
| Message format | JSON REST body | Typed UCP message `{ id, type, from_did, body }` |
| A2A server required | No | Yes (port 9000) |
| Mandate chain | None | None |
| Fraud score | Base score (no AP2) | Base score (no AP2) |
| Payment authorization | Real — Global Payments API | Real — Global Payments API |
| Auth code in response | Yes (`authorization_code`) | Yes (`authorization_code`) |
| Key difference | Simplest path | Shows agent message routing layer |

Both flows produce the same end result. The difference is *how* the message
reaches the processor — direct HTTP vs routed through the A2A message bus
using UCP-typed messages (`dev.ucp.checkout.*`).

Both flows call the real Global Payments staging API via `payment_network_agent`,
the same agent used by the Streaming Multi-Agent flow.
