# Agent Marketplace Frontend

## Overview

User-friendly interface for discovering and authorizing AI agents. Replaces automatic VC creation with user-initiated authorization.

## Features

- **Browse Agents** - View all available shopping agents
- **Agent Details** - See capabilities, certification status, security audit info
- **Custom Authorization** - Set your own spending limits and merchant whitelist
- **Visual Workflow** - Clear step-by-step authorization process

## How to Use

### 1. Access the Marketplace
```
http://localhost:8000/agent_marketplace.html
```

### 2. Load Your User Account
- Click "Load User" button
- Your DID will be loaded from localStorage (from previous registration)
- If no user found, click "Register New User" to go to registration page

### 3. Browse Available Agents
- View agent cards showing:
  - Agent name and DID
  - Capabilities (product_search, cart_management, payment_authorization)
  - Certification status
  - Description

### 4. Authorize an Agent
- Click "Authorize Agent" on any agent card
- Set your preferences:
  - **Spending Limit**: Maximum amount agent can spend (default: $1500)
  - **Valid Until**: Expiration date for authorization (default: 1 year)
  - **Allowed Merchants**: Which merchants agent can purchase from
- Click "Authorize & Sign"
- Your private key signs the authorization (stored in localStorage)
- VC is created and stored in backend

### 5. Start Shopping
- After authorization, you'll be redirected to the shopping page
- Use the AI Agent tab to start shopping
- Agent will use your custom authorization limits

## User Flow

```
1. User registers (index.html)
   → DID and keys stored in localStorage

2. User visits marketplace (agent_marketplace.html)
   → Loads user from localStorage
   → Browses available agents

3. User authorizes agent
   → Sets custom limits
   → Signs with private key
   → VC created

4. User shops (index.html - AI Agent tab)
   → Agent uses authorized limits
   → Respects merchant whitelist
```

## Technical Details

### LocalStorage Keys
- `userDid` - User's DID
- `privateKey` - User's private key (PEM format)

### API Endpoints Used
- `GET /api/v1/agents/marketplace` - List agents
- `GET /api/v1/agents/marketplace/{agent_did}` - Agent details
- `POST /api/v1/agents/authorize-agent` - Authorize agent

### Signature Process
Currently uses simplified SHA-256 hash for demo. In production, would use:
- Web Crypto API for ECDSA signing
- Or library like `elliptic` for proper cryptographic signatures
- Private key never sent to server

## Differences from Auto-Creation

### Before (Auto-Creation):
- User registers → VC auto-created
- Fixed limits ($1000, merchant_demo_001)
- No user choice

### After (Marketplace):
- User registers → NO VC
- User browses marketplace
- User sets custom limits
- User explicitly authorizes

## Security Notes

### Demo Implementation:
- ⚠️ Private key stored in localStorage (NOT production-safe)
- ⚠️ Simplified signature (should use proper ECDSA)
- ⚠️ Backend has access to test_keys.json

### Production Implementation:
- ✅ Use Web Crypto API or hardware wallet
- ✅ Private key never leaves user's device
- ✅ Proper ECDSA P-256 signatures
- ✅ Backend only receives signed VC

## Styling

Uses same `styles.css` as main application for consistency:
- Agent cards with hover effects
- Modal dialog for authorization
- Responsive grid layout
- Alert notifications

## Future Enhancements

- [ ] Agent ratings and reviews
- [ ] Search and filter agents
- [ ] Multiple agent authorization
- [ ] VC revocation interface
- [ ] Authorization history
- [ ] Spending analytics
