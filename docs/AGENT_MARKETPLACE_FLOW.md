# Agent Marketplace Flow Documentation

## Overview

The Agent Marketplace is a user-initiated flow where users discover and authorize AI agents to act on their behalf. This replaces the previous auto-VC creation during user registration.

## Key Changes from Previous Version

### Before (Auto-VC Creation)
- User registers → VC automatically created
- Fixed limits: $1000, 1 year, merchant_demo_001
- No user choice in authorization

### After (Agent Marketplace)
- User registers → NO VC created
- User visits marketplace → Browses agents
- User authorizes agent → VC created with custom limits
- User controls: spending limit, expiration, allowed merchants

## Flow Diagram

```
User Registration
       ↓
   Get DID + Keys
       ↓
   (NO VC created)
       ↓
Visit Agent Marketplace
       ↓
Browse Available Agents
       ↓
Select Agent
       ↓
Set Authorization Limits
  - Max Amount: $1500
  - Valid Until: 2026-12-31
  - Allowed Merchants: [...]
       ↓
Click "Authorize Agent"
       ↓
Frontend Signs Request
  (ECDSA P-256)
       ↓
Backend Creates VC
  - Issuer: User DID
  - Subject: Agent DID
  - Scope: User-defined limits
       ↓
VC Stored in Database
       ↓
Agent Authorized ✓
       ↓
Ready for Shopping
```

## API Endpoints

### 1. List Available Agents
```
GET /api/v1/agents/marketplace

Response:
{
  "agents": [
    {
      "did": "did:key:z6Mk...",
      "name": "system_shopping_agent",
      "display_name": "System Shopping Agent",
      "type": "shopping",
      "capabilities": ["product_search", "cart_management", "payment_authorization"],
      "certified": true,
      "description": "AI-powered shopping agent..."
    }
  ],
  "total": 1
}
```

### 2. Get Agent Details
```
GET /api/v1/agents/marketplace/{agent_did}

Response:
{
  "did": "did:key:z6Mk...",
  "name": "system_shopping_agent",
  "capabilities": [...],
  "certified": true,
  "software_version": "1.0.0",
  "security_audit": "passed"
}
```

### 3. Authorize Agent
```
POST /api/v1/agents/authorize-agent

Request:
{
  "user_did": "did:key:z6MkUser...",
  "agent_did": "did:key:z6MkAgent...",
  "max_amount": 1500.0,
  "valid_until": "2026-12-31T23:59:59Z",
  "allowed_merchants": ["merchant_demo_001"],
  "signature": "3045022100..." (optional for demo)
}

Response:
{
  "status": "authorized",
  "vc_id": "urn:uuid:vc-123...",
  "message": "Agent successfully authorized",
  "authorization": {
    "max_amount": 1500,
    "valid_until": "2026-12-31T23:59:59Z",
    "allowed_merchants": ["merchant_demo_001"]
  }
}
```

## Frontend Implementation

### File: `agent_marketplace.html`

**Key Features:**
- Loads user from localStorage
- Displays agent cards with capabilities
- Modal for setting authorization limits
- Signs authorization request with user's private key
- Handles authorization response

**User Experience:**
1. Page loads → Reads userKeys from localStorage
2. Verifies user exists in database
3. Displays available agents with certification status
4. User clicks "Authorize Agent" → Modal opens
5. User sets spending limit, expiration, merchants
6. User clicks "Authorize & Sign" → Frontend signs request
7. Backend creates VC → Success message
8. User redirected to shopping page

## Security Notes

### Signature Verification
- **Current:** Disabled for demo (VC signing provides security)
- **Production:** Wallet app would sign authorization locally
- **Why disabled:** Browser Web Crypto vs Python cryptography mismatch

### Private Key Handling
- **Demo:** Private key in localStorage + test_keys.json
- **Production:** Private key never leaves wallet app
- **Backend:** Loads private key from test_keys.json to sign VC

### VC Security
- VC itself is signed by user's private key
- VC proves user authorized agent
- VC has scope limits (amount, merchants, expiration)
- VC can be revoked (auto-revoked when re-authorizing)

## Database Changes

### Before Authorization
```sql
SELECT * FROM verifiable_credentials 
WHERE issuer_did = 'user_did' 
AND subject_did = 'agent_did';
-- Result: Empty (no VC)
```

### After Authorization
```sql
SELECT * FROM verifiable_credentials 
WHERE issuer_did = 'user_did' 
AND subject_did = 'agent_did';
-- Result: PaymentAuthorizationCredential with user-defined limits
```

## Re-Authorization

When user authorizes an already-authorized agent:
1. Backend finds existing VC
2. Backend sets `revoked = True` on old VC
3. Backend creates new VC with new limits
4. Old authorization no longer valid
5. New authorization takes effect immediately

## Error Handling

### User Not Found
```json
{
  "detail": "User not found"
}
```

### Agent Not Found
```json
{
  "detail": "Agent not found"
}
```

### Already Authorized
- Automatically revokes old authorization
- Creates new authorization with updated limits
- No error thrown

## Integration with Shopping Flow

1. User authorizes agent via marketplace
2. VC stored in database
3. User initiates shopping
4. Shopping agent queries for VC
5. If VC found → Proceed with transaction
6. If VC not found → Error: "User must authorize agent via Agent Marketplace"

## Benefits of Marketplace Approach

1. **User Control:** User decides which agents to authorize
2. **Custom Limits:** User sets own spending limits
3. **Transparency:** User sees agent capabilities before authorizing
4. **Flexibility:** User can re-authorize with different limits
5. **Security:** User explicitly grants permission (not automatic)
