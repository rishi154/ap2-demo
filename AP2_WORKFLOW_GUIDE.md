# AP2 Payment System - Complete Workflow Guide

## Overview

This guide explains step-by-step how the AP2 (Agent Payments Protocol) payment system works with 4 AI agents, ECDSA signatures, and Global Payments integration.

## System Architecture

```
┌─────────────────┐
│  Frontend (UI)  │
│  - Interactive  │
│  - AI Agent     │
└────────┬────────┘
         │
         ▼
┌─────────────────────────────────────────────────────────┐
│              Backend (FastAPI)                          │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐ │
│  │   Mandate    │  │  Multi-Agent │  │   Crypto     │ │
│  │   Routes     │  │ Orchestrator │  │   Utils      │ │
│  └──────────────┘  └──────────────┘  └──────────────┘ │
│                                                         │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐ │
│  │  Shopping    │  │   Merchant   │  │    Fraud     │ │
│  │   Agent      │  │    Agent     │  │    Agent     │ │
│  └──────────────┘  └──────────────┘  └──────────────┘ │
│                                                         │
│  ┌──────────────┐  ┌──────────────┐                   │
│  │   Payment    │  │    Global    │                   │
│  │   Network    │  │   Payments   │                   │
│  │   Agent      │  │   Gateway    │                   │
│  └──────────────┘  └──────────────┘                   │
└─────────────────────────────────────────────────────────┘
         │
         ▼
┌─────────────────┐
│ Global Payments │
│ Transnox Gateway│
│   (Sandbox)     │
└─────────────────┘
```

## Two Workflows

### 1. Interactive Demo Workflow (Manual)
### 2. AI Agent Workflow (Autonomous)

---

## Interactive Demo Workflow

### Step 1: User Registration
**Location**: Interactive Demo tab → Register New User section

**Process**:
1. User enters user ID (e.g., "alice_2024")
2. Click "Register User"
3. Backend generates ECDSA P-256 key pair
4. Keys stored in browser localStorage
5. Public key registered with backend

**Code Flow**:
```
Frontend (app.js) → registerNewUser()
  ↓
Backend (/api/v1/users/generate-keys)
  ↓
crypto_utils.py → KeyManager.generate_key_pair()
  ↓
Returns: {private_key: PEM, public_key: PEM}
```

**Result**: User can now sign mandates with their private key

---

### Step 2: Create Intent Mandate
**Location**: Interactive Demo tab → Step 1

**Process**:
1. User enters shopping intent: "Find white running shoes under $100"
2. User sets max price: $100
3. Click "Start Transaction"
4. Frontend generates ECDSA signature using user's private key
5. Backend verifies signature with user's public key
6. Intent mandate stored in database

**Code Flow**:
```
Frontend:
  intentData = {user_id, intent_text, conditions}
  signature = generateSignature(intentData, privateKey)  // Web Crypto API
  POST /api/v1/mandates/intent

Backend:
  routes/mandates.py → ingest_intent_mandate()
  crypto_utils.py → Signer.verify_signature()
  database.py → store IntentMandate
```

**Mandate Structure**:
```json
{
  "mandate_id": "intent_abc123",
  "user_id": "alice_2024",
  "intent_text": "Find white running shoes under $100",
  "conditions": {"max_price": 100},
  "signature": "3045022100a1b2c3...",
  "expires_at": "2024-02-15T10:00:00Z"
}
```

**Cryptography**: Real ECDSA-P256-SHA256 signature verified by backend

---

### Step 3: Create Cart Mandate
**Location**: Interactive Demo tab → Step 2

**Process**:
1. User clicks "Proceed to Cart"
2. Cart created with selected product
3. **Dual signatures required**:
   - Merchant signs cart data
   - User signs cart data
4. Backend verifies both signatures
5. Cart mandate stored

**Code Flow**:
```
Frontend:
  cartData = {merchant_id, user_id, items, total_price}
  merchantSig = generateSignature(cartData, merchantPrivateKey)
  userSig = generateSignature(cartData, userPrivateKey)
  POST /api/v1/mandates/cart

Backend:
  routes/mandates.py → ingest_cart_mandate()
  Verify merchant signature ✓
  Verify user signature ✓
  database.py → store CartMandate
```

**Mandate Structure**:
```json
{
  "mandate_id": "cart_def456",
  "merchant_id": "merchant_demo_001",
  "user_id": "alice_2024",
  "items": [{"name": "Nike Air Zoom", "price": 89.99, "quantity": 1}],
  "total_price": 89.99,
  "merchant_signature": "3045022100...",
  "user_signature": "304502210098..."
}
```

**Cryptography**: Two real ECDSA signatures verified

---

### Step 4: Create Payment Mandate
**Location**: Interactive Demo tab → Step 3

**Process**:
1. User selects modality (human_present / human_not_present)
2. Click "Proceed to Payment"
3. Payment mandate created linking to cart
4. User signature required

**Mandate Structure**:
```json
{
  "mandate_id": "payment_ghi789",
  "cart_mandate_id": "cart_def456",
  "modality": "human_present",
  "amount": 89.99,
  "credential_ref": "visa_4111"
}
```

---

### Step 5: Authorize Transaction
**Location**: Interactive Demo tab → Step 4

**Process**:
1. Click "Process Payment"
2. Backend calls Global Payments Transnox gateway
3. Real credit card authorization
4. Transaction result displayed

**Code Flow**:
```
Frontend:
  POST /api/v1/transactions/authorize

Backend:
  routes/transactions.py → authorize_transaction()
  services/global_payments.py → authorize_sale()
  
Global Payments API:
  POST https://stagegw.transnox.com/servlets/Transnox_API_server
  Request: {amount, card_number, exp_date, cvv, ...}
  Response: {status: "PASS", authCode, transactionID}
```

**Result**: Real transaction ID and authorization code from Global Payments

---

## AI Agent Workflow (Autonomous)

### Overview
4 AI agents work together to complete purchase autonomously:
1. **Shopping Agent** - Finds and selects product
2. **Merchant Agent** - Verifies inventory and creates cart
3. **Fraud Detection Agent** - Analyzes transaction risk
4. **Payment Network Agent** - Routes to Global Payments

---

### Agent 1: Shopping Agent (6 Steps)

**Location**: Backend → `app/agent/langgraph_agent.py`

#### Step 1: Interpret Intent
```python
User input: "Find running shoes under $100"
↓
Vertex AI Gemini parses intent
↓
Output: {
  product_type: "running shoes",
  key_features: ["comfortable", "durable"],
  price_range: {max: 100}
}
```

#### Step 2: Search Products
```python
Vertex AI generates 3 product listings
↓
Products filtered by price
↓
Output: [
  {id: "prod_001", name: "Nike Air Zoom", price: 89.99, rating: 4.5},
  {id: "prod_002", name: "Adidas Ultraboost", price: 95.00, rating: 4.7},
  {id: "prod_003", name: "New Balance 990", price: 85.00, rating: 4.3}
]
```

#### Step 3: Compare and Select
```python
Vertex AI compares products
↓
Selects best match based on features, price, rating
↓
Output: {
  selected_product_id: "prod_002",
  reasoning: "Best rating and features within budget"
}
```

#### Step 4: Create Cart Mandate
```python
Load keys from test_keys.json
↓
Generate REAL ECDSA signatures:
  - Merchant signs cart data
  - User signs cart data (agent-delegated)
↓
Cart mandate created with signatures
```

**Mandate Structure**:
```json
{
  "mandate_id": "cart_agent_alice_20",
  "type": "cart",
  "merchant_id": "merchant_demo_001",
  "user_id": "alice_2024",
  "items": [{...}],
  "total_price": 95.00,
  "signatures": {
    "merchant": "3045022100a1b2c3d4e5f6...",  // 128 hex chars
    "user": "304502210098765432109876...",     // 128 hex chars
    "algorithm": "ECDSA-P256-SHA256",
    "note": "POC: Real ECDSA signatures with agent-delegated keys"
  }
}
```

#### Step 5: Create Payment Mandate
```python
Load user private key
↓
Generate REAL ECDSA signature for payment
↓
Payment mandate created
```

**Mandate Structure**:
```json
{
  "mandate_id": "payment_agent_alice_20",
  "type": "payment",
  "cart_mandate_id": "cart_agent_alice_20",
  "amount": 95.00,
  "modality": "human_present",
  "signature": {
    "user": "3045022100i9j0k1l2m3n4...",
    "algorithm": "ECDSA-P256-SHA256",
    "note": "POC: Real ECDSA signature with agent-delegated key"
  }
}
```

#### Step 6: Complete Transaction
```python
Transaction finalized
↓
Transaction ID generated
↓
Output: {transaction_id: "txn_agent_alice_20"}
```

---

### Agent 2: Merchant Agent

**Location**: Backend → `app/agent/merchant_agent.py`

**Process**:
1. Receives product ID from Shopping Agent
2. Verifies inventory availability
3. Validates pricing (uses price from Shopping Agent)
4. Creates cart with merchant details

**Output**:
```json
{
  "status": "completed",
  "cart_data": {
    "merchant_id": "merchant_demo_001",
    "items": [{...}],
    "total_price": 95.00
  }
}
```

---

### Agent 3: Fraud Detection Agent

**Location**: Backend → `app/agent/fraud_agent.py`

**Process**:
1. Analyzes transaction for risk factors
2. Checks:
   - Transaction amount (high = +0.15 risk)
   - User history (new user = +0.05 risk)
   - Modality (autonomous = +0.05 risk)
   - Velocity patterns
3. Calculates risk score (0-1)
4. Compares to threshold (0.85)

**Risk Scoring**:
```python
base_risk = 0.1
if amount > 500: risk += 0.15
if modality == "human_not_present": risk += 0.05
if new_user: risk += 0.05

if risk < 0.85: recommendation = "APPROVE"
else: recommendation = "REVIEW"
```

**Output**:
```json
{
  "status": "completed",
  "risk_score": 0.25,
  "recommendation": "APPROVE",
  "risk_factors": 2
}
```

---

### Agent 4: Payment Network Agent

**Location**: Backend → `app/agent/payment_network_agent.py`

**Process**:

#### Step 1: Route to Processor
```python
Identify card network (VISA/Mastercard/Amex)
↓
Route to Global Payments processor
↓
Output: {
  card_network: "VISA",
  processor: "Global Payments",
  endpoint: "https://stagegw.transnox.com/..."
}
```

#### Step 2: Optimize Routing
```python
Vertex AI analyzes routing options
↓
Considers fees, success rates, processing time
↓
Confirms optimal route
```

#### Step 3: Authorize Payment
```python
Call Global Payments API
↓
Request: {
  amount: 9500,  // cents
  card_number: "4111111111111111",
  exp_month: "12",
  exp_year: "25",
  cvv: "123",
  ...
}
↓
Response: {
  status: "PASS",
  authCode: "123456",
  transactionID: "GP_abc123xyz"
}
```

**Output**:
```json
{
  "status": "authorized",
  "network": "VISA",
  "authorization_result": {
    "authorization_code": "123456",
    "transaction_id": "GP_abc123xyz",
    "status": "PASS"
  }
}
```

---

## Multi-Agent Orchestration

**Location**: Backend → `app/routes/multi_agent.py`

**Process**:
```python
1. Shopping Agent runs (6 steps)
   ↓ product selected
   
2. Merchant Agent runs
   ↓ cart created
   
3. Fraud Agent runs
   ↓ risk approved
   
4. Payment Network Agent runs
   ↓ payment authorized
   
5. Return final result
```

**Orchestrator checks**:
- Shopping Agent status = "completed" ✓
- Fraud Agent recommendation = "APPROVE" ✓
- Payment Network status = "authorized" ✓

If any check fails → transaction fails

---

## Viewing Mandates in UI

### AI Agent Tab

1. Run AI Agent with intent
2. Wait for completion
3. Expand "1. Shopping Agent" → "View detailed steps"
4. Find steps:
   - **"create cart mandate"** → Click "📜 View Mandate (ECDSA Signed)"
   - **"create payment mandate"** → Click "📜 View Mandate (ECDSA Signed)"
5. See full mandate JSON with real ECDSA signatures

**What You'll See**:
- Mandate structure
- 128-character hex signatures (64 bytes)
- Algorithm: ECDSA-P256-SHA256
- Timestamps and expiration

---

## Key Differences: Interactive vs AI Agent

| Feature | Interactive Demo | AI Agent |
|---------|-----------------|----------|
| **User Control** | Manual steps | Autonomous |
| **Product Selection** | Hardcoded | AI-generated |
| **Signatures** | Browser generates | Backend generates |
| **Key Storage** | Browser localStorage | test_keys.json |
| **Mandate Display** | JSON in steps | Expandable in UI |
| **Agents** | None | 4 agents |
| **AI Usage** | None | Vertex AI Gemini |

---

## ECDSA Cryptography Details

### Algorithm
- **Curve**: P-256 (secp256r1)
- **Hash**: SHA-256
- **Signature Format**: DER-encoded, hex string (128 chars)

### Frontend (Interactive Demo)
```javascript
// Web Crypto API
crypto.subtle.sign(
  { name: 'ECDSA', hash: 'SHA-256' },
  privateKey,
  data
)
```

### Backend (Both Workflows)
```python
# Python cryptography library
private_key.sign(
  data_hash,
  ec.ECDSA(hashes.SHA256())
)
```

### Verification
```python
public_key.verify(
  signature_bytes,
  message_bytes,
  ec.ECDSA(hashes.SHA256())
)
```

---

## Global Payments Integration

### Request Format
```json
{
  "TerminalID": "18684561000001",
  "TransactionKey": "ND38ZA6J1M6IW3YMWZPLSWG8FWEJ72F1",
  "TransactionType": "SALE",
  "Amount": "9500",  // cents
  "CardNumber": "4111111111111111",
  "ExpirationMonth": "12",
  "ExpirationYear": "25",
  "CVV": "123",
  "ProductName": "Running Shoes",
  "ProductCode": "prod_002",
  "Quantity": "1"
}
```

### Response Format
```json
{
  "AuthResponse": {
    "status": "PASS",
    "authCode": "123456",
    "transactionID": "GP_abc123xyz",
    "responseCode": "00"
  }
}
```

### Status Codes
- **PASS** = Approved
- **FAIL** = Declined
- **ERROR** = System error

---

## Configuration Files

### .env
```bash
# Vertex AI
GOOGLE_PROJECT_ID=steam-collector-339717
GOOGLE_LOCATION=us-east1
MODEL=gemini-2.5-flash

# Global Payments
GLOBAL_PAYMENTS_GATEWAY_URL=https://stagegw.transnox.com/...
GLOBAL_PAYMENTS_TERMINAL_ID=18684561000001
GLOBAL_PAYMENTS_API_KEY=ND38ZA6J1M6IW3YMWZPLSWG8FWEJ72F1

# Fraud
FRAUD_THRESHOLD=0.85
```

### test_keys.json
```json
{
  "user": {
    "private_key": "-----BEGIN PRIVATE KEY-----\n...",
    "public_key": "-----BEGIN PUBLIC KEY-----\n..."
  },
  "merchant": {
    "private_key": "-----BEGIN PRIVATE KEY-----\n...",
    "public_key": "-----BEGIN PUBLIC KEY-----\n..."
  }
}
```

---

## Testing the System

### 1. Start Backend
```bash
cd ap2_payment_processor_complete
python main.py
```

### 2. Open Frontend
```bash
cd ap2_frontend_updated
# Open index.html in browser
```

### 3. Test Interactive Demo
1. Register new user
2. Create intent mandate
3. Create cart mandate
4. Create payment mandate
5. Authorize transaction

### 4. Test AI Agent
1. Select user
2. Enter intent: "Find running shoes under $100"
3. Set budget: $100
4. Click "Run AI Agent"
5. View results and mandates

---

## Troubleshooting

### Backend Logs
```bash
# Check for:
✓ Signature verified for [user_id]
✓ Cart mandate created
✓ Payment authorized
REAL ECDSA signatures generated
```

### Frontend Console
```bash
# Check for:
🔍 Frontend: Signing data: {...}
🔍 Frontend: Generated ECDSA signature: [hex]
```

### Common Issues
1. **Signature verification failed**: Check key format (PEM)
2. **Global Payments error**: Verify credentials in .env
3. **AI Agent fails**: Check Vertex AI credentials
4. **No mandates shown**: Expand "View detailed steps"

---

## Summary

The AP2 system demonstrates:
- ✅ Real ECDSA-P256-SHA256 signatures (both workflows)
- ✅ Multi-agent AI orchestration
- ✅ Real Global Payments integration
- ✅ Fraud detection with risk scoring
- ✅ Dual mandate signatures (cart)
- ✅ Complete payment flow end-to-end

**For step-by-step workflow**: This document (AP2_WORKFLOW_GUIDE.md)
**For cryptography verification**: CRYPTOGRAPHY_VERIFICATION.md
**For setup instructions**: README.md files
