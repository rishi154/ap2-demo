# Agent Marketplace Implementation

## Overview

Implemented user-initiated agent authorization flow, replacing automatic VC creation during user registration. Users now discover agents via marketplace and explicitly authorize them with custom spending limits.

## What Changed

### 1. **Removed Auto-VC Creation**
**File:** `app/routes/users.py`
- **Before:** Backend auto-created AgentAuthorizationCredential during user registration
- **After:** User registration only creates user account, NO VC
- **Impact:** Users must explicitly authorize agents before shopping

### 2. **Added Agent Marketplace**
**New File:** `app/routes/agent_marketplace.py`

**Endpoints:**
- `GET /api/v1/agents/marketplace` - List available shopping agents
- `GET /api/v1/agents/marketplace/{agent_did}` - Get agent details
- `POST /api/v1/agents/authorize-agent` - User authorizes agent with custom limits

### 3. **Updated Main Router**
**File:** `main.py`
- Registered `agent_marketplace` router

## New User Flow

### Before (Auto-Creation):
```
1. POST /api/v1/users/generate-keys
   → User registered
   → VC auto-created (max: $1000, merchant: merchant_demo_001)
   → User can immediately shop
```

### After (User-Initiated):
```
1. POST /api/v1/users/generate-keys
   → User registered (NO VC)

2. GET /api/v1/agents/marketplace
   → User browses available agents
   → Sees: name, DID, capabilities, certification

3. GET /api/v1/agents/marketplace/{agent_did}
   → User views detailed agent info
   → Sees: capabilities, security audit, software version

4. POST /api/v1/agents/authorize-agent
   → User authorizes agent with CUSTOM limits
   → User sets: max_amount, valid_until, allowed_merchants
   → User signs with private key
   → VC created and stored

5. POST /api/v1/multi-agent/a2a/process
   → User can now shop with authorized agent
```

## API Examples

### 1. List Available Agents
```bash
curl http://localhost:8000/api/v1/agents/marketplace
```

**Response:**
```json
{
  "agents": [
    {
      "did": "did:key:z6MkAgent456...",
      "name": "system_shopping_agent",
      "display_name": "System Shopping Agent",
      "type": "shopping",
      "capabilities": ["product_search", "cart_management", "payment_authorization"],
      "certified": true,
      "description": "AI-powered shopping agent with autonomous payment capabilities"
    }
  ],
  "total": 1
}
```

### 2. Get Agent Details
```bash
curl http://localhost:8000/api/v1/agents/marketplace/did:key:z6MkAgent456...
```

**Response:**
```json
{
  "did": "did:key:z6MkAgent456...",
  "name": "system_shopping_agent",
  "display_name": "System Shopping Agent",
  "type": "shopping",
  "capabilities": ["product_search", "cart_management", "payment_authorization"],
  "certified": true,
  "software_version": "1.0.0",
  "security_audit": "passed",
  "description": "AI-powered shopping agent with autonomous payment capabilities"
}
```

### 3. Authorize Agent
```bash
curl -X POST http://localhost:8000/api/v1/agents/authorize-agent \
  -H "Content-Type: application/json" \
  -d '{
    "user_did": "did:key:z6MkUser123...",
    "agent_did": "did:key:z6MkAgent456...",
    "max_amount": 1500.00,
    "valid_until": "2025-12-31T23:59:59Z",
    "allowed_merchants": ["merchant_demo_001"],
    "signature": "3045022100..."
  }'
```

**Response:**
```json
{
  "status": "authorized",
  "vc_id": "urn:uuid:vc-123...",
  "message": "Agent successfully authorized",
  "authorization": {
    "max_amount": 1500.00,
    "valid_until": "2025-12-31T23:59:59Z",
    "allowed_merchants": ["merchant_demo_001"]
  }
}
```

## Testing

### Run Test Script
```bash
python test_agent_marketplace.py
```

**Test Flow:**
1. Registers new user (no auto-VC)
2. Browses agent marketplace
3. Views agent details
4. Authorizes agent with custom limits ($1500)
5. Verifies authorization successful

## What Remains the Same

### ✅ No Changes to:
- **MerchantCredential** - Still auto-issued during merchant registration
- **AgentCapabilityCredential** - Still auto-issued during agent registration
- **Shopping Agent Workflow** - Same 7-step process
- **A2A Communication** - Same synchronous chain
- **Payment Processing** - Same Global Payments integration

### ✅ Only Changed:
- **AgentAuthorizationCredential** - From auto-creation to user-initiated

## Production Considerations

### Current Implementation (Demo):
- User's private key loaded from `test_keys.json`
- Backend signs VC on behalf of user
- ⚠️ **NOT production-ready** - Backend should never have user's private key

### Production Implementation:
- User's wallet app holds private key
- Wallet signs authorization locally
- Only signed VC sent to backend
- Backend verifies signature and stores VC

### Example Production Flow:
```
1. User opens wallet app (MetaMask, Apple Wallet)
2. Wallet queries: GET /api/v1/agents/marketplace
3. User selects agent in wallet UI
4. Wallet creates authorization data
5. Wallet signs with user's private key (never leaves device)
6. Wallet sends: POST /api/v1/agents/authorize-agent
7. Backend verifies signature and stores VC
```

## Security Improvements

### Before:
- ❌ Backend had user's private key
- ❌ Backend auto-created VC without user consent
- ❌ Fixed spending limits ($1000)
- ❌ Fixed merchant whitelist

### After:
- ✅ User controls authorization
- ✅ User sets custom spending limits
- ✅ User chooses allowed merchants
- ✅ User signs with their own key
- ⚠️ Demo still uses test_keys.json (production would use wallet)

## Migration Guide

### For Existing Users:
- Already have auto-created VCs
- VCs continue to work
- No action required

### For New Users:
- Must browse marketplace
- Must explicitly authorize agents
- Can set custom limits

### For Developers:
- Update test scripts to include authorization step
- Update documentation to reflect new flow
- Consider implementing wallet integration

## Future Enhancements

### Phase 1 (Current):
- ✅ Agent marketplace listing
- ✅ Agent details view
- ✅ User-initiated authorization

### Phase 2 (Future):
- [ ] Agent ratings and reviews
- [ ] Agent reputation scoring
- [ ] Multiple agent support (user authorizes multiple agents)
- [ ] VC revocation endpoint
- [ ] VC renewal endpoint

### Phase 3 (Advanced):
- [ ] Decentralized agent registry (blockchain)
- [ ] Federated discovery (query multiple platforms)
- [ ] Agent recommendation engine
- [ ] Social proof (friends' agent recommendations)
- [ ] Wallet app integration (MetaMask, WalletConnect)

## Summary

**Key Change:** Users now explicitly authorize agents via marketplace instead of automatic VC creation.

**Benefits:**
- User control over authorization
- Custom spending limits
- Merchant whitelisting
- Better security model
- Aligns with real-world wallet flows

**Trade-off:**
- Extra step for users (browse + authorize)
- More complex onboarding
- But more secure and user-centric
