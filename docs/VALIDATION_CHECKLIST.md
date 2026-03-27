# AP2 Validation Checklist

## Current Implementation Status

### ✅ Implemented Validations

#### 1. **Agent Authorization VC Validation** (Streaming Endpoint)
**Location**: `app/routes/multi_agent_stream.py`
- ✅ VC exists (user authorized agent)
- ✅ VC not expired (`expires_at` check)
- ✅ Transaction amount within authorized limit (`maxAmount`)
- ✅ VC not revoked

#### 2. **Intent Mandate Validation** (Shopping Agent)
**Location**: `app/agent/langgraph_agent.py` - `verify_intent_mandate()`
- ✅ Intent mandate exists
- ✅ Intent mandate not expired
- ✅ Intent mandate signature present

#### 3. **Agent Certification** (Shopping Agent)
**Location**: `app/agent/langgraph_agent.py` - `create_cart_mandate()`
- ✅ Agent has valid credential
- ✅ Agent has required capability (`payment_authorization`)
- ✅ Agent credential not revoked

#### 4. **Payment Scope Enforcement** (Shopping Agent)
**Location**: `app/services/scope_enforcement.py`
- ✅ Amount within `maxAmount`
- ✅ Authorization not expired (`validUntil`)
- ✅ Merchant in `allowedMerchants` list
- ✅ VC has `paymentScope`

#### 5. **Merchant Verification** (Shopping Agent)
**Location**: `app/agent/langgraph_agent.py` - `create_cart_mandate()`
- ✅ Merchant exists in database
- ✅ Merchant has valid credential
- ✅ Merchant credential not revoked
- ✅ Merchant has `verificationStatus: "verified"`

#### 6. **Cart Mandate Validation** (Shopping Agent)
**Location**: `app/agent/langgraph_agent.py` - `authorize_payment()`
- ✅ Cart mandate exists before creating payment mandate

#### 7. **Payment Mandate Validation** (Payment Network Agent)
**Location**: `app/agent/payment_network_agent.py` - `authorize_payment()`
- ✅ Payment mandate exists before processing payment

---

## ❌ Missing Validations

### 1. **User DID Verification**
**Issue**: No verification that user DID is valid/registered
**Location**: Should be in `multi_agent_stream.py`
**Fix**:
```python
# Check user exists
user = session.query(User).filter_by(did=request.user_did).first()
if not user:
    raise Exception("User not found. Please register first.")
```

### 2. **Signature Verification**
**Issue**: Signature verification disabled for demo
**Location**: Multiple places
**Current**: `# NOTE: Signature verification disabled for demo`
**Production**: Must verify all signatures

### 3. **VC Proof Verification**
**Issue**: VC cryptographic proof not verified
**Location**: Should be in `scope_enforcement.py`
**Fix**: Verify JWS signature in VC proof

### 4. **DIDComm Message Signature Verification**
**Issue**: A2A messages may not verify signatures
**Location**: `app/routes/a2a_receive.py`
**Fix**: Verify `jws` field in every DIDComm message

### 5. **Nonce Replay Protection**
**Issue**: No check for duplicate nonces
**Location**: Mandate creation endpoints
**Fix**: Store used nonces, reject duplicates

### 6. **Rate Limiting**
**Issue**: No rate limiting on API endpoints
**Location**: All endpoints
**Fix**: Add rate limiting middleware

### 7. **Transaction Amount Validation**
**Issue**: No check that selected product price matches authorized amount
**Location**: Shopping agent after product selection
**Fix**:
```python
if selected_product['price'] > state['max_price']:
    raise Exception("Selected product exceeds budget")
```

### 8. **Mandate Chain Validation**
**Issue**: No verification that payment mandate references valid cart mandate
**Location**: Payment mandate creation
**Fix**: Verify cart_mandate_id exists and belongs to same user

### 9. **Concurrent Transaction Protection**
**Issue**: No check for concurrent transactions with same mandate
**Location**: Mandate usage tracking
**Fix**: Add transaction lock or mandate usage counter

### 10. **VC Delegation Chain Validation**
**Issue**: No verification of VC issuer chain
**Location**: VC validation
**Fix**: Verify issuer DID is authorized to issue credentials

---

## 🔧 Recommended Fixes (Priority Order)

### High Priority (Security Critical)

1. **Enable Signature Verification**
   - Remove demo bypasses
   - Verify all ECDSA signatures
   - Verify VC proofs

2. **Add User Existence Check**
   - Verify user DID is registered
   - Check user not suspended/banned

3. **Verify DIDComm Signatures**
   - Validate JWS in all A2A messages
   - Prevent message tampering

4. **Add Nonce Replay Protection**
   - Store used nonces in database
   - Reject duplicate nonces

### Medium Priority (Business Logic)

5. **Validate Transaction Amounts**
   - Ensure product price ≤ max_price
   - Ensure payment amount = cart total

6. **Mandate Chain Validation**
   - Verify payment → cart → intent chain
   - Ensure all mandates belong to same user

7. **Concurrent Transaction Protection**
   - Lock mandates during use
   - Prevent double-spending

### Low Priority (Operational)

8. **Rate Limiting**
   - Prevent API abuse
   - Add per-user limits

9. **VC Issuer Chain Validation**
   - Verify trust registry authorities
   - Check issuer credentials

10. **Audit Logging Enhancement**
    - Log all validation failures
    - Track suspicious activity

---

## Implementation Guide

### Fix #1: User Existence Check

**File**: `app/routes/multi_agent_stream.py`

```python
# Add after DIDAuth.authenticate_request()
from app.models import User

session = get_db_session()
try:
    user = session.query(User).filter_by(did=request.user_did).first()
    if not user:
        raise Exception("User not registered. Please register via /api/v1/users/generate-keys")
finally:
    session.close()
```

### Fix #2: Product Price Validation

**File**: `app/agent/langgraph_agent.py` in `compare_and_select()`

```python
# Add after selecting product
if selected['price'] > state['max_price']:
    error_msg = f"Selected product ${selected['price']} exceeds budget ${state['max_price']}"
    logger.error(f"  ✗ {error_msg}")
    state['error'] = error_msg
    state['status'] = "failed"
    return state
```

### Fix #3: Mandate Chain Validation

**File**: `app/agent/langgraph_agent.py` in `authorize_payment()`

```python
# Add before creating payment mandate
from app.models import CartMandate

session = get_db_session()
try:
    cart_mandate = session.query(CartMandate).filter_by(
        mandate_id=state['cart_mandate_id'],
        user_did=state['user_id']
    ).first()
    
    if not cart_mandate:
        raise Exception("Cart mandate not found or doesn't belong to user")
finally:
    session.close()
```

### Fix #4: Nonce Replay Protection

**File**: `app/routes/mandates.py`

```python
# Add to all mandate creation endpoints
from app.models import UsedNonce

session = get_db_session()
try:
    # Check if nonce already used
    existing = session.query(UsedNonce).filter_by(
        nonce=mandate.nonce
    ).first()
    
    if existing:
        raise HTTPException(400, "Nonce already used (replay attack detected)")
    
    # Store nonce
    used_nonce = UsedNonce(
        nonce=mandate.nonce,
        used_at=datetime.utcnow()
    )
    session.add(used_nonce)
    session.commit()
finally:
    session.close()
```

---

## Testing Validation

### Test Cases

1. **Expired VC**: Authorize agent with past date → Should fail
2. **Exceeded Amount**: Set max $50, try to buy $100 product → Should fail
3. **Unauthorized Merchant**: Authorize for merchant A, try to buy from merchant B → Should fail
4. **Revoked VC**: Revoke authorization, try transaction → Should fail
5. **No Intent Mandate**: Skip intent mandate, try transaction → Should fail
6. **Expired Intent Mandate**: Create expired intent, try transaction → Should fail
7. **Invalid User**: Use non-existent DID → Should fail
8. **Uncertified Agent**: Remove agent credential, try transaction → Should fail
9. **Unverified Merchant**: Remove merchant credential, try transaction → Should fail
10. **Nonce Replay**: Submit same mandate twice → Second should fail

---

## Summary

**Currently Implemented**: 7 major validation categories
**Missing**: 10 validation gaps (3 high priority, 3 medium, 4 low)

**Next Steps**:
1. Add user existence check (5 minutes)
2. Add product price validation (5 minutes)
3. Add mandate chain validation (10 minutes)
4. Enable signature verification (requires production keys)
5. Add nonce replay protection (requires database schema update)

**Estimated Time to Complete All Fixes**: 2-3 hours
