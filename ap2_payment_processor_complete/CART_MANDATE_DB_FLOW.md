# Cart Mandate Database Flow - Detailed Explanation

## Overview

The cart mandate goes through TWO database operations:
1. **Initial INSERT** by Shopping Agent (with agent + user signatures)
2. **UPDATE** by Merchant Agent (adds merchant signature)

---

## Step-by-Step Database Operations

### STEP 1: Shopping Agent Creates Cart Mandate

**Location**: `app/agent/langgraph_agent.py → create_cart_mandate()`

**What Happens:**

```python
# 1. Create cart mandate object
cart_mandate = CartMandate(
    id="cart_uuid_123",
    intent_mandate_id="intent_uuid_456",
    merchant_id="merchant_demo_001",
    user_id="alice",
    items=[{"name": "Laptop", "price": 899, "qty": 1}],
    total_price=899.00,
    merchant_signature="",  # ← EMPTY initially
    user_signature="user_signature_hex",
    agent_credential={...full_vc...},  # ← VC included here
    created_at=datetime.utcnow(),
    is_valid=True
)

# 2. INSERT into database
session.add(cart_mandate)
session.commit()
```

**Database State After INSERT:**

```sql
-- cart_mandates table
INSERT INTO cart_mandates (
    id,
    intent_mandate_id,
    merchant_id,
    user_id,
    items,
    total_price,
    merchant_signature,  -- EMPTY STRING ""
    user_signature,      -- "abc123def456..."
    agent_credential,    -- Full VC JSON
    created_at,
    is_valid
) VALUES (
    'cart_uuid_123',
    'intent_uuid_456',
    'merchant_demo_001',
    'alice',
    '[{"name":"Laptop","price":899,"qty":1}]',
    899.00,
    '',  -- ← NO MERCHANT SIGNATURE YET
    'abc123def456...',
    '{"@context":["https://www.w3.org/2018/credentials/v1"],...}',
    '2024-01-01 10:00:00',
    1
);
```

**Key Points:**
- ✅ Cart mandate EXISTS in database
- ✅ Has agent_credential (VC) field populated
- ✅ Has user_signature
- ❌ merchant_signature is EMPTY
- ⚠️ Cart is NOT yet accepted by merchant

---

### STEP 2: Merchant Agent Receives Cart via A2A

**Location**: `app/agent/merchant_agent.py → process_cart_proposal()`

**What Happens:**

```python
# 1. Merchant receives cart_proposal message from A2A server
cart_data = message['payload']['cart_mandate']
agent_credential = cart_data['agent_credential']

# 2. Verify VC signature and scope
is_valid = verify_vc(agent_credential, user_public_key)
scope_valid = validate_scope(agent_credential, cart_data['total_price'])

# 3. If valid, merchant signs the cart
merchant_signature = sign_data(cart_data, merchant_private_key)
```

---

### STEP 3: Merchant Agent Updates Cart Mandate

**Location**: `app/agent/merchant_agent.py → process_cart_proposal()`

**What Happens:**

```python
# 1. Query existing cart mandate from database
session = get_db_session()
cart_mandate = session.query(CartMandate).filter_by(
    id="cart_uuid_123"
).first()

# 2. UPDATE merchant_signature field
cart_mandate.merchant_signature = "merchant_signature_hex"

# 3. Commit update to database
session.commit()
```

**SQL Equivalent:**

```sql
-- UPDATE operation
UPDATE cart_mandates
SET merchant_signature = 'xyz789ghi012...'
WHERE id = 'cart_uuid_123';
```

**Database State After UPDATE:**

```sql
-- cart_mandates table (SAME ROW, UPDATED)
id: 'cart_uuid_123'
intent_mandate_id: 'intent_uuid_456'
merchant_id: 'merchant_demo_001'
user_id: 'alice'
items: '[{"name":"Laptop","price":899,"qty":1}]'
total_price: 899.00
merchant_signature: 'xyz789ghi012...'  -- ← NOW POPULATED
user_signature: 'abc123def456...'
agent_credential: '{"@context":...}'   -- ← UNCHANGED
created_at: '2024-01-01 10:00:00'
is_valid: 1
```

**Key Points:**
- ✅ SAME cart mandate row (not a new row)
- ✅ merchant_signature NOW populated
- ✅ agent_credential UNCHANGED (still there)
- ✅ Cart is NOW fully signed by all parties
- ✅ Ready for payment processing

---

## Visual Database Timeline

```
TIME: T0 (Shopping Agent)
┌─────────────────────────────────────────────────────────────┐
│ cart_mandates table                                          │
├─────────────────────────────────────────────────────────────┤
│ id: cart_uuid_123                                           │
│ merchant_signature: ""           ← EMPTY                    │
│ user_signature: "abc123..."      ← POPULATED                │
│ agent_credential: {...full VC...} ← POPULATED              │
└─────────────────────────────────────────────────────────────┘
                    ↓
        [Cart sent to merchant via A2A]
                    ↓
        [Merchant verifies VC and signatures]
                    ↓
TIME: T1 (Merchant Agent)
┌─────────────────────────────────────────────────────────────┐
│ cart_mandates table (SAME ROW)                              │
├─────────────────────────────────────────────────────────────┤
│ id: cart_uuid_123                                           │
│ merchant_signature: "xyz789..."  ← NOW POPULATED            │
│ user_signature: "abc123..."      ← UNCHANGED                │
│ agent_credential: {...full VC...} ← UNCHANGED              │
└─────────────────────────────────────────────────────────────┘
```

---

## Detailed Field-by-Field Comparison

| Field | After Shopping Agent INSERT | After Merchant Agent UPDATE |
|-------|----------------------------|----------------------------|
| `id` | cart_uuid_123 | cart_uuid_123 (same) |
| `intent_mandate_id` | intent_uuid_456 | intent_uuid_456 (same) |
| `merchant_id` | merchant_demo_001 | merchant_demo_001 (same) |
| `user_id` | alice | alice (same) |
| `items` | [{"name":"Laptop"...}] | [{"name":"Laptop"...}] (same) |
| `total_price` | 899.00 | 899.00 (same) |
| `merchant_signature` | **""** (empty) | **"xyz789..."** (CHANGED) |
| `user_signature` | "abc123..." | "abc123..." (same) |
| `agent_credential` | {...full VC...} | {...full VC...} (same) |
| `created_at` | 2024-01-01 10:00:00 | 2024-01-01 10:00:00 (same) |
| `is_valid` | 1 | 1 (same) |

**Only ONE field changes: `merchant_signature`**

---

## Why This Design?

### 1. **Single Source of Truth**
- One cart mandate row = one transaction
- All parties reference same cart_id
- No duplicate or conflicting carts

### 2. **Progressive Signing**
- Agent creates cart → user approves → merchant accepts
- Each party adds their signature sequentially
- Audit trail shows who signed when

### 3. **VC Persistence**
- agent_credential stored with cart
- Merchant can verify VC anytime
- Immutable proof of authorization

### 4. **Atomic Updates**
- Database transaction ensures consistency
- Either merchant signature added or operation fails
- No partial states

---

## Code References

### Shopping Agent - Initial INSERT

**File**: `app/agent/langgraph_agent.py`

```python
def create_cart_mandate(state):
    # ... (VC retrieval and scope verification)
    
    # Create cart mandate with VC
    cart_mandate_data = {
        "id": cart_id,
        "intent_mandate_id": state["intent_mandate"]["id"],
        "merchant_did": merchant_did,
        "user_did": user_did,
        "items": state["cart"]["items"],
        "total_price": state["cart"]["total"],
        "signatures": {
            "agent": agent_signature,
            "user": user_signature,
            "merchant": ""  # ← Empty initially
        },
        "agent_credential": vc_data  # ← VC included
    }
    
    # Store in database
    session = get_db_session()
    cart_mandate = CartMandate(
        id=cart_mandate_data["id"],
        # ... other fields ...
        merchant_signature="",  # ← Empty
        user_signature=cart_mandate_data["signatures"]["user"],
        # Note: agent_credential stored as JSON in database
    )
    session.add(cart_mandate)
    session.commit()
```

### Merchant Agent - UPDATE

**File**: `app/agent/merchant_agent.py`

```python
def process_cart_proposal(cart_data):
    # 1. Verify VC
    vc = cart_data["agent_credential"]
    is_valid = verify_vc(vc, user_public_key)
    
    if not is_valid:
        return {"status": "rejected", "reason": "Invalid VC"}
    
    # 2. Sign cart
    merchant_signature = sign_data(cart_data, merchant_private_key)
    
    # 3. Update database
    session = get_db_session()
    cart_mandate = session.query(CartMandate).filter_by(
        id=cart_data["id"]
    ).first()
    
    cart_mandate.merchant_signature = merchant_signature  # ← UPDATE
    session.commit()
    
    return {"status": "accepted"}
```

---

## Database Schema

**Table**: `cart_mandates`

```sql
CREATE TABLE cart_mandates (
    id VARCHAR PRIMARY KEY,
    intent_mandate_id VARCHAR,
    merchant_id VARCHAR NOT NULL,
    user_id VARCHAR NOT NULL,
    items JSON NOT NULL,
    total_price FLOAT NOT NULL,
    merchant_signature VARCHAR NOT NULL,  -- Initially empty string
    user_signature VARCHAR NOT NULL,
    agent_credential JSON,  -- ← Stores full VC
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    is_valid BOOLEAN DEFAULT TRUE
);
```

**Note**: `agent_credential` is a JSON column storing the entire VC object.

---

## What Gets Stored in agent_credential Field?

**Full VC JSON** (example):

```json
{
  "@context": ["https://www.w3.org/2018/credentials/v1"],
  "id": "urn:uuid:vc-12345",
  "type": ["VerifiableCredential", "AgentAuthorizationCredential"],
  "issuer": "did:key:z6MkUser...",
  "issuanceDate": "2024-01-01T00:00:00Z",
  "expirationDate": "2025-01-01T00:00:00Z",
  "credentialSubject": {
    "id": "did:key:z6MkAgent...",
    "paymentScope": {
      "maxAmount": 1000,
      "validUntil": "2025-01-01T00:00:00Z",
      "allowedMerchants": ["did:key:z6MkMerchant..."]
    }
  },
  "proof": {
    "type": "EcdsaSecp256r1Signature2019",
    "created": "2024-01-01T00:00:00Z",
    "proofPurpose": "assertionMethod",
    "verificationMethod": "did:key:z6MkUser...#key-1",
    "jws": "eyJhbGciOiJFUzI1NiIsImI2NCI6ZmFsc2UsImNyaXQiOlsiYjY0Il19..abc123"
  }
}
```

This entire JSON object is stored in the `agent_credential` column.

---

## Summary

### Database Operations:

1. **INSERT** (Shopping Agent):
   - Creates new cart_mandates row
   - Includes agent_credential (VC)
   - merchant_signature = ""

2. **UPDATE** (Merchant Agent):
   - Updates SAME row
   - Sets merchant_signature = "xyz..."
   - agent_credential unchanged

### Key Insight:

**The VC travels WITH the cart mandate** through the entire flow:
- Created by user during registration
- Retrieved by agent from database
- Attached to cart mandate on INSERT
- Verified by merchant before UPDATE
- Remains in database for audit trail

This ensures the merchant can always verify the agent's authorization by checking the VC stored in the cart mandate.
