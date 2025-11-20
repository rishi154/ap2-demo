# AP2 Payment Processor - Multi-Agent System with Global Payments

Complete implementation of Agent Payments Protocol (AP2) with 4 AI agents, ECDSA signatures, and real Global Payments integration.

## Features

✅ **4 AI Agents**: Shopping, Merchant, Fraud Detection, Payment Network
✅ **Real ECDSA Cryptography**: P-256 curve with SHA-256 signatures
✅ **Global Payments Integration**: Real Transnox gateway authorization
✅ **Vertex AI Gemini**: Product search, comparison, and routing optimization
✅ **Dual Mandate Signatures**: Cart mandates signed by both merchant and user
✅ **Fraud Detection**: Risk scoring with agent-presence signals
✅ **Interactive Demo**: Manual workflow with browser-based ECDSA signing
✅ **AI Agent Mode**: Autonomous shopping with 6-step workflow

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
  ├── Interactive Demo (Manual workflow)
  └── AI Agent (Autonomous workflow)
       ↓
Backend (FastAPI)
  ├── Mandate Routes (Intent, Cart, Payment)
  ├── Multi-Agent Orchestrator
  │   ├── Shopping Agent (6 steps)
  │   ├── Merchant Agent
  │   ├── Fraud Detection Agent
  │   └── Payment Network Agent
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

## AI Agent Workflow (6 Steps)

### Shopping Agent
1. **Interpret Intent**: Vertex AI parses user query
2. **Search Products**: AI generates 3 product listings
3. **Compare & Select**: AI selects best product
4. **Create Cart Mandate**: ECDSA signatures (merchant + user)
5. **Create Payment Mandate**: ECDSA signature (user)
6. **Complete Transaction**: Finalize purchase

### Merchant Agent
- Verifies inventory
- Validates pricing
- Creates cart

### Fraud Detection Agent
- Analyzes transaction risk
- Checks amount, user history, modality
- Risk score < 0.85 = APPROVE

### Payment Network Agent
- Routes to Global Payments processor
- Identifies card network (VISA/Mastercard/Amex)
- Authorizes payment with real gateway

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
