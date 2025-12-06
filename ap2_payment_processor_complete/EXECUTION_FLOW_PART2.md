# AP2 Execution Flow - Part 2: Transaction Processing

## PHASE 2: Cart Mandate Creation (Critical - VC Integration)

```
┌─────────────────────────────────────────────────────────────────────┐
│ File: app/agent/langgraph_agent.py → create_cart_mandate()         │
└─────────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────────┐
│ Step 2.1: Retrieve Pre-Submitted VC from Database                   │
│ - Query: VerifiableCredential where                                 │
│   * issuer_did = user_did (user issued it)                         │
│   * subject_did = agent_did (agent is subject)                     │
│   * credential_type = "AgentAuthorizationCredential"               │
│   * revoked = False                                                 │
│ - This VC was created during user registration                      │
└─────────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────────┐
│ Step 2.2: Verify VC Scope Before Creating Mandate                   │
│ File: app/services/scope_enforcement.py → validate_payment_scope() │
│                                                                      │
│ Checks:                                                              │
│ ✓ maxAmount: cart_total <= VC.maxAmount ($1000)                    │
│ ✓ validUntil: current_time < VC.validUntil                         │
│ ✓ allowedMerchants: merchant_did in VC.allowedMerchants           │
│                                                                      │
│ If ANY check fails → ABORT with error                               │
└─────────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────────┐
│ Step 2.3: Load Agent Keys                                           │
│ - Load shopping agent's private key from database                   │
│ File: app/agent/agent_key_loader.py → load_agent_keys()            │
└─────────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────────┐
│ Step 2.4: Build Cart Data                                           │
│ cart_data = {                                                        │
│   "cart_id": "cart_uuid_123",                                       │
│   "user_did": "did:key:z6MkUser...",                                │
│   "merchant_did": "did:key:z6MkMerchant...",                        │
│   "items": [{"name": "Laptop", "price": 899, "qty": 1}],          │
│   "total_price": 899.00,                                            │
│   "intent_mandate_id": "intent_uuid_456"                            │
│ }                                                                    │
└─────────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────────┐
│ Step 2.5: Agent Signs Cart Data                                     │
│ - Agent signs with its private key                                  │
│ - Signature proves agent created this cart                          │
│ File: app/crypto_utils.py → Signer.sign_data()                     │
└─────────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────────┐
│ Step 2.6: User Signs Cart Data                                      │
│ - Load user's private key from test_keys.json                      │
│ - User signature proves user approves this cart                     │
│ - In production: User would sign in their wallet app                │
└─────────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────────┐
│ Step 2.7: Create Cart Mandate with VC                               │
│ cart_mandate = {                                                     │
│   "id": "cart_uuid_123",                                            │
│   "intent_mandate_id": "intent_uuid_456",                           │
│   "user_did": "did:key:z6MkUser...",                                │
│   "merchant_did": "did:key:z6MkMerchant...",                        │
│   "items": [...],                                                    │
│   "total_price": 899.00,                                            │
│   "signatures": {                                                    │
│     "agent": "agent_signature_hex",                                 │
│     "user": "user_signature_hex"                                    │
│   },                                                                 │
│   "agent_credential": {  ← VC INCLUDED HERE                         │
│     "@context": ["https://www.w3.org/2018/credentials/v1"],        │
│     "type": ["VerifiableCredential", "AgentAuthorizationCredential"]│
│     "issuer": "did:key:z6MkUser...",  ← User issued it             │
│     "credentialSubject": {                                          │
│       "id": "did:key:z6MkAgent...",  ← Agent is subject            │
│       "paymentScope": {                                             │
│         "maxAmount": 1000,                                          │
│         "validUntil": "2025-12-31T23:59:59Z",                      │
│         "allowedMerchants": ["did:key:z6MkMerchant..."]           │
│       }                                                              │
│     },                                                               │
│     "proof": { "jws": "user_signature_on_vc" }                     │
│   }                                                                  │
│ }                                                                    │
└─────────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────────┐
│ Step 2.8: Store Cart Mandate in Database                            │
│ - Table: cart_mandates                                              │
│ - Includes agent_credential field with full VC                      │
└─────────────────────────────────────────────────────────────────────┘

```

## PHASE 3: A2A Communication (Agent-to-Agent)

```
┌─────────────────────────────────────────────────────────────────────┐
│ Step 3.1: Shopping Agent → Merchant Agent (via A2A Server)         │
│ File: app/a2a_client.py → send_a2a_message()                       │
└─────────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────────┐
│ Step 3.2: Build A2A Message                                         │
│ message = {                                                          │
│   "from": "did:key:z6MkShoppingAgent...",                          │
│   "to": "did:key:z6MkMerchantAgent...",                            │
│   "message_type": "cart_proposal",                                  │
│   "payload": {                                                       │
│     "cart_mandate": { ... },  ← Full cart mandate                  │
│     "agent_credential": { ... }  ← VC proving delegation           │
│   }                                                                  │
│ }                                                                    │
└─────────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────────┐
│ Step 3.3: Send to A2A Server                                        │
│ POST http://localhost:9000/messages                                 │
│ - A2A server routes message to merchant agent                       │
│ - A2A server logs message for audit                                 │
│ File: ap2_a2a_server/main.py                                        │
└─────────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────────┐
│ Step 3.4: Merchant Agent Receives Message                           │
│ - Merchant agent polls A2A server for messages                      │
│ - Retrieves cart_proposal message                                   │
│ File: app/agent/merchant_agent.py → process_cart_proposal()        │
└─────────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────────┐
│ Step 3.5: Merchant Agent Validates Cart Mandate                     │
│                                                                      │
│ Validation Steps:                                                    │
│ 1. Verify agent_credential (VC) signature                          │
│    - Check VC issuer is user_did                                    │
│    - Verify cryptographic signature                                 │
│    - Check not expired                                              │
│    - Check not revoked                                              │
│                                                                      │
│ 2. Verify VC scope                                                  │
│    - cart_total <= VC.maxAmount                                     │
│    - merchant_did in VC.allowedMerchants                           │
│    - current_time < VC.validUntil                                   │
│                                                                      │
│ 3. Verify signatures on cart mandate                                │
│    - Verify agent signature                                         │
│    - Verify user signature                                          │
│                                                                      │
│ If ANY validation fails → REJECT cart                               │
└─────────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────────┐
│ Step 3.6: Merchant Agent Signs Cart Mandate                         │
│ - Merchant adds their signature to cart_mandate                     │
│ - Proves merchant accepts the cart                                  │
└─────────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────────┐
│ Step 3.7: Update Cart Mandate in Database                           │
│ - Add merchant_signature to cart_mandates table                     │
│ - Status: ready for payment                                         │
└─────────────────────────────────────────────────────────────────────┘
```

## PHASE 4: Payment Mandate Creation

```
┌─────────────────────────────────────────────────────────────────────┐
│ File: app/agent/langgraph_agent.py → create_payment_mandate()      │
└─────────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────────┐
│ Step 4.1: Create Payment Mandate                                    │
│ payment_mandate = {                                                  │
│   "id": "payment_uuid_789",                                         │
│   "cart_mandate_id": "cart_uuid_123",                               │
│   "modality": "credit_card",                                        │
│   "amount": 899.00,                                                 │
│   "credential_ref": "user_payment_credential_id"                    │
│ }                                                                    │
└─────────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────────┐
│ Step 4.2: Store Payment Mandate                                     │
│ - Table: payment_mandates                                           │
│ - Links to cart_mandate_id                                          │
└─────────────────────────────────────────────────────────────────────┘
```

## PHASE 5: Transaction Processing

```
┌─────────────────────────────────────────────────────────────────────┐
│ File: app/agent/langgraph_agent.py → process_payment()             │
└─────────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────────┐
│ Step 5.1: Fraud Detection                                           │
│ - Fraud agent analyzes transaction                                  │
│ - Checks: amount patterns, merchant reputation, user history        │
│ - Returns: fraud_score (0.0 - 1.0)                                 │
│ File: app/agent/fraud_agent.py → analyze_transaction()             │
└─────────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────────┐
│ Step 5.2: Route to Payment Network                                  │
│ - Payment network agent selects network (Visa/Mastercard)          │
│ - Routes based on: amount, merchant, user preference               │
│ File: app/agent/payment_network_agent.py → route_payment()         │
└─────────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────────┐
│ Step 5.3: Process Payment via Global Payments API                   │
│ - Call external payment processor                                   │
│ - Returns: transaction_id, status                                   │
│ File: app/services/global_payments.py → process_payment()          │
└─────────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────────┐
│ Step 5.4: Create Transaction Record                                 │
│ transaction = {                                                      │
│   "id": "txn_uuid_999",                                             │
│   "payment_mandate_id": "payment_uuid_789",                         │
│   "merchant_id": "merchant_demo_001",                               │
│   "user_id": "alice",                                               │
│   "amount": 899.00,                                                 │
│   "status": "completed",                                            │
│   "network": "visa",                                                │
│   "fraud_score": 0.15                                               │
│ }                                                                    │
│ - Table: transactions                                               │
└─────────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────────┐
│ Step 5.5: Audit Logging                                             │
│ - Log all actions to audit_logs table                               │
│ - Includes: entity_type, entity_id, action, details                │
│ File: app/audit_logger.py → log_action()                           │
└─────────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────────┐
│ Final Response to User:                                             │
│ {                                                                    │
│   "status": "success",                                              │
│   "transaction_id": "txn_uuid_999",                                 │
│   "amount": 899.00,                                                 │
│   "merchant": "merchant_demo_001",                                  │
│   "mandates": {                                                      │
│     "intent_mandate_id": "intent_uuid_456",                         │
│     "cart_mandate_id": "cart_uuid_123",                             │
│     "payment_mandate_id": "payment_uuid_789"                        │
│   },                                                                 │
│   "fraud_score": 0.15,                                              │
│   "network": "visa"                                                 │
│ }                                                                    │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Key Security Features in Flow

### 1. VC-Based Authorization
- User never gives agent their private key
- Agent presents VC to prove delegation
- Merchant verifies VC issuer is user
- Scope limits enforced at multiple points

### 2. Multi-Signature Mandates
- Intent: User signature
- Cart: Agent + User signatures
- Cart (merchant side): + Merchant signature
- Each party signs what they approve

### 3. Trust Registry Validation
- MerchantCredential verified against Business Registry
- AgentCapabilityCredential verified against Certification Authority
- Only trusted issuers accepted

### 4. Cryptographic Chaining
- Intent → Cart (via intent_mandate_id)
- Cart → Payment (via cart_mandate_id)
- Payment → Transaction (via payment_mandate_id)

### 5. Fraud Detection
- Every transaction analyzed
- Score-based risk assessment
- Blocks high-risk transactions

---

## Database State After Complete Flow

```
users:
  - did: did:key:z6MkUser...
  - public_key: ...

merchants:
  - did: did:key:z6MkMerchant...
  - business_name: "My Store"

agents:
  - did: did:key:z6MkShoppingAgent...
  - agent_type: "shopping"

verifiable_credentials:
  - credential_id: urn:uuid:...
  - issuer_did: did:key:z6MkUser... (user)
  - subject_did: did:key:z6MkShoppingAgent... (agent)
  - credential_type: "AgentAuthorizationCredential"
  - credential_data: { paymentScope: {...} }

intent_mandates:
  - id: intent_uuid_456
  - user_id: alice
  - intent_text: "Buy laptop under $1000"
  - signature: user_signature

cart_mandates:
  - id: cart_uuid_123
  - intent_mandate_id: intent_uuid_456
  - merchant_id: merchant_demo_001
  - user_id: alice
  - total_price: 899.00
  - merchant_signature: merchant_sig
  - user_signature: user_sig
  - agent_credential: { full VC }

payment_mandates:
  - id: payment_uuid_789
  - cart_mandate_id: cart_uuid_123
  - amount: 899.00
  - modality: credit_card

transactions:
  - id: txn_uuid_999
  - payment_mandate_id: payment_uuid_789
  - amount: 899.00
  - status: completed
  - fraud_score: 0.15
```
