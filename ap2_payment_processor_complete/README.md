# AP2 Payment Processor - Multi-Agent System with Global Payments

Complete implementation of Agent Payments Protocol (AP2) with 4 AI agents, DID-based identity, Verifiable Credentials, ECDSA signatures, and real Global Payments integration.

## Core Concepts

### Decentralized Identifiers (DIDs)
DIDs are globally unique identifiers that enable verifiable, decentralized digital identity.

**Format**: `did:key:z6Mk...` (did:method:identifier)

**Example**:
```json
{
  "did": "did:key:z6MkhaXgBZDvotDkL5257faiztiGiC2QtKLGpbnnEGta2doK",
  "did_document": {
    "@context": "https://www.w3.org/ns/did/v1",
    "id": "did:key:z6Mk...",
    "verificationMethod": [{
      "id": "did:key:z6Mk...#key-1",
      "type": "JsonWebKey2020",
      "controller": "did:key:z6Mk...",
      "publicKeyJwk": {...}
    }]
  }
}
```

**Usage in AP2**:
- Every user, merchant, and agent has a unique DID
- DIDs are used to identify parties in mandates and transactions
- Public keys are embedded in DID documents for signature verification

### Verifiable Credentials (VCs)
Digitally signed credentials that prove claims about an entity.

**Types in AP2**:

1. **Agent Credentials** - Prove agent capabilities
```json
{
  "@context": ["https://www.w3.org/2018/credentials/v1"],
  "type": ["VerifiableCredential", "AgentCredential"],
  "issuer": "did:key:z6MkAgentCertificationAuthority...",
  "issuanceDate": "2024-01-15T10:00:00Z",
  "credentialSubject": {
    "id": "did:key:z6MkShoppingAgent...",
    "agentType": "shopping",
    "capabilities": ["product_search", "price_comparison"],
    "certificationLevel": "verified"
  },
  "proof": {
    "type": "EcdsaSecp256k1Signature2019",
    "created": "2024-01-15T10:00:00Z",
    "proofPurpose": "assertionMethod",
    "verificationMethod": "did:key:z6MkAgentCertificationAuthority...#key-1",
    "jws": "eyJhbGc..."
  }
}
```

2. **Merchant Credentials** - Prove business legitimacy
```json
{
  "type": ["VerifiableCredential", "MerchantCredential"],
  "issuer": "did:key:z6MkBusinessRegistryAuthority...",
  "credentialSubject": {
    "id": "did:key:z6MkMerchant...",
    "businessName": "Demo Store",
    "merchantId": "merchant_demo_001",
    "verificationStatus": "verified",
    "registrationDate": "2024-01-01"
  }
}
```

**Trust Registry**:
- Fixed authority DIDs issue credentials
- `did:key:z6MkBusinessRegistryAuthority123456789` - Issues merchant credentials
- `did:key:z6MkAgentCertificationAuthority123456789` - Issues agent credentials
- `did:key:z6MkFinancialRegulatoryAuthority123456789` - Issues financial credentials

### DIDComm Messaging
Secure, authenticated communication protocol between DIDs.

**Message Structure**:
```json
{
  "id": "msg_abc123",
  "type": "https://didcomm.org/ap2/1.0/create_cart",
  "from": "did:key:z6MkShoppingAgent...",
  "to": "did:key:z6MkMerchantAgent...",
  "created_time": "2024-01-15T10:30:00Z",
  "body": {
    "user_id": "did:key:z6MkUser...",
    "product_ids": ["prod_001"],
    "product_price": 79.99
  },
  "jws": "eyJhbGc..." // ECDSA signature
}
```

**Authentication**:
- Every message is cryptographically signed by sender
- Recipient verifies signature using sender's public key from DID document
- Prevents impersonation and tampering

### Agent-to-Agent (A2A) Communication
Agents communicate autonomously using DIDComm messages.

**Flow**:
```
Shopping Agent (did:key:z6MkShopping...)
  ↓ DIDComm signed message
Merchant Agent (did:key:z6MkMerchant...)
  ↓ DIDComm signed message
Fraud Agent (did:key:z6MkFraud...)
  ↓ DIDComm signed message
Payment Agent (did:key:z6MkPayment...)
```

**Message Types**:
- `create_cart` - Shopping → Merchant
- `check_fraud` - Merchant → Fraud
- `authorize_payment` - Fraud → Payment

### Mandates
User-signed authorizations for specific actions.

#### 1. Intent Mandate
Authorizes agent to search and select products.

```json
{
  "mandate_id": "intent_1705315200",
  "user_did": "did:key:z6MkUser...",
  "data": {
    "intent": "Find running shoes under $100",
    "max_amount": 100.0
  },
  "nonce": "nonce_1705315200",
  "created_at": "2024-01-15T10:00:00Z",
  "expires_at": "2024-01-15T11:00:00Z",
  "signature": "3045022100a1b2c3d4..." // User's ECDSA signature
}
```

**Purpose**: Proves user authorized the shopping intent

#### 2. Cart Mandate
Authorizes merchant to create cart with specific items.

```json
{
  "mandate_id": "cart_1705315300",
  "user_did": "did:key:z6MkUser...",
  "merchant_did": "did:key:z6MkMerchant...",
  "data": {
    "items": [{
      "product_id": "prod_001",
      "name": "Running Shoes",
      "price": 79.99,
      "quantity": 1
    }],
    "total_price": 79.99
  },
  "nonce": "nonce_1705315300",
  "created_at": "2024-01-15T10:05:00Z",
  "expires_at": "2024-01-15T11:05:00Z",
  "signature": "304502210098..." // User's ECDSA signature
}
```

**Purpose**: Proves user approved the specific cart contents

#### 3. Payment Mandate
Authorizes payment for the cart.

```json
{
  "mandate_id": "payment_1705315400",
  "user_did": "did:key:z6MkUser...",
  "cart_mandate_id": "cart_1705315300",
  "data": {
    "amount": 79.99,
    "currency": "USD",
    "credential_ref": "visa_4111"
  },
  "nonce": "nonce_1705315400",
  "created_at": "2024-01-15T10:10:00Z",
  "expires_at": "2024-01-15T11:10:00Z",
  "signature": "3046022100f5e6..." // User's ECDSA signature
}
```

**Purpose**: Proves user authorized the payment

**Mandate Chain**:
```
Intent Mandate → Cart Mandate → Payment Mandate
     ↓                ↓               ↓
  Search          Select          Pay
```

### Scope Enforcement
Limits what agents can do based on mandates.

**Example**:
```python
# Agent can only search within user's budget
if product.price > intent_mandate.max_amount:
    raise ScopeViolation("Product exceeds authorized budget")

# Agent can only create cart for authorized products
if product_id not in cart_mandate.authorized_products:
    raise ScopeViolation("Product not in authorized cart")
```

**Enforcement Points**:
- Shopping agent: Max price from intent mandate
- Merchant agent: Items from cart mandate
- Payment agent: Amount from payment mandate

## Features

✅ **4 AI Agents**: Shopping, Merchant, Fraud Detection, Payment Network
✅ **DID-based Identity**: Every entity has a decentralized identifier
✅ **Verifiable Credentials**: Agents and merchants have cryptographically signed credentials
✅ **DIDComm Messaging**: Secure agent-to-agent communication with ECDSA signatures
✅ **Trust Registry**: Fixed authority DIDs issue and verify credentials
✅ **Real ECDSA Cryptography**: P-256 curve with SHA-256 signatures
✅ **Global Payments Integration**: Real Transnox gateway authorization
✅ **Vertex AI Gemini**: Product search, comparison, and routing optimization
✅ **Three Mandate Types**: Intent, Cart, and Payment mandates
✅ **Scope Enforcement**: Agents limited by mandate authorizations
✅ **Fraud Detection**: Risk scoring with agent-presence signals
✅ **Real-time Streaming**: Progressive UI updates as agents execute
✅ **Audit Trail**: Complete transaction history with cryptographic proofs

## Quick Start

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Configure Environment
Edit `.env` file:
```bash
# Vertex AI
GOOGLE_PROJECT_ID=your-project-id
GOOGLE_LOCATION=us-east1
MODEL=gemini-2.5-flash

# Global Payments
GLOBAL_PAYMENTS_TERMINAL_ID=your-terminal-id
GLOBAL_PAYMENTS_API_KEY=your-api-key

# Fraud Detection
FRAUD_THRESHOLD=0.85
```

### 3. Run Backend
```bash
python main.py
```

Server starts at `http://localhost:8000`

### 4. Open Frontend
```bash
cd ../ap2_frontend_updated
# Open index.html in browser
```

## System Architecture

```
Frontend (Browser)
  ├── User Registration (DID generation)
  ├── Agent Marketplace (VC verification)
  └── AI Agent (Streaming workflow)
       ↓
Backend (FastAPI)
  ├── DID Management (did:key generation)
  ├── Trust Registry (VC issuance)
  ├── Mandate Routes (Intent, Cart, Payment)
  ├── Multi-Agent Orchestrator (Streaming)
  │   ├── Shopping Agent (7 steps)
  │   └── A2A Chain (Merchant → Fraud → Payment)
  ├── DIDComm Messaging (Signed messages)
  ├── Crypto Utils (ECDSA signing/verification)
  └── Global Payments Gateway
       ↓
Global Payments Transnox (Sandbox)
```

## Two Workflows

### 1. Interactive Demo
- Manual step-by-step process
- User registers and generates ECDSA keys
- Browser signs mandates with Web Crypto API
- Backend verifies signatures
- Real Global Payments authorization

### 2. AI Agent
- Autonomous shopping with 4 agents
- Vertex AI generates products and selects best match
- Backend signs mandates with delegated keys
- Multi-agent orchestration
- Real Global Payments authorization

## AI Agent Workflow (7 Steps)

### Shopping Agent
1. **Verify Intent**: Validates intent mandate exists and is signed
2. **Interpret Intent**: Vertex AI parses user query
3. **Search Products**: AI generates 3 product listings
4. **Compare & Select**: AI selects best product
5. **Create Cart Mandate**: User signs authorization for cart
6. **Create Payment Mandate**: User signs authorization for payment
7. **Finalize Order**: Complete transaction setup

### Merchant Agent (A2A)
- Receives DIDComm message from Shopping Agent
- Verifies cart mandate signature
- Validates inventory and pricing
- Creates cart
- Forwards to Fraud Agent via DIDComm

### Fraud Detection Agent (A2A)
- Receives DIDComm message from Merchant Agent
- Analyzes transaction risk
- Checks amount, user history, modality
- Risk score < 0.85 = APPROVE
- Forwards to Payment Agent via DIDComm

### Payment Network Agent (A2A)
- Receives DIDComm message from Fraud Agent
- Verifies payment mandate signature
- Routes to Global Payments processor
- Identifies card network (VISA/Mastercard/Amex)
- Authorizes payment with real gateway
- Returns transaction ID and auth code

## ECDSA Signatures

### Algorithm
- **Curve**: P-256 (secp256r1)
- **Hash**: SHA-256
- **Format**: DER-encoded hex (128 characters)

### Interactive Demo
```javascript
// Browser generates signature
crypto.subtle.sign(
  { name: 'ECDSA', hash: 'SHA-256' },
  privateKey,
  data
)
```

### AI Agent
```python
# Backend generates signature
private_key.sign(
  data_hash,
  ec.ECDSA(hashes.SHA256())
)
```

### Verification
```python
# Backend verifies all signatures
public_key.verify(
  signature_bytes,
  message_bytes,
  ec.ECDSA(hashes.SHA256())
)
```

## Mandate Types

### 1. Intent Mandate
```json
{
  "mandate_id": "intent_abc123",
  "user_id": "alice_2024",
  "intent_text": "Find running shoes under $100",
  "signature": "3045022100a1b2c3d4...",
  "expires_at": "2024-02-15T10:00:00Z"
}
```

### 2. Cart Mandate (Dual Signatures)
```json
{
  "mandate_id": "cart_def456",
  "merchant_id": "merchant_demo_001",
  "user_id": "alice_2024",
  "items": [{...}],
  "total_price": 95.00,
  "signatures": {
    "merchant": "3045022100...",
    "user": "304502210098...",
    "algorithm": "ECDSA-P256-SHA256"
  }
}
```

### 3. Payment Mandate
```json
{
  "mandate_id": "payment_ghi789",
  "cart_mandate_id": "cart_def456",
  "amount": 95.00,
  "modality": "human_present",
  "signature": {
    "user": "3045022100...",
    "algorithm": "ECDSA-P256-SHA256"
  }
}
```

## Global Payments Integration

### Request
```json
{
  "TerminalID": "18684561000001",
  "TransactionType": "SALE",
  "Amount": "9500",
  "CardNumber": "4111111111111111",
  "ExpirationMonth": "12",
  "ExpirationYear": "25",
  "CVV": "123"
}
```

### Response
```json
{
  "AuthResponse": {
    "status": "PASS",
    "authCode": "123456",
    "transactionID": "GP_abc123xyz"
  }
}
```

## API Endpoints

### Mandates
- `POST /api/v1/mandates/intent` - Create intent mandate
- `POST /api/v1/mandates/cart` - Create cart mandate
- `POST /api/v1/mandates/payment` - Create payment mandate

### Transactions
- `POST /api/v1/transactions/authorize` - Authorize payment

### Multi-Agent
- `POST /api/v1/multi-agent/orchestrate` - Run all 4 agents

### Users
- `POST /api/v1/users/generate-keys` - Generate ECDSA key pair

## Directory Structure

```
ap2_payment_processor_complete/
├── main.py                     # FastAPI entry point
├── requirements.txt            # Dependencies
├── .env                        # Configuration
├── test_keys.json             # ECDSA keys for POC
│
└── app/
    ├── config.py              # Settings
    ├── models.py              # Database models
    ├── database.py            # SQLite connection
    ├── crypto_utils.py        # ECDSA signing/verification
    │
    ├── routes/
    │   ├── mandates.py        # Mandate endpoints
    │   ├── transactions.py    # Transaction endpoints
    │   ├── multi_agent.py     # Multi-agent orchestrator
    │   └── users.py           # User registration
    │
    ├── agent/
    │   ├── langgraph_agent.py # Shopping agent (6 steps)
    │   ├── merchant_agent.py  # Merchant agent
    │   ├── fraud_agent.py     # Fraud detection
    │   └── payment_network_agent.py  # Payment routing
    │
    └── services/
        └── global_payments.py # Global Payments gateway
```

## Testing

### 1. Interactive Demo
1. Open frontend in browser
2. Go to "Interactive Demo" tab
3. Register new user
4. Create intent mandate
5. Create cart mandate
6. Create payment mandate
7. Authorize transaction

### 2. AI Agent
1. Go to "AI Agent" tab
2. Select user
3. Enter intent: "Find running shoes under $100"
4. Set budget: $100
5. Click "Run AI Agent"
6. View results and mandates

### 3. View Mandates
- Expand "View detailed steps" under Shopping Agent
- Click "📜 View Mandate (ECDSA Signed)"
- See full mandate JSON with signatures

## Configuration

### Fraud Detection
```bash
FRAUD_THRESHOLD=0.85  # 0-1, higher = stricter
```

Risk factors:
- High amount (>$500): +0.15
- Autonomous mode: +0.05
- New user: +0.05

### Vertex AI
```bash
GOOGLE_PROJECT_ID=your-project-id
GOOGLE_LOCATION=us-east1
MODEL=gemini-2.5-flash
```

### Global Payments
```bash
GLOBAL_PAYMENTS_GATEWAY_URL=https://stagegw.transnox.com/...
GLOBAL_PAYMENTS_TERMINAL_ID=your-terminal-id
GLOBAL_PAYMENTS_API_KEY=your-api-key
```

## Documentation

- **AP2_WORKFLOW_GUIDE.md** - Complete step-by-step workflow explanation
- **CRYPTOGRAPHY_VERIFICATION.md** - How to verify ECDSA signatures
- **ECDSA_SIGNATURE_FLOW.md** - Signature generation and verification
- **AI_AGENT_SETUP.md** - Vertex AI configuration

## API Documentation

Interactive docs available at:
- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

## Troubleshooting

### Backend Logs
Check for:
```
✓ Signature verified for [user_id]
REAL ECDSA signatures generated
✓ Cart mandate created
✓ Payment authorized
```

### Frontend Console
Check for:
```
🔍 Frontend: Signing data: {...}
🔍 Frontend: Generated ECDSA signature: [hex]
```

### Common Issues
1. **Signature verification failed**: Check key format (PEM)
2. **Global Payments error**: Verify credentials in .env
3. **AI Agent fails**: Check Vertex AI credentials
4. **No mandates shown**: Expand "View detailed steps"

## Production Considerations

⚠️ This is a POC. For production:
- Use HSM for key storage
- Implement key rotation
- Add certificate authority validation
- Use production Global Payments endpoint
- Add rate limiting and monitoring
- Implement proper user authentication
- Store keys securely (not in test_keys.json)

## License

Global Payments AP2 Payment Processor Implementation
