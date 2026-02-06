# Agent Verification Architecture

## Overview

This document explains how agents verify each other in the AP2 system, clarifying what verification actually happens vs. what should happen in production.

---

## Current Implementation: Two-Level Verification

### Level 1: Self-Verification (Shopping Agent)
**Location:** `app/agent/langgraph_agent.py` → `create_cart_mandate()` → Step 2.4.2

**What happens:**
```python
# Shopping Agent checks its own certification
AgentVerification.verify_agent_certified(
    agent_did="did:key:z6MkAgent456...",
    required_capability="payment_authorization"
)
```

**What's verified:**
- ✅ Shopping Agent has AgentCapabilityCredential
- ✅ Credential not expired
- ✅ Has "payment_authorization" capability
- ✅ Issued by Agent Certification Authority

**Purpose:**
- Defensive programming
- Early error detection
- Ensures agent is properly registered before proceeding

**Security value:**
- ⚠️ Limited - agent verifying itself
- ⚠️ Malicious code could skip this check
- ⚠️ Not a real security control

---

### Level 2: Peer Verification (A2A Communication)
**Location:** `app/routes/a2a_agents.py` → All agent receive endpoints

**What happens:**
```python
# Each agent verifies the PREVIOUS agent in chain
@router.post("/agents/merchant/receive")
async def merchant_agent_receive(request: A2AMessageRequest):
    # 1. Verify sender exists
    sender = session.query(Agent).filter_by(did=message["from"]).first()
    if not sender:
        raise HTTPException(401, "Unknown sender")
    
    # 2. Verify message signature
    sender_public_key = KeyManager.load_public_key(sender.public_key)
    if not A2AMessaging.verify_message(message, sender_public_key):
        raise HTTPException(401, "Invalid signature")
```

**What's verified:**
- ✅ Sender agent exists in database (registered)
- ✅ Message signature is cryptographically valid
- ✅ Message was signed by sender's private key
- ✅ Message not tampered with

**What's NOT verified:**
- ❌ Sender's AgentCapabilityCredential
- ❌ Sender has required capabilities
- ❌ Sender is certified by authority

**Security value:**
- ✅ Strong - cryptographic verification
- ✅ Prevents impersonation
- ✅ Ensures message authenticity
- ⚠️ But doesn't verify agent capabilities

---

## Verification Chain

```
User → Shopping Agent
  ↓ (no verification - user trusts shopping agent)

Shopping Agent:
  1. Loads its keys: load_agent_keys("system_shopping_agent")
  2. Signs cart mandate with its private key
  3. Creates A2A message signed with its private key
  ↓
Merchant Agent receives:
  1. Verifies Shopping Agent exists in database ✅
  2. Verifies message signature with Shopping Agent's public key ✅
  3. Does NOT verify Shopping Agent's AgentCapabilityCredential ❌
  4. Processes cart
  5. Loads its keys: load_agent_keys("system_merchant_agent")
  6. Creates A2A message signed with its private key
  ↓
Fraud Agent receives:
  1. Verifies Merchant Agent exists in database ✅
  2. Verifies message signature with Merchant Agent's public key ✅
  3. Does NOT verify Merchant Agent's AgentCapabilityCredential ❌
  4. Runs fraud detection
  5. Loads its keys: load_agent_keys("system_fraud_agent")
  6. Creates A2A message signed with its private key
  ↓
Payment Agent receives:
  1. Verifies Fraud Agent exists in database ✅
  2. Verifies message signature with Fraud Agent's public key ✅
  3. Does NOT verify Fraud Agent's AgentCapabilityCredential ❌
  4. Calls Global Payments API
  5. Does NOT forward (last agent in chain)
  ↓
Global Payments API
  (external API - different authentication)
```

---

## What Should Happen in Production

### Complete Verification Flow

Each receiving agent should perform:

1. **Identity Verification** ✅ (Currently implemented)
   - Verify sender DID exists in database
   - Retrieve sender's public key

2. **Signature Verification** ✅ (Currently implemented)
   - Verify message signature with sender's public key
   - Ensure message not tampered with

3. **Certification Verification** ❌ (NOT currently implemented)
   - Query sender's AgentCapabilityCredential
   - Verify credential not expired
   - Verify credential not revoked
   - Verify issuer is trusted authority
   - Verify sender has required capabilities for this operation

4. **Authorization Verification** ❌ (NOT currently implemented)
   - For user-initiated actions: verify user's authorization VC
   - Check VC scope matches requested operation
   - Verify VC not expired or revoked

---

## Example: Complete Merchant Agent Verification

### Current Implementation
```python
@router.post("/agents/merchant/receive")
async def merchant_agent_receive(request: A2AMessageRequest):
    message = request.message
    
    # Verify sender exists
    sender = session.query(Agent).filter_by(did=message["from"]).first()
    if not sender:
        raise HTTPException(401, "Unknown sender")
    
    # Verify signature
    sender_public_key = KeyManager.load_public_key(sender.public_key)
    if not A2AMessaging.verify_message(message, sender_public_key):
        raise HTTPException(401, "Invalid signature")
    
    # Process message
    # ...
```

### Production Implementation (Should Be)
```python
@router.post("/agents/merchant/receive")
async def merchant_agent_receive(request: A2AMessageRequest):
    message = request.message
    
    # 1. Verify sender exists
    sender = session.query(Agent).filter_by(did=message["from"]).first()
    if not sender:
        raise HTTPException(401, "Unknown sender")
    
    # 2. Verify signature
    sender_public_key = KeyManager.load_public_key(sender.public_key)
    if not A2AMessaging.verify_message(message, sender_public_key):
        raise HTTPException(401, "Invalid signature")
    
    # 3. Verify sender certification (NEW)
    is_certified, error = AgentVerification.verify_agent_certified(
        agent_did=message["from"],
        required_capability="cart_creation"  # or whatever capability is needed
    )
    if not is_certified:
        raise HTTPException(403, f"Sender not certified: {error}")
    
    # 4. Verify user authorization (NEW)
    user_did = message["body"]["user_id"]
    vc = session.query(VerifiableCredential).filter_by(
        issuer_did=user_did,
        subject_did=message["from"],
        revoked=False
    ).first()
    if not vc:
        raise HTTPException(403, "User has not authorized this agent")
    
    # 5. Verify VC scope (NEW)
    is_valid, error = ScopeEnforcement.verify_payment_scope(
        vc=vc,
        amount=message["body"]["amount"],
        merchant_id=message["body"]["merchant_id"]
    )
    if not is_valid:
        raise HTTPException(403, f"VC scope violation: {error}")
    
    # Process message
    # ...
```

---

## Why Current Implementation is Acceptable for Demo

1. **Cryptographic Security**
   - Message signatures prevent tampering
   - Agent identity verified via database lookup
   - Private keys secured (encrypted in database)

2. **Controlled Environment**
   - All agents registered by system admin
   - No external/untrusted agents
   - Closed system with known participants

3. **VC Authorization**
   - User authorization checked by Shopping Agent
   - VC scope enforced (amount, merchant, expiry)
   - User's spending limits respected

4. **Audit Trail**
   - All mandates stored in database
   - All actions logged
   - Signatures preserved for verification

---

## Production Improvements Needed

### 1. Add Capability Verification
```python
# Each receiving agent should verify sender's capabilities
def verify_sender_capabilities(sender_did: str, required_capability: str):
    vc = get_agent_capability_credential(sender_did)
    if not vc:
        raise Exception("No capability credential")
    if required_capability not in vc.capabilities:
        raise Exception(f"Missing capability: {required_capability}")
    if vc.expired:
        raise Exception("Capability credential expired")
    if vc.revoked:
        raise Exception("Capability credential revoked")
```

### 2. Add Trust Registry Integration
```python
# Verify credential issuer is trusted
def verify_credential_issuer(vc: VerifiableCredential):
    trust_registry = TrustRegistry()
    is_trusted = trust_registry.is_trusted_issuer(
        issuer_did=vc.issuer_did,
        credential_type=vc.credential_type
    )
    if not is_trusted:
        raise Exception("Credential issuer not trusted")
```

### 3. Add Revocation Checking
```python
# Check if credential has been revoked
def check_revocation_status(vc: VerifiableCredential):
    revocation_list = get_revocation_list(vc.issuer_did)
    if vc.id in revocation_list:
        raise Exception("Credential has been revoked")
```

### 4. Add Authorization Context
```python
# Verify agent is authorized for this specific operation
def verify_operation_authorization(agent_did: str, operation: str, context: dict):
    # Check if agent has user authorization for this operation
    # Check if operation is within VC scope
    # Check if operation matches user's intent mandate
    pass
```

---

## Summary

### Current State
- ✅ Identity verification (agent exists)
- ✅ Signature verification (message authentic)
- ✅ User authorization (VC checked by Shopping Agent)
- ✅ Scope enforcement (amount, merchant, expiry)
- ❌ Capability verification (agent certification not checked by peers)
- ❌ Trust registry integration (issuer trust not verified)
- ❌ Revocation checking (only database flag, no distributed list)

### Security Model
- **Shopping Agent**: Self-verifies certification (defensive programming)
- **Peer Agents**: Verify identity + signature (cryptographic security)
- **User Authorization**: Verified once by Shopping Agent (VC-based delegation)

### Production Gaps
- Peer agents should verify sender's AgentCapabilityCredential
- Trust registry should validate credential issuers
- Revocation lists should be checked for all credentials
- Authorization context should be verified at each step

### Why It Works for Demo
- Closed system with trusted participants
- Strong cryptographic signatures
- User authorization enforced via VCs
- Audit trail maintained
- Acceptable for proof-of-concept

**The current implementation demonstrates the AP2 architecture and VC-based authorization model, but would need additional verification layers for production deployment.**
