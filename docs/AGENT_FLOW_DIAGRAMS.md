# Agent Flow Diagrams

Mermaid sequence diagrams for AP2 — Autonomous Shopping and the
registration flows shared across all flows.

> UCP flow diagrams (Flows 2, 3) are in `UCP_FLOWS.md`.
> Flow 4 (UCP + AP2) diagram is in `UCP_AP2_FLOW.md`.
> Flow 5 (UCP + Agent) follows the same sequence as Flow 4 at the Merchant/Processor
> level — the difference is the agent signs L3 server-side instead of the browser.

---

## Registration Flows (all flows)

### User Registration

```mermaid
sequenceDiagram
    participant User
    participant IDS as Identity Service (Processor :8080)
    participant DB as SQLite DB

    User->>IDS: POST /api/v1/users/generate-keys { user_id }
    Note over IDS: Generate ECDSA P-256 key pair
    Note over IDS: Derive DID from public key (did:key:z...)
    IDS->>DB: Store User (DID, public_key, did_document)
    IDS->>User: { did, private_key, public_key, did_document }
    Note over User: Private key stored in browser localStorage
    Note over User: ⚠️ Demo only — production: user's own wallet
```

### Merchant Registration

```mermaid
sequenceDiagram
    participant Merchant
    participant IDS as Identity Service (Processor :8080)
    participant CS as Credential Service
    participant TR as Trust Registry
    participant DB as SQLite DB

    Merchant->>IDS: POST /api/v1/merchants/generate-keys
    Note over IDS: Generate keys and DID
    IDS->>DB: Store Merchant (DID, public_key, did_document)
    IDS->>CS: Register merchant DID
    CS->>TR: Get Business Registry Authority keys
    TR->>CS: Return mock authority DID
    Note over CS: Issue MerchantCredential<br/>Claims: businessName, registrationNumber, MCC<br/>Signed by authority
    CS->>DB: Store MerchantCredential (valid 2 years)
    CS->>Merchant: { DID, keys, MerchantCredential }
```

### Agent Registration

```mermaid
sequenceDiagram
    participant Admin
    participant IDS as Identity Service (Processor :8080)
    participant CS as Credential Service
    participant TR as Trust Registry
    participant DB as SQLite DB

    Admin->>IDS: POST /api/v1/agents/generate-keys { agent_type: shopping }
    Note over IDS: Generate keys, DID, encrypt private key for DB storage
    IDS->>DB: Store Agent with encrypted private key
    IDS->>CS: Register agent DID
    CS->>TR: Get Agent Certification Authority keys
    TR->>CS: Return mock authority DID
    Note over CS: Issue AgentCapabilityCredential<br/>Capabilities: [product_search, cart_management, payment_authorization]<br/>Signed by authority
    CS->>DB: Store AgentCapabilityCredential (valid 1 year)
    CS->>Admin: { DID, keys, AgentCapabilityCredential }
```

---

## AP2 — Autonomous Shopping (Complete Multi-Agent A2A Flow)

The full 7-step shopping agent workflow, from intent to Global Payments authorization.

```mermaid
sequenceDiagram
    participant User
    participant Orch as Orchestrator /api/v1/multi-agent/orchestrate-stream
    participant SA as Shopping Agent (LangGraph)
    participant MA as Merchant Agent POST /agents/merchant/receive
    participant FA as Fraud Agent POST /agents/fraud/receive
    participant PA as Payment Agent POST /agents/payment/receive
    participant GP as Global Payments stagegw.transnox.com
    participant DB as SQLite DB

    rect rgb(255, 250, 240)
        Note over User: Pre-condition: user creates intent mandate
        User->>Orch: POST /api/v1/mandates/intent { intent, max_price, signature }
        Orch->>DB: Store IntentMandate (user_signature, expires 24h)
        Orch->>User: { intent_mandate_id }
    end

    User->>Orch: POST /api/v1/multi-agent/orchestrate-stream { user_did, intent, max_price }

    rect rgb(240, 248, 255)
        Note over Orch,SA: Step 0 — Verify Intent Mandate
        SA->>DB: Query IntentMandate (user_id, is_valid=true)
        DB->>SA: Return IntentMandate ✓
        Note over SA: Verify not expired
    end

    rect rgb(240, 248, 255)
        Note over SA: Steps 1–3 — AI Calls (Vertex AI / Gemini)
        SA->>SA: Step 1: Interpret intent → structured JSON
        SA->>SA: Step 2: Generate 3 product listings (AI-generated)
        SA->>SA: Step 3: Compare and select best product
    end

    rect rgb(240, 255, 240)
        Note over SA,DB: Step 4 — Cart Mandate
        SA->>DB: Load agent private key (encrypted)
        SA->>DB: Verify AgentCapabilityCredential (payment_authorization)
        SA->>DB: Query AgentAuthorizationCredential (user→agent VC)
        Note over SA: Verify VC scope: amount, merchant, expiry
        SA->>DB: Verify MerchantCredential
        Note over SA: Agent signs cart data with its own ECDSA key
        SA->>DB: Store CartMandate (agent_signature, intent_mandate_id)
    end

    rect rgb(255, 250, 240)
        Note over SA,DB: Step 5 — Payment Mandate
        SA->>DB: Verify cart exists
        Note over SA: Agent signs payment mandate with its own key
        SA->>DB: Store PaymentMandate
    end

    SA->>Orch: Return { cart_mandate, payment_mandate, selected_product }

    rect rgb(255, 245, 255)
        Note over Orch,MA: Orchestrator → Merchant Agent (A2A)
        Orch->>MA: POST /agents/merchant/receive { type: create_cart, cart_mandate }
        MA->>DB: Verify shopping agent AgentCapabilityCredential
        MA->>DB: Verify user VC signature and scope
        MA->>DB: Verify MerchantCredential
        MA->>DB: Create cart record
        MA->>FA: POST /agents/fraud/receive { type: fraud_check } (fire-and-forget)
        MA->>Orch: 200 OK
    end

    rect rgb(255, 255, 240)
        Note over FA,DB: Fraud Agent Processing
        FA->>DB: Verify merchant agent AgentCapabilityCredential
        FA->>DB: Query user transaction history
        FA->>FA: Calculate fraud score (velocity, amount, patterns)
        alt fraud_score >= 0.85
            FA->>MA: 400 Error: Transaction blocked
        else fraud_score < 0.85
            FA->>PA: POST /agents/payment/receive { payment_mandate, risk_score }
        end
    end

    rect rgb(245, 255, 245)
        Note over PA,GP: Payment Agent → Global Payments
        PA->>DB: Verify fraud agent AgentCapabilityCredential
        PA->>DB: Verify PaymentMandate exists
        PA->>PA: Route to network (VISA / Mastercard)
        PA->>GP: Authorize sale { amount, currency, card }
        alt Authorized
            GP->>PA: { transaction_id, auth_code, status: approved }
            PA->>DB: Store transaction result
        else Declined
            GP->>PA: { status: declined, reason }
        end
    end

    Orch->>User: Stream each step result via SSE
```

---

## VC Ecosystem — Who Issues What

```mermaid
graph TB
    subgraph TR[Trust Registry]
        BRA[Business Registry Authority<br/>Issues: MerchantCredentials]
        ACA[Agent Certification Authority<br/>Issues: AgentCapabilityCredentials]
        FR[Financial Regulator<br/>Issues: PaymentProcessorCredentials]
    end

    subgraph Entities
        User[User]
        Merchant[Merchant]
        Agent[Shopping Agent]
        Processor[Payment Processor]
    end

    subgraph VCs[Verifiable Credentials]
        AAC[AgentAuthorizationCredential<br/>maxAmount, validUntil, allowedMerchants<br/>Self-issued by User]
        MC[MerchantCredential<br/>businessName, registrationNumber, MCC<br/>Valid 2 years]
        ACC[AgentCapabilityCredential<br/>capabilities, securityAudit<br/>Valid 1 year]
        PPC[PaymentProcessorCredential<br/>licenseNumber, compliance<br/>Valid 3 years]
    end

    User -->|issues| AAC
    AAC -->|authorizes| Agent

    BRA -->|issues| MC
    MC -->|certifies| Merchant

    ACA -->|issues| ACC
    ACC -->|certifies| Agent

    FR -->|issues| PPC
    PPC -->|certifies| Processor

    AAC -.->|verified in| Payment[Flow 1 — Payment]
    MC -.->|verified in| Payment
    ACC -.->|verified in| Payment

    style TR fill:#e1f5ff
    style VCs fill:#fff4e1
    style Payment fill:#e8f5e9
```

---

## Cart Mandate Creation — Scope Checks

```mermaid
flowchart TD
    Start([User initiates shopping]) --> VerifyAgent{Agent certified?<br/>AgentCapabilityCredential}
    VerifyAgent -->|Yes| VerifyMerchant{Merchant legitimate?<br/>MerchantCredential}
    VerifyAgent -->|No| R1[❌ Agent not certified]
    VerifyMerchant -->|Yes| LoadVC[Load user VC from DB<br/>AgentAuthorizationCredential]
    VerifyMerchant -->|No| R2[❌ Merchant not legitimate]
    LoadVC --> CheckAmount{amount ≤ maxAmount?}
    CheckAmount -->|Yes| CheckExpiry{validUntil > now?}
    CheckAmount -->|No| R3[❌ Amount exceeds VC scope]
    CheckExpiry -->|Yes| CheckMerchant{merchant in allowedMerchants?}
    CheckExpiry -->|No| R4[❌ VC expired]
    CheckMerchant -->|Yes| Sign[Agent signs cart with its own ECDSA key]
    CheckMerchant -->|No| R5[❌ Merchant not in VC scope]
    Sign --> Store[(Store CartMandate in DB)]
    Store --> Send[Send to Merchant Agent via A2A]
    Send --> End([✅ Cart sent])

    style R1 fill:#ffebee
    style R2 fill:#ffebee
    style R3 fill:#ffebee
    style R4 fill:#ffebee
    style R5 fill:#ffebee
    style End fill:#e8f5e9
```

---

## Database Entity Relationships

```mermaid
erDiagram
    User ||--o{ VerifiableCredential : issues
    Agent ||--o{ VerifiableCredential : receives
    Merchant ||--o{ VerifiableCredential : receives

    User ||--o{ IntentMandate : creates
    IntentMandate ||--o| CartMandate : "leads to"
    CartMandate ||--|| PaymentMandate : "leads to"
    PaymentMandate ||--|| Transaction : "results in"

    User {
        string did PK
        string user_id
        text public_key
        json did_document
        datetime created_at
    }

    VerifiableCredential {
        string credential_id PK
        string issuer_did FK
        string subject_did FK
        string credential_type
        json credential_data
        datetime issued_at
        datetime expires_at
        boolean revoked
    }

    IntentMandate {
        string id PK
        string user_id FK
        text intent_text
        json conditions
        string signature
        datetime created_at
        datetime expires_at
    }

    CartMandate {
        string id PK
        string intent_mandate_id FK
        string merchant_id FK
        string user_id FK
        json items
        float total_price
        string agent_signature
        json agent_credential
        datetime created_at
    }

    PaymentMandate {
        string id PK
        string cart_mandate_id FK
        string modality
        float amount
        string credential_ref
        datetime created_at
    }

    Transaction {
        string id PK
        string payment_mandate_id FK
        string merchant_id FK
        string user_id FK
        float amount
        string status
        string network
        float fraud_score
        datetime created_at
    }
```
