# AP2 Execution Flow - Mermaid Diagrams

## Diagram 1: User Registration Flow

```mermaid
sequenceDiagram
    participant User
    participant API as Payment Processor API
    participant DB as Database
    participant Keys as test_keys.json
    
    User->>API: POST /api/v1/users/generate-keys
    Note over API: Generate P-256 ECDSA key pair
    Note over API: Generate DID from public key<br/>did:key:z6Mk...
    Note over API: Create W3C DID Document
    API->>DB: Store User (DID, public_key, did_document)
    API->>Keys: Save private key keyed by DID
    Note over API: Issue AgentAuthorizationCredential<br/>Scope: $1000, 1yr, merchant_demo_001<br/>User signs with private key
    API->>DB: Store VC (issuer=user, subject=agent)
    API->>User: Return DID, keys, VC info
```

## Diagram 2: Merchant Registration Flow

```mermaid
sequenceDiagram
    participant Merchant
    participant API as Payment Processor API
    participant TR as Trust Registry
    participant DB as Database
    
    Merchant->>API: POST /api/v1/merchants/generate-keys
    Note over API: Generate keys, DID, DID document
    API->>DB: Store Merchant
    API->>TR: Get Business Registry Authority keys
    TR->>API: Return mock authority (did:key:z6MkBusinessRegistry)
    Note over API: Issue MerchantCredential<br/>Authority signs with their key<br/>Claims: businessName, registrationNumber, MCC
    API->>DB: Store MerchantCredential (valid 2 years)
    API->>Merchant: Return DID, keys, MerchantCredential
```

## Diagram 3: Agent Registration Flow

```mermaid
sequenceDiagram
    participant Admin
    participant API as Payment Processor API
    participant TR as Trust Registry
    participant DB as Database
    
    Admin->>API: POST /api/v1/agents/generate-keys<br/>(agent_type: shopping)
    Note over API: Generate keys, DID, DID document<br/>Encrypt private key for storage
    API->>DB: Store Agent (with encrypted private key)
    API->>TR: Get Agent Certification Authority keys
    TR->>API: Return mock authority (did:key:z6MkAgentCertAuthority)
    Note over API: Issue AgentCapabilityCredential<br/>Capabilities: [product_search, cart_management]<br/>Authority signs with their key
    API->>DB: Store AgentCapabilityCredential (valid 1 year)
    API->>Admin: Return DID, keys, AgentCapabilityCredential
```

## Diagram 4: Complete Transaction Flow

```mermaid
sequenceDiagram
    participant User
    participant SA as Shopping Agent
    participant A2A as A2A Server
    participant MA as Merchant Agent
    participant FA as Fraud Agent
    participant PN as Payment Network
    participant DB as Database
    
    User->>SA: POST /multi-agent/shop<br/>"Buy laptop under $1000"
    
    Note over SA,DB: PHASE 1: Intent Mandate
    SA->>DB: Create Intent Mandate (user signs)
    
    Note over SA,DB: PHASE 2: Cart Mandate + VC
    Note over SA: Verify agent certification<br/>✓ AgentCapabilityCredential valid<br/>✓ Has payment_authorization capability
    Note over SA: Verify merchant legitimacy<br/>✓ MerchantCredential valid<br/>✓ Issued by Business Registry
    SA->>DB: Retrieve user's AgentAuthorizationCredential
    Note over SA: Verify VC scope:<br/>✓ maxAmount: $899 <= $1000<br/>✓ validUntil: not expired<br/>✓ merchant in allowedMerchants
    Note over SA: Create cart with items<br/>Agent signs cart<br/>User signs cart
    SA->>DB: Store Cart Mandate with VC
    
    Note over SA,MA: PHASE 3: A2A Communication (DIDComm)
    Note over SA: Create DIDComm message<br/>Sign locally with ES256<br/>(private key stays in agent scope)
    SA->>A2A: Send pre-signed DIDComm message
    Note over A2A: Verify JWS signature<br/>using agent's public key
    A2A->>MA: Route verified message to merchant
    Note over MA: Verify VC signature (user's pubkey)<br/>Verify VC scope<br/>Verify cart signatures
    MA->>DB: Sign and update Cart Mandate
    
    Note over SA,PN: PHASE 4: Payment Processing
    SA->>DB: Create Payment Mandate
    SA->>FA: Analyze transaction for fraud
    FA->>SA: fraud_score: 0.15 (low risk)
    SA->>PN: Route payment (select network)
    PN->>SA: network: visa
    Note over SA: Process payment via external API
    SA->>DB: Store Transaction (status: completed)
    
    SA->>User: Return success with transaction_id
```

## Diagram 5: VC Verification Flow (Merchant Side)

```mermaid
sequenceDiagram
    participant MA as Merchant Agent
    participant TR as Trust Registry
    participant DB as Database
    
    Note over MA: Receive Cart Mandate<br/>with agent_credential (VC)
    
    MA->>MA: Extract VC from cart_mandate
    
    MA->>TR: Is issuer trusted for<br/>AgentAuthorizationCredential?
    TR->>MA: YES (self-issued allowed)
    
    MA->>DB: Get user's public key
    DB->>MA: Return public_key_pem
    
    Note over MA: Verify VC signature<br/>using user's public key
    Note over MA: ✓ Signature valid
    
    Note over MA: Check VC expiration
    Note over MA: ✓ Not expired
    
    MA->>DB: Check revocation status
    DB->>MA: Not revoked
    Note over MA: ✓ Not revoked
    
    Note over MA: Verify scope:<br/>✓ cart_total <= maxAmount<br/>✓ merchant_did in allowedMerchants<br/>✓ current_time < validUntil
    
    Note over MA: ✅ VC VERIFIED<br/>Accept cart mandate
```

## Diagram 6: Multi-Entity VC Ecosystem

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
        AAC[AgentAuthorizationCredential<br/>maxAmount: $1000<br/>validUntil: 1 year<br/>Self-issued by User]
        MC[MerchantCredential<br/>businessName, registrationNumber<br/>Valid: 2 years]
        ACC[AgentCapabilityCredential<br/>capabilities, securityAudit<br/>Valid: 1 year]
        PPC[PaymentProcessorCredential<br/>licenseNumber, compliance<br/>Valid: 3 years]
    end
    
    User -->|issues| AAC
    AAC -->|authorizes| Agent
    
    BRA -->|issues| MC
    MC -->|certifies| Merchant
    
    ACA -->|issues| ACC
    ACC -->|certifies| Agent
    
    FR -->|issues| PPC
    PPC -->|certifies| Processor
    
    AAC -.->|used in| Payment[Payment Flow]
    MC -.->|used in| Payment
    ACC -.->|used in| Payment
    PPC -.->|used in| Payment
    
    style TR fill:#e1f5ff
    style VCs fill:#fff4e1
    style Payment fill:#e8f5e9
```

## Diagram 7: Cart Mandate Creation with VC Integration

```mermaid
flowchart TD
    Start([User initiates shopping]) --> VerifyAgent{Verify Agent<br/>Certification}
    VerifyAgent -->|Certified| VerifyMerchant{Verify Merchant<br/>Legitimacy}
    VerifyAgent -->|Not certified| RejectAgent[❌ Reject: Agent not certified]
    VerifyMerchant -->|Legitimate| LoadVC[Load user's VC from database]
    VerifyMerchant -->|Not legitimate| RejectMerchant[❌ Reject: Merchant not legitimate]
    LoadVC --> CheckScope{Verify VC Scope}
    
    CheckScope -->|maxAmount OK| CheckTime{Check validUntil}
    CheckScope -->|Amount exceeds limit| Reject1[❌ Reject: Amount exceeds scope]
    
    CheckTime -->|Not expired| CheckMerchant{Check allowedMerchants}
    CheckTime -->|Expired| Reject2[❌ Reject: VC expired]
    
    CheckMerchant -->|Merchant allowed| BuildCart[Build cart data]
    CheckMerchant -->|Merchant not allowed| Reject3[❌ Reject: Merchant not in scope]
    
    BuildCart --> AgentSign[Agent signs cart]
    AgentSign --> UserSign[User signs cart]
    UserSign --> CreateMandate[Create Cart Mandate]
    CreateMandate --> AttachVC[Attach VC to mandate]
    AttachVC --> StoreDB[(Store in database)]
    StoreDB --> SendA2A[Send to merchant via A2A]
    SendA2A --> End([Cart sent to merchant])
    
    style RejectAgent fill:#ffebee
    style RejectMerchant fill:#ffebee
    style Reject1 fill:#ffebee
    style Reject2 fill:#ffebee
    style Reject3 fill:#ffebee
    style AttachVC fill:#e8f5e9
    style End fill:#e8f5e9
```

## Diagram 8: Payment Flow State Machine

```mermaid
stateDiagram-v2
    [*] --> IntentCreated: User expresses intent
    IntentCreated --> CartCreated: Agent creates cart + VC
    
    state CartCreated {
        [*] --> VCRetrieved: Get user's VC
        VCRetrieved --> ScopeVerified: Verify scope
        ScopeVerified --> AgentSigned: Agent signs
        AgentSigned --> UserSigned: User signs
        UserSigned --> [*]
    }
    
    CartCreated --> CartSentToMerchant: Send via A2A
    
    state CartSentToMerchant {
        [*] --> VCVerified: Merchant verifies VC
        VCVerified --> SignaturesVerified: Verify signatures
        SignaturesVerified --> MerchantSigned: Merchant signs
        MerchantSigned --> [*]
    }
    
    CartSentToMerchant --> PaymentCreated: Create payment mandate
    PaymentCreated --> FraudChecked: Fraud analysis
    FraudChecked --> NetworkRouted: Route to network
    NetworkRouted --> PaymentProcessed: Process payment
    PaymentProcessed --> TransactionStored: Store transaction
    TransactionStored --> [*]: Complete
    
    CartCreated --> [*]: Scope violation
    CartSentToMerchant --> [*]: VC verification failed
    FraudChecked --> [*]: High fraud score
```

## Diagram 9: Database Entity Relationships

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
        string merchant_signature
        string user_signature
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

## Diagram 10: Frontend Authentication Flow

```mermaid
sequenceDiagram
    participant User as 👤 User Browser
    participant Frontend as 🌐 Frontend (app.js)
    participant LocalStorage as 💾 localStorage
    participant Backend as ⚙️ Backend API
    participant DB as 🗄️ Database
    
    Note over User,DB: USER REGISTRATION
    User->>Frontend: Enter user_id
    Frontend->>Backend: POST /api/v1/users/generate-keys?user_id=alice
    Backend->>Backend: Generate ECDSA P-256 key pair
    Backend->>Backend: Create DID from public key<br/>did:key:z6Mk...
    Backend->>DB: Store User (DID, public_key, did_document)
    Backend-->>Frontend: {did, private_key, public_key, did_document}
    Frontend->>LocalStorage: Store private_key keyed by DID
    Frontend->>LocalStorage: Store did, public_key
    Frontend-->>User: ✓ Registration complete
    
    Note over User,DB: AUTHENTICATED REQUEST
    User->>Frontend: Click "Start Shopping"
    Frontend->>LocalStorage: Get private_key by DID
    LocalStorage-->>Frontend: private_key_pem
    
    Note over Frontend: CREATE CANONICAL JSON
    Frontend->>Frontend: Build request_data:<br/>{user_did, intent, max_price}
    Frontend->>Frontend: Sort keys alphabetically
    Frontend->>Frontend: JSON.stringify (no whitespace)
    Frontend->>Frontend: canonical_json = '{"intent":"...","max_price":100,"user_did":"did:key:..."}'
    
    Note over Frontend: SIGN REQUEST
    Frontend->>Frontend: Import private_key (PKCS8 PEM)
    Frontend->>Frontend: Hash canonical_json with SHA-256
    Frontend->>Frontend: Sign hash with ECDSA P-256
    Frontend->>Frontend: Base64 encode signature
    
    Frontend->>Backend: POST /multi-agent/a2a/process<br/>{user_did, intent, max_price, signature}
    
    Note over Backend,DB: VERIFY SIGNATURE
    Backend->>DB: Query User by user_did
    DB-->>Backend: {did, public_key, user_id}
    Backend->>Backend: Extract public key from DID<br/>(multibase decode)
    Backend->>Backend: Recreate canonical JSON:<br/>Sort keys, stringify
    Backend->>Backend: Hash with SHA-256
    Backend->>Backend: Verify ECDSA signature<br/>using public_key
    
    alt Signature Valid
        Backend->>Backend: ✓ User authenticated via DID
        Backend->>Backend: Process request
        Backend-->>Frontend: {status: "success", data: {...}}
        Frontend-->>User: Display results
    else Signature Invalid
        Backend-->>Frontend: {error: "Invalid signature"}
        Frontend-->>User: ❌ Authentication failed
    end
```

## How to Use These Diagrams

1. **Copy the mermaid code blocks** into any Markdown viewer that supports Mermaid
2. **GitHub** - Paste directly into README.md or issues
3. **VS Code** - Install "Markdown Preview Mermaid Support" extension
4. **Online** - Use https://mermaid.live/ to render and export

## Diagram Summary

- **Diagrams 1-3**: Registration flows (User, Merchant, Agent)
- **Diagram 4**: Complete end-to-end transaction flow
- **Diagram 5**: VC verification process on merchant side
- **Diagram 6**: Trust ecosystem showing all entities and VCs
- **Diagram 7**: Cart mandate creation flowchart with scope checks
- **Diagram 8**: Payment flow as state machine
- **Diagram 9**: Database schema and relationships
- **Diagram 10**: Frontend authentication with DID signature verification
