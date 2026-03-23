# AP2 Execution Flow - Mermaid Diagrams

## Diagram 1: User Registration Flow

```mermaid
sequenceDiagram
    participant User
    participant IDS as Identity Service<br/>(Demo: co-located with API)<br/>(Production: User's own wallet)
    participant DB as Database
    participant Keys as test_keys.json
    
    User->>IDS: POST /api/v1/users/generate-keys
    Note over IDS: Generate cryptographic key pair
    Note over IDS: Create digital identity (DID)<br/>from public key
    Note over IDS: Create W3C DID Document
    Note over IDS: ⚠️ Demo only!<br/>Production: User's wallet generates keys & DID
    IDS->>DB: Store User (DID, public_key, did_document)
    IDS->>Keys: Save private key to test_keys.json<br/>⚠️ Demo only! Production: user's wallet
    IDS->>User: Return DID, keys, did_document<br/>❌ NO VC created (changed!)<br/>✅ User must visit Agent Marketplace
    
    Note over User: Next: Visit Agent Marketplace<br/>to authorize agents
```

## Diagram 1.5: Agent Marketplace Authorization Flow (NEW)

```mermaid
sequenceDiagram
    participant User
    participant Frontend as Agent Marketplace UI
    participant CS as Credential Service<br/>(VC Issuance & Management)
    participant DB as Database
    participant Keys as test_keys.json
    
    User->>Frontend: Visit /agent_marketplace.html
    Frontend->>Frontend: Load user from localStorage<br/>(DID + private key)
    Frontend->>CS: GET /api/v1/agents/marketplace
    CS->>DB: Query available agents
    DB->>CS: Return agents list
    CS->>Frontend: Display agents with capabilities
    
    User->>Frontend: Select agent + Set limits<br/>Max: $1500, Valid: 1yr, Merchants: [...]
    Frontend->>Frontend: Sign authorization with user's private key<br/>(ECDSA P-256)
    Frontend->>CS: POST /api/v1/agents/authorize-agent<br/>{user_did, agent_did, max_amount, valid_until, signature}
    
    CS->>DB: Check existing authorization
    alt Existing VC found
        CS->>DB: Revoke old VC (set revoked=true)
        Note over CS: Auto-revoke old authorization
    end
    
    CS->>Keys: Load user's private key<br/>⚠️ Demo only! Production: wallet signs
    Note over CS: Create PaymentAuthorizationCredential<br/>Issuer: User DID<br/>Subject: Agent DID<br/>Scope: User-defined limits<br/>Signature: User's private key
    CS->>DB: Store VC (issuer=user, subject=agent)
    CS->>Frontend: Return authorization success
    Frontend->>User: ✅ Agent authorized!<br/>Ready to shop
    
    Note over User: Now ready for shopping transactions
```

## Diagram 2: Merchant Registration Flow

```mermaid
sequenceDiagram
    participant Merchant
    participant IDS as Identity Service<br/>(Key & DID Generation)
    participant CS as Credential Service<br/>(VC Issuance)
    participant TR as Trust Registry
    participant DB as Database
    
    Merchant->>IDS: POST /api/v1/merchants/generate-keys
    Note over IDS: Generate keys, DID, DID document
    Note over IDS: ⚠️ Demo only!<br/>Production: Merchant generates own keys
    IDS->>DB: Store Merchant (DID, public_key, did_document)
    IDS->>CS: Register merchant DID
    CS->>TR: Get Business Registry Authority keys
    TR->>CS: Return mock authority (did:key:z6MkBusinessRegistry)
    Note over CS: Issue MerchantCredential<br/>Authority signs with their key<br/>Claims: businessName, registrationNumber, MCC
    CS->>DB: Store MerchantCredential (valid 2 years)
    CS->>Merchant: Return DID, keys, MerchantCredential
```

## Diagram 3: Agent Registration Flow

```mermaid
sequenceDiagram
    participant Admin
    participant IDS as Identity Service<br/>(Key & DID Generation)
    participant CS as Credential Service<br/>(VC Issuance)
    participant TR as Trust Registry
    participant DB as Database
    
    Admin->>IDS: POST /api/v1/agents/generate-keys<br/>(agent_type: shopping)
    Note over IDS: Generate keys and digital identity<br/>Encrypt private key for secure storage
    IDS->>DB: Store Agent with encrypted key<br/>✓ Allows agent to operate autonomously
    IDS->>CS: Register agent DID
    CS->>TR: Get Agent Certification Authority keys
    TR->>CS: Return mock authority (did:key:z6MkAgentCertAuthority)
    Note over CS: Issue AgentCapabilityCredential<br/>Capabilities: [product_search, cart_management]<br/>Authority signs with their key
    CS->>DB: Store AgentCapabilityCredential (valid 1 year)
    CS->>Admin: Return DID, keys, AgentCapabilityCredential
```

## Diagram 4: Complete Multi-Agent A2A Flow

Note: A simplified endpoint `/api/v1/multi-agent/shop` exists but only runs the shopping agent without the full multi-agent chain. Use `/api/v1/multi-agent/a2a/process` for the complete AP2 flow shown below.

```mermaid
sequenceDiagram
    participant User
    participant Orch as Orchestrator<br/>/api/v1/multi-agent/a2a/process
    participant SA as Shopping Agent<br/>(Direct Python call)
    participant MA as Merchant Agent<br/>POST /api/v1/agents/merchant/receive
    participant FA as Fraud Agent<br/>POST /api/v1/agents/fraud/receive
    participant PA as Payment Agent<br/>POST /api/v1/agents/payment/receive
    participant GP as Global Payments API
    participant DB as Database
    
    rect rgb(255, 250, 240)
        Note over User: USER CREATES INTENT MANDATE FIRST
        Note over User: Load private key from wallet/browser
        User->>User: Sign intent data with private key
        User->>Orch: POST /api/v1/mandates/intent<br/>{intent, max_price, signature}
        Orch->>DB: Store IntentMandate<br/>(user_signature, expires 24h)
        DB->>Orch: Intent mandate stored ✓
        Orch->>User: {intent_mandate_id}
    end
    
    User->>Orch: POST /api/v1/multi-agent/a2a/process<br/>{user_did, intent, max_price}<br/>⚠️ signature: optional
    
    rect rgb(255, 240, 240)
        Note over Orch,DB: PHASE 0: API AUTHENTICATION
        Orch->>DB: Query User by DID
        DB->>Orch: Return User record
        alt User not found
            Orch->>User: 401 Error: User not found
        end
        
        alt Signature provided in request
            Orch->>DB: Get user's public_key_pem
            DB->>Orch: Return public key
            Note over Orch: Verify signature matches<br/>user's public key
            alt Signature invalid
                Orch->>User: 401 Error: Invalid signature
            end
        else No signature
            Note over Orch: ⚠️ Skip signature verification<br/>Proceed with DID only!
        end
    end
    
    Note over Orch,SA: ⚠️ Shopping Agent called DIRECTLY<br/>(NOT via A2A endpoint)
    Orch->>SA: await run_shopping_agent(user_did, intent, max_price)
    
    rect rgb(255, 255, 240)
        Note over SA,DB: SHOPPING AGENT: STEP 0 (VERIFY INTENT MANDATE)
        SA->>DB: Query IntentMandate<br/>(user_id, is_valid=True)
        alt Intent mandate found
            DB->>SA: Return IntentMandate ✓
            Note over SA: Verify not expired
            Note over SA: ✓ Intent mandate verified<br/>Signed by USER (not agent)
        else No intent mandate
            DB->>SA: Not found
            SA->>Orch: Error: No intent mandate<br/>User must create via POST /api/v1/mandates/intent
            Orch->>User: 403 Error
        end
    end
    
    rect rgb(240, 248, 255)
        Note over SA,DB: SHOPPING AGENT: STEP 1-3 (AI CALLS)
        Note over SA: ⚠️ NO USER VALIDATION YET!<br/>Intent mandate exists but not validated
        SA->>SA: STEP 1: Interpret intent (Vertex AI)<br/>Parse intent from intent mandate
        SA->>SA: STEP 2: Search products (Vertex AI)
        SA->>SA: STEP 3: Select product (Vertex AI)
    end
    
    rect rgb(240, 255, 240)
        Note over SA,DB: SHOPPING AGENT: STEP 4 (CART MANDATE)
        
        Note over SA: Load agent's private key
        SA->>DB: Get shopping agent's encrypted key
        DB->>SA: Return encrypted private key
        Note over SA: Unlock key using encryption password<br/>Agent can now sign documents
        
        Note over SA: Verify agent certification
        SA->>DB: Query AgentCapabilityCredential<br/>(subject=agent_did)
        DB->>SA: Return AgentCapabilityCredential
        Note over SA: ✓ Agent certified by authority
        
        Note over SA: ⚠️ USER VALIDATION (FINALLY!)
        SA->>DB: Query AgentAuthorizationCredential<br/>(issuer=user_did, subject=agent_did)
        alt VC not found
            DB->>SA: No VC found
            SA->>Orch: Error: User not authorized
            Orch->>User: 403 Error (after 3 AI calls wasted!)
        end
        DB->>SA: Return user's VC
        
        Note over SA: Verify VC scope
        SA->>SA: Check maxAmount >= cart_total
        SA->>SA: Check validUntil > current_time
        SA->>SA: Check merchant_did in allowedMerchants
        alt Scope validation fails
            SA->>Orch: Error: VC scope violation
            Orch->>User: 403 Error
        end
        
        Note over SA: Verify merchant legitimacy
        SA->>DB: Query MerchantCredential<br/>(subject=merchant_did)
        DB->>SA: Return MerchantCredential
        Note over SA: ✓ Merchant certified by authority
        
        Note over SA: Build cart mandate data<br/>{items, total, merchant_did, user_did}<br/>Link to intent_mandate_id
        Note over SA: Agent signs with agent's private key<br/>(NOT user's key!)
        SA->>DB: Store CartMandate<br/>(merchant_signature=agent_sig)<br/>(user_signature=agent_sig)<br/>(intent_mandate_id=link)
        DB->>SA: Cart mandate stored ✓
    end
    
    rect rgb(255, 250, 240)
        Note over SA,DB: SHOPPING AGENT: STEP 5 (PAYMENT MANDATE)
        SA->>DB: Verify cart exists
        DB->>SA: Cart found ✓
        Note over SA: Build payment mandate<br/>{cart_id, amount, payment_method}
        Note over SA: Agent signs payment mandate
        SA->>DB: Store PaymentMandate
        DB->>SA: Payment mandate stored
    end
    
    Note over SA: STEP 6: Complete (generate tx_id)
    SA->>Orch: Return {cart_mandate, payment_mandate, state}
    
    rect rgb(255, 245, 255)
        Note over Orch,MA: ORCHESTRATOR → MERCHANT AGENT (A2A)
        Note over Orch: Build A2A message<br/>{type: create_cart,<br/>sender: shopping_agent_did,<br/>recipient: merchant_agent_did,<br/>cart_mandate, payment_mandate}
        
        Orch->>MA: HTTP POST /api/v1/agents/merchant/receive<br/>{message: {from, to, type, body, signature}}
    end
    
    rect rgb(240, 255, 255)
        Note over MA,DB: MERCHANT AGENT PROCESSING
        
        Note over MA: Extract cart_mandate from A2A message
        
        Note over MA: Verify shopping agent's VC
        MA->>DB: Query AgentCapabilityCredential<br/>(subject=shopping_agent_did)
        DB->>MA: Return shopping agent's credential
        Note over MA: ✓ Shopping agent certified
        
        Note over MA: Verify user's VC from cart_mandate
        MA->>DB: Get user's public key
        DB->>MA: Return public_key_pem
        Note over MA: Verify VC signature with user's key
        Note over MA: ✓ VC signature valid
        MA->>MA: Check VC expiration
        MA->>MA: Check VC scope (amount, merchant)
        Note over MA: ✓ User authorized
        
        Note over MA: Verify merchant credentials
        MA->>DB: Query MerchantCredential<br/>(subject=merchant_did)
        DB->>MA: Return MerchantCredential
        Note over MA: ✓ Merchant legitimate
        
        Note over MA: Business logic
        MA->>MA: Check pricing accuracy
        MA->>MA: Verify inventory availability
        MA->>DB: Create cart in database
        DB->>MA: Cart created ✓
    end
    
    rect rgb(255, 245, 245)
        Note over MA,FA: MERCHANT → FRAUD AGENT (A2A)
        Note over MA: Build A2A message for fraud check<br/>{type: fraud_check,<br/>sender: merchant_agent_did,<br/>recipient: fraud_agent_did,<br/>cart_mandate, user_did, amount}
        
        Note over MA: Verify sender's DID & signature
        MA->>FA: HTTP POST /api/v1/agents/fraud/receive<br/>{message: {from, to, type, body, signature}}<br/>(autonomous, fire-and-forget)
        MA->>Orch: 200 OK (fire-and-forget)
    end
    
    Note over Orch: Wait 5 seconds for chain
    Orch->>User: Return shopping result
    
    rect rgb(255, 255, 240)
        Note over FA,DB: FRAUD AGENT PROCESSING
        
        Note over FA: Extract data from A2A message
        
        Note over FA: Verify merchant agent's VC
        FA->>DB: Query AgentCapabilityCredential<br/>(subject=merchant_agent_did)
        DB->>FA: Return merchant agent's credential
        Note over FA: ✓ Merchant agent certified
        
        Note over FA: Analyze user behavior
        FA->>DB: Get user transaction history
        DB->>FA: Return history
        FA->>FA: Check transaction patterns
        FA->>FA: Analyze velocity (frequency)
        FA->>FA: Check amount anomalies
        
        Note over FA: Calculate risk score
        FA->>FA: Risk score = 0.15 (low)
        
        alt Risk score > 0.7 (high risk)
            Note over FA: ❌ Fraud detected
            FA->>MA: 400 Error: Transaction blocked
        else Risk acceptable
            Note over FA: ✓ Fraud check passed
        end
    end
    
    rect rgb(245, 255, 245)
        Note over FA,PA: FRAUD → PAYMENT AGENT (A2A)
        Note over FA: Build A2A message for payment<br/>{type: payment_request,<br/>sender: fraud_agent_did,<br/>recipient: payment_agent_did,<br/>payment_mandate, risk_score}
        
        Note over FA: Verify sender's DID & signature
        FA->>PA: HTTP POST /api/v1/agents/payment/receive<br/>{message: {from, to, type, body, signature}}<br/>(autonomous, fire-and-forget)
        FA->>MA: 200 OK
    end
    
    rect rgb(250, 250, 255)
        Note over PA,DB: PAYMENT AGENT PROCESSING
        
        Note over PA: Extract payment_mandate from A2A
        
        Note over PA: Verify fraud agent's VC
        PA->>DB: Query AgentCapabilityCredential<br/>(subject=fraud_agent_did)
        DB->>PA: Return fraud agent's credential
        Note over PA: ✓ Fraud agent certified
        
        Note over PA: Verify payment mandate
        PA->>DB: Query PaymentMandate by ID
        DB->>PA: Return payment mandate
        Note over PA: ✓ Payment mandate exists
        
        Note over PA: Route to payment network
        PA->>PA: Determine network (Visa/Mastercard)
        PA->>PA: Select Global Payments API
    end
    
    rect rgb(255, 250, 250)
        Note over PA,GP: PAYMENT AGENT → GLOBAL PAYMENTS
        Note over PA: Build payment request<br/>{card: 4111111111111111,<br/>amount: cart_total,<br/>currency: USD}
        
        PA->>GP: POST authorize_sale()<br/>Global Payments API
        
        alt Payment authorized
            GP->>PA: 200 OK<br/>{transaction_id: GP_12345,<br/>auth_code: 123456,<br/>status: approved}
            Note over PA: ✓ Payment successful
            PA->>DB: Store transaction result<br/>{tx_id, auth_code, status}
            DB->>PA: Transaction stored
            PA->>FA: 200 OK {transaction_id}
        else Payment declined
            GP->>PA: 400 Error<br/>{status: declined,<br/>reason: insufficient_funds}
            Note over PA: ❌ Payment failed
            PA->>FA: 400 Error: Payment declined
        end
    end
    
    Note over User,GP: ✅ COMPLETE CHAIN:<br/>User → Orchestrator → Shopping Agent<br/>→ Merchant Agent → Fraud Agent<br/>→ Payment Agent → Global Payments<br/><br/>📬 A2A ENDPOINTS (Agent Mailboxes):<br/>• Shopping Agent: Direct Python call (NO A2A endpoint)<br/>• Merchant Agent: POST /api/v1/agents/merchant/receive<br/>• Fraud Agent: POST /api/v1/agents/fraud/receive<br/>• Payment Agent: POST /api/v1/agents/payment/receive<br/>• Each A2A endpoint verifies sender's DID & signature<br/>• Agents autonomously forward to next agent via HTTP<br/><br/>🔐 DID/VC VALIDATIONS:<br/>• User DID verified at entry<br/>• User's AgentAuthorizationCredential verified in shopping agent<br/>• Shopping agent's AgentCapabilityCredential verified in merchant agent<br/>• Merchant agent's AgentCapabilityCredential verified in fraud agent<br/>• Fraud agent's AgentCapabilityCredential verified in payment agent<br/>• MerchantCredential verified in shopping & merchant agents<br/><br/>⚠️ SECURITY ISSUES:<br/>• User validation after 3 AI calls (resource waste)<br/>• Signature verification optional at entry<br/>• Agent signs cart (not user) - relies on pre-issued VC<br/>• Fire-and-forget A2A (no error propagation)<br/>• 5-second arbitrary wait (no callback mechanism)
```

## Diagram 6: VC Verification Flow (Merchant Side)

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

## Diagram 7: Multi-Entity VC Ecosystem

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

## Diagram 8: Cart Mandate Creation with VC Integration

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
    
    BuildCart --> AgentSign[Agent signs cart<br/>with agent's private key]
    AgentSign --> CreateMandate[Create Cart Mandate]
    CreateMandate --> AttachVC[Attach VC to mandate<br/>VC proves user authorization]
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
    [*] --> UserVerified: Verify user DID
    UserVerified --> IntentReceived: User expresses intent (plain text)
    IntentReceived --> CartCreated: Agent creates cart + VC
    
    state CartCreated {
        [*] --> AgentCertified: Verify agent certification
        AgentCertified --> MerchantVerified: Verify merchant legitimacy
        MerchantVerified --> VCRetrieved: Get user's VC
        VCRetrieved --> ScopeVerified: Verify scope
        ScopeVerified --> AgentSigned: Agent signs cart
        AgentSigned --> [*]
    }
    
    CartCreated --> CartSentToMerchant: Send via A2A
    
    state CartSentToMerchant {
        [*] --> VCVerified: Merchant verifies VC
        VCVerified --> SignaturesVerified: Verify signatures
        SignaturesVerified --> MerchantSigned: Merchant signs
        MerchantSigned --> [*]
    }
    
    CartSentToMerchant --> PaymentCreated: Create payment mandate
    PaymentCreated --> FraudChecked: Analyze fraud risk
    
    state FraudChecked {
        [*] --> RiskScored: Calculate fraud score
        RiskScored --> LowRisk: Score < 0.85
        RiskScored --> HighRisk: Score >= 0.85
        LowRisk --> [*]
        HighRisk --> Rejected
    }
    
    FraudChecked --> PaymentRouted: Route to network
    PaymentRouted --> PaymentProcessed: Process via gateway
    PaymentProcessed --> TransactionCompleted: Success
    TransactionCompleted --> [*]
    
    Rejected --> [*]d: Fraud analysis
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
    Note over Backend: Identity Service (co-located in demo)
    Backend->>Backend: Generate ECDSA P-256 key pair
    Backend->>Backend: Create DID from public key<br/>did:key:z6Mk...
    Note over Backend: ⚠️ Demo only!<br/>Production: User's wallet generates keys & DID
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

- **Diagram 1**: User Registration (NO VC auto-creation)
- **Diagram 1.5**: Agent Marketplace Authorization (NEW - User-initiated VC creation)
- **Diagrams 2-3**: Merchant and Agent Registration flows
- **Diagram 4**: Complete end-to-end transaction flow with A2A chain
- **Diagram 5**: VC verification process on merchant side
- **Diagram 6**: Trust ecosystem showing all entities and VCs
- **Diagram 7**: Cart mandate creation flowchart with scope checks
- **Diagram 8**: Payment flow as state machine
- **Diagram 9**: Database schema and relationships
- **Diagram 10**: Frontend authentication with DID signature verification

## Key Changes
- ❌ User registration NO LONGER auto-creates VC
- ✅ New Agent Marketplace flow for user-initiated authorization
- ✅ Users set custom spending limits
- ✅ Old authorizations auto-revoked when re-authorizing
