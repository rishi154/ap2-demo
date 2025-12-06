# AP2 Payment Processor - Detailed Execution Flow

## Part 1: Registration Flow

### 1.1 User Registration Flow

```
┌─────────────────────────────────────────────────────────────────────┐
│ POST /api/v1/users/generate-keys                                    │
│ Request: { "user_id": "alice" }                                     │
└─────────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────────┐
│ Step 1: Generate Cryptographic Keys                                 │
│ - Generate P-256 ECDSA key pair                                     │
│ - Serialize to PEM format                                           │
│ File: app/routes/users.py → KeyManager.generate_key_pair()         │
└─────────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────────┐
│ Step 2: Generate DID                                                │
│ - Create did:key from public key                                    │
│ - Format: did:key:z6Mk... (multibase encoded)                      │
│ File: app/did_utils.py → generate_did_from_public_key()            │
└─────────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────────┐
│ Step 3: Create DID Document                                         │
│ - W3C compliant DID document                                        │
│ - Includes verification method with public key                      │
│ File: app/did_utils.py → did_to_did_document()                     │
└─────────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────────┐
│ Step 4: Store User in Database                                      │
│ - Save DID, public key, DID document                                │
│ - Table: users                                                       │
│ File: app/models.py → User                                          │
└─────────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────────┐
│ Step 5: Save Private Keys to File                                   │
│ - Store in test_keys.json keyed by DID                             │
│ - Format: { "did:key:z6Mk...": { "private_key": "...", ... } }    │
│ File: app/routes/users.py                                          │
└─────────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────────┐
│ Step 6: Auto-Create Agent Authorization VC                          │
│ - User issues VC to shopping agent                                  │
│ - Scope: maxAmount=$1000, validUntil=1yr, merchant_demo_001       │
│ - User signs VC with their private key                             │
│ File: app/services/vc_service.py → issue_credential()              │
└─────────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────────┐
│ Step 7: Store VC in Database                                        │
│ - Table: verifiable_credentials                                     │
│ - Links user DID (issuer) to agent DID (subject)                   │
│ File: app/models.py → VerifiableCredential                         │
└─────────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────────┐
│ Response: {                                                          │
│   "did": "did:key:z6Mk...",                                         │
│   "private_key": "-----BEGIN EC PRIVATE KEY-----...",              │
│   "public_key": "-----BEGIN PUBLIC KEY-----...",                   │
│   "vc_info": { "credential_id": "...", "scope": {...} }           │
│ }                                                                    │
└─────────────────────────────────────────────────────────────────────┘
```

### 1.2 Merchant Registration Flow

```
┌─────────────────────────────────────────────────────────────────────┐
│ POST /api/v1/merchants/generate-keys                                │
│ Request: { "merchant_id": "store_001", "business_name": "My Store" }│
└─────────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────────┐
│ Step 1-4: Same as User (Generate keys, DID, DID doc, store)        │
└─────────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────────┐
│ Step 5: Get Mock Business Registry Authority                        │
│ - Authority: "Global Business Registry Authority"                   │
│ - DID: did:key:z6MkBusinessRegistry (mock)                         │
│ File: app/services/trust_registry.py → get_mock_authority_keys()   │
└─────────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────────┐
│ Step 6: Issue MerchantCredential                                    │
│ - Issuer: Business Registry Authority                               │
│ - Subject: Merchant DID                                             │
│ - Claims: businessName, registrationNumber, MCC, jurisdiction       │
│ - Authority signs VC with their private key                         │
│ File: app/services/entity_vc_service.py → issue_merchant_credential│
└─────────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────────┐
│ Step 7: Store MerchantCredential in Database                        │
│ - Proves merchant is legitimate business                            │
│ - Valid for 2 years                                                 │
└─────────────────────────────────────────────────────────────────────┘
```

### 1.3 Agent Registration Flow

```
┌─────────────────────────────────────────────────────────────────────┐
│ POST /api/v1/agents/generate-keys                                   │
│ Request: { "agent_id": "shopping_agent", "agent_type": "shopping" } │
└─────────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────────┐
│ Step 1-4: Same as User (Generate keys, DID, DID doc, store)        │
│ Note: Private key encrypted and stored in database for agent use    │
└─────────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────────┐
│ Step 5: Get Mock Agent Certification Authority                      │
│ - Authority: "AI Agent Certification Authority"                     │
│ - DID: did:key:z6MkAgentCertAuthority (mock)                       │
└─────────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────────┐
│ Step 6: Issue AgentCapabilityCredential                             │
│ - Issuer: Agent Certification Authority                             │
│ - Subject: Agent DID                                                │
│ - Claims: capabilities, softwareVersion, securityAudit             │
│ - Capabilities based on agent_type:                                 │
│   * shopping: [product_search, cart_management, payment_auth]      │
│   * merchant: [order_processing, inventory_management]             │
│   * fraud: [fraud_detection, risk_assessment]                      │
│ File: app/services/entity_vc_service.py → issue_agent_capability   │
└─────────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────────┐
│ Step 7: Store AgentCapabilityCredential in Database                 │
│ - Proves agent is certified and trusted                             │
│ - Valid for 1 year                                                  │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Part 2: Transaction Execution Flow

### 2.1 Shopping Flow (Intent → Cart → Payment)

```
┌─────────────────────────────────────────────────────────────────────┐
│ POST /api/v1/multi-agent/shop                                       │
│ Request: {                                                           │
│   "user_did": "did:key:z6MkUser...",                                │
│   "intent": "Buy laptop under $1000",                               │
│   "merchant_id": "merchant_demo_001"                                │
│ }                                                                    │
└─────────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────────┐
│ PHASE 1: Intent Mandate Creation                                    │
│ File: app/agent/langgraph_agent.py → create_intent_mandate()       │
└─────────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────────┐
│ Step 0.1: Verify Agent Certification                                │
│ - Check agent has valid AgentCapabilityCredential                   │
│ - Verify issuer is Agent Certification Authority                    │
│ - Check agent has "payment_authorization" capability                │
│ File: app/services/agent_verification.py                           │
└─────────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────────┐
│ Step 0.2: Verify Merchant Legitimacy                                │
│ - Check merchant has valid MerchantCredential                       │
│ - Verify issuer is Business Registry Authority                      │
│ - Check merchant verification status is "verified"                  │
│ File: app/services/merchant_verification.py                        │
└─────────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────────┐
│ Step 1.1: Load User Private Key                                     │
│ - Read from test_keys.json using user DID                          │
│ - In production: User would sign in their wallet                    │
└─────────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────────┐
│ Step 1.2: Create Intent Mandate                                     │
│ - intent_id: Generated UUID                                         │
│ - user_did: User's DID                                              │
│ - intent_text: "Buy laptop under $1000"                            │
│ - conditions: { "maxAmount": 1000, "category": "electronics" }     │
│ - User signs mandate with their private key                         │
└─────────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────────┐
│ Step 1.3: Store Intent Mandate in Database                          │
│ - Table: intent_mandates                                            │
│ - Status: is_valid = True                                           │
└─────────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────────┐
│ PHASE 2: Cart Mandate Creation with VC                              │
│ File: app/agent/langgraph_agent.py → create_cart_mandate()        │
└─────────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────────┐
│ Step 2.1: Retrieve Pre-Submitted VC from Database                   │
│ - Query: issuer_did = user_did, subject_did = agent_did            │
│ - VC type: AgentAuthorizationCredential                            │
│ - User must have submitted VC via POST /api/v1/vc/submit-vc        │
│ - Or auto-created during user registration                         │
│ File: app/models.py → VerifiableCredential                        │
└─────────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────────┐
│ Step 2.2: Verify Payment Scope                                      │
│ - Check: product_price <= VC.maxAmount                             │
│ - Check: current_time < VC.validUntil                              │
│ - Check: merchant_id in VC.allowedMerchants                        │
│ - Reject if any check fails                                        │
│ File: app/services/scope_enforcement.py                            │
└─────────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────────┐
│ Step 2.3: Create Cart Mandate with VC                               │
│ - Include agent_credential (VC) in cart_data                       │
│ - Agent signs cart_data with agent's private key                   │
│ - Cart proves: agent has user's authorization                      │
│ File: app/crypto_utils.py → Signer.sign_data()                   │
└─────────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────────┐
│ Step 2.4: Send Cart to Merchant via A2A (DIDComm)                   │
│ - Create DIDComm message with cart_mandate                         │
│ - Sign message locally with agent's private key (ES256)            │
│ - Send pre-signed message to A2A server                            │
│ - A2A server verifies signature before routing                     │
│ File: app/didcomm_messaging.py, app/a2a_client.py                 │
└─────────────────────────────────────────────────────────────────────┘
```

### Key Security Features

1. **Entity Verification**: Agent and merchant credentials verified before cart creation
2. **VC-Based Delegation**: User authorizes agent via pre-signed VC
3. **Scope Enforcement**: Payment amount, merchant, and time limits checked
4. **DIDComm Security**: All A2A messages cryptographically signed
5. **Secure Key Handling**: Private keys never passed as parameters (pre-signing pattern)


