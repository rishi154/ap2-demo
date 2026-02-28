# Microsoft Entra Verified ID Integration Guide

## Overview

This guide shows how to upgrade AP2 to use **Microsoft Entra Verified ID** for DID and VC management instead of local `did:key` implementation.

## Benefits of Entra Verified ID

✅ **Enterprise-grade** - Microsoft-managed infrastructure
✅ **Standards-compliant** - W3C DID/VC standards
✅ **Scalable** - Cloud-based, no local key management
✅ **Interoperable** - Works with other Entra services
✅ **Auditable** - Built-in compliance and logging
✅ **Revocation** - Centralized credential revocation

---

## Setup Steps

### 0. Prerequisites

**Before you start, ensure you have:**

✅ **Azure AD Premium P2** or **Microsoft Entra ID P2** license (or start free trial)
✅ **Global Administrator** role in your tenant
✅ **Supported region** (available in most countries)

**Don't have these?** See `VERIFIED_ID_TROUBLESHOOTING.md` for solutions.

**Alternative:** Use local DID/VC implementation (set `DID_PROVIDER=local` in `.env`)

---

### 1. Azure Portal Setup

#### A. Enable Verified ID in Microsoft Entra

1. Go to **Azure Portal** → **Microsoft Entra ID** (formerly Azure AD)
2. Navigate to **Verified ID** (under Security)
3. Click **Get Started**
4. Complete the setup wizard:
   - Choose DID method: **did:web** (recommended) or **did:ion**
   - Configure domain (for did:web)
   - Create issuer and verifier DIDs

#### B. Register Application

1. Go to **App Registrations** → **New Registration**
2. Name: `AP2 Payment Processor`
3. Supported account types: **Single tenant**
4. Click **Register**

5. Note down:
   - **Application (client) ID**
   - **Directory (tenant) ID**

6. Create client secret:
   - Go to **Certificates & secrets**
   - Click **New client secret**
   - Description: `AP2 Backend`
   - Expiry: 24 months
   - Copy the **Value** (client secret)

#### C. Grant API Permissions

1. Go to **API permissions**
2. Click **Add a permission**
3. Select **APIs my organization uses**
4. Search for: `Verifiable Credentials Service Request`
5. Select **Application permissions**:
   - `VerifiableCredential.Create.All`
   - `VerifiableCredential.Verify.All`
6. Click **Grant admin consent**

#### D. Create Credential Contracts

1. Go back to **Verified ID** → **Credentials**
2. Click **Add credential**

**AgentCapabilityCredential:**
```json
{
  "display": {
    "card": {
      "title": "Agent Capability",
      "description": "Authorizes agent to perform payment operations"
    }
  },
  "rules": {
    "attestations": {
      "idTokens": [{
        "mapping": {
          "agentType": { "claim": "agentType" },
          "capabilities": { "claim": "capabilities" }
        }
      }]
    }
  }
}
```

**PaymentAuthorizationCredential:**
```json
{
  "display": {
    "card": {
      "title": "Payment Authorization",
      "description": "Authorizes agent to make payments on user's behalf"
    }
  },
  "rules": {
    "attestations": {
      "idTokens": [{
        "mapping": {
          "authorizedAgent": { "claim": "authorizedAgent" },
          "maxAmount": { "claim": "maxAmount" },
          "allowedMerchants": { "claim": "allowedMerchants" }
        }
      }]
    }
  }
}
```

---

### 2. Configure AP2

#### A. Update .env file

Copy `.env.entra` to `.env`:

```bash
cp .env.entra .env
```

Edit `.env`:

```bash
# Identity Provider
DID_PROVIDER=entra
VC_PROVIDER=entra

# Microsoft Entra Verified ID
ENTRA_TENANT_ID=12345678-1234-1234-1234-123456789abc
ENTRA_CLIENT_ID=87654321-4321-4321-4321-cba987654321
ENTRA_CLIENT_SECRET=your-secret-value-here

# DIDs from Azure Portal
ENTRA_ISSUER_DID=did:web:yourtenant.verifiedid.did.msidentity.com
ENTRA_VERIFIER_DID=did:web:yourtenant.verifiedid.did.msidentity.com

# Your API endpoint
ENTRA_API_ENDPOINT=https://your-api.azurewebsites.net
```

#### B. Install Dependencies

```bash
pip install -r requirements.txt
```

---

### 3. Code Changes

The system now uses **unified interface** that switches between local and Entra:

#### Before (Local DID):
```python
from app.did_utils import DIDManager

did_manager = DIDManager()
did = did_manager.generate_did_from_public_key(public_key)
```

#### After (Unified):
```python
from app.unified_identity import get_did_manager

did_manager = get_did_manager()  # Auto-detects provider from config
result = await did_manager.create_did("user", "alice_123")
did = result["did"]
```

#### Before (Local VC):
```python
from app.models import VerifiableCredential

vc = VerifiableCredential(...)
db.add(vc)
```

#### After (Unified):
```python
from app.unified_identity import get_vc_service

vc_service = get_vc_service()  # Auto-detects provider
result = await vc_service.issue_agent_capability_credential(
    agent_did="did:web:...",
    agent_type="shopping",
    capabilities=["payment_authorization"]
)
```

---

### 4. Update Existing Routes

#### Example: User Registration

**File:** `app/routes/users.py`

```python
from app.unified_identity import get_did_manager, get_vc_service

@router.post("/register")
async def register_user(user_id: str):
    # Generate keys (still needed for signing)
    private_key, public_key = KeyManager.generate_key_pair()
    
    # Create DID (Entra or local)
    did_manager = get_did_manager()
    result = await did_manager.create_did("user", user_id, public_key)
    
    # Store in database
    user = User(
        did=result["did"],
        user_id=user_id,
        public_key=KeyManager.serialize_public_key(public_key),
        did_document=result["did_document"]
    )
    db.add(user)
    db.commit()
    
    return {"did": result["did"], "method": result["method"]}
```

#### Example: Issue VC to Agent

```python
from app.unified_identity import get_vc_service

@router.post("/agents/{agent_id}/authorize")
async def authorize_agent(agent_id: str, capabilities: List[str]):
    agent = db.query(Agent).filter_by(agent_id=agent_id).first()
    
    # Issue credential (Entra or local)
    vc_service = get_vc_service()
    result = await vc_service.issue_agent_capability_credential(
        agent_did=agent.did,
        agent_type=agent.agent_type,
        capabilities=capabilities
    )
    
    return result
```

---

### 5. Testing

#### A. Test with Local Provider (Default)

```bash
# .env
DID_PROVIDER=local
VC_PROVIDER=local

python main.py
```

#### B. Test with Entra Provider

```bash
# .env
DID_PROVIDER=entra
VC_PROVIDER=entra

python main.py
```

#### C. Verify DID Creation

```bash
curl -X POST http://localhost:8000/api/v1/users/register \
  -H "Content-Type: application/json" \
  -d '{"user_id": "alice_test"}'
```

**Local response:**
```json
{
  "did": "did:key:z6MkshoppingABC...",
  "method": "did:key"
}
```

**Entra response:**
```json
{
  "did": "did:web:yourtenant.verifiedid.did.msidentity.com:user:alice_test",
  "method": "did:web"
}
```

---

## Architecture Changes

### DID Methods

| Provider | Method | Format | Resolution |
|----------|--------|--------|------------|
| Local | `did:key` | `did:key:z6Mk...` | Self-resolving |
| Entra | `did:web` | `did:web:domain:path` | HTTPS lookup |
| Entra | `did:ion` | `did:ion:EiD...` | ION network |

### VC Issuance Flow

**Local:**
```
User → API → Database → VC stored locally
```

**Entra:**
```
User → API → Entra API → VC issued via Entra
                ↓
         Callback to API
                ↓
         Store reference in DB
```

### VC Verification Flow

**Local:**
```
Verifier → Database → Check expiry/revocation
```

**Entra:**
```
Verifier → Entra API → Presentation request
                ↓
         User presents VC
                ↓
         Callback with result
```

---

## Migration Strategy

### Phase 1: Dual Mode (Recommended)

Run both providers simultaneously:

```python
# Support both local and Entra DIDs
if did.startswith("did:key:"):
    # Use local verification
    from app.did_utils import resolve_did_to_public_key
    public_key = resolve_did_to_public_key(did)
elif did.startswith("did:web:"):
    # Use Entra verification
    did_manager = get_did_manager("entra")
    public_key = await did_manager.get_public_key(did)
```

### Phase 2: Migrate Existing DIDs

```python
# Migration script
from app.unified_identity import get_did_manager

async def migrate_user_dids():
    entra_manager = get_did_manager("entra")
    
    users = db.query(User).all()
    for user in users:
        if user.did.startswith("did:key:"):
            # Create new Entra DID
            result = await entra_manager.create_did("user", user.user_id)
            
            # Update user record
            user.did = result["did"]
            user.did_document = result["did_document"]
            db.commit()
```

### Phase 3: Entra Only

```bash
# .env
DID_PROVIDER=entra
VC_PROVIDER=entra
```

---

## Production Considerations

### Security

✅ **Store client secret securely** - Use Azure Key Vault
✅ **Rotate secrets regularly** - Set expiry reminders
✅ **Use managed identities** - For Azure-hosted apps
✅ **Enable audit logging** - Track all VC operations

### Scalability

✅ **Cache access tokens** - Reduce auth calls
✅ **Batch operations** - Issue multiple VCs together
✅ **Use async calls** - Non-blocking Entra API calls
✅ **Handle rate limits** - Implement retry logic

### Monitoring

✅ **Track issuance success rate**
✅ **Monitor verification latency**
✅ **Alert on credential revocations**
✅ **Log all DID resolutions**

---

## Cost Estimation

Microsoft Entra Verified ID pricing (as of 2024):

- **Free tier**: 25 verifications/month
- **Standard**: $0.50 per verification
- **Premium**: Volume discounts available

For AP2 with 10,000 transactions/month:
- Verifications: 10,000 × $0.50 = $5,000/month
- Consider: Caching, batch operations to reduce costs

---

## Troubleshooting

### Issue: "Invalid client secret"

**Solution:** Regenerate secret in Azure Portal, update `.env`

### Issue: "DID not found"

**Solution:** Verify DID format matches Azure Portal configuration

### Issue: "Insufficient permissions"

**Solution:** Grant admin consent for API permissions

### Issue: "Callback not received"

**Solution:** Ensure `ENTRA_API_ENDPOINT` is publicly accessible

---

## Next Steps

1. ✅ Complete Azure Portal setup
2. ✅ Configure `.env` with Entra credentials
3. ✅ Test with `DID_PROVIDER=entra`
4. ✅ Migrate existing users (optional)
5. ✅ Deploy to production

---

## Support

- **Microsoft Learn**: https://learn.microsoft.com/entra/verified-id/
- **API Reference**: https://learn.microsoft.com/entra/verified-id/verifiable-credentials-configure-issuer
- **Samples**: https://github.com/Azure-Samples/active-directory-verifiable-credentials

## Note on Naming

**Azure Active Directory (Azure AD)** was rebranded to **Microsoft Entra ID** in 2023. The service is the same, just with updated branding. In the Azure Portal, you'll see "Microsoft Entra ID" instead of "Azure Active Directory".
