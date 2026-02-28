# Quick Start: Switch to Microsoft Entra Verified ID

## 1. Install Dependencies

```bash
pip install msal httpx
```

## 2. Azure Portal Setup (5 minutes)

1. **Enable Verified ID**: Microsoft Entra ID → Verified ID → Get Started
2. **Register App**: App Registrations → New → Copy Client ID, Tenant ID
3. **Create Secret**: Certificates & secrets → New → Copy secret value
4. **Grant Permissions**: API permissions → Verifiable Credentials Service → Grant consent
5. **Copy DIDs**: Verified ID → Overview → Copy Issuer DID and Verifier DID

## 3. Configure Environment

```bash
# .env
DID_PROVIDER=entra
VC_PROVIDER=entra

ENTRA_TENANT_ID=your-tenant-id
ENTRA_CLIENT_ID=your-client-id
ENTRA_CLIENT_SECRET=your-secret
ENTRA_ISSUER_DID=did:web:yourtenant.verifiedid.did.msidentity.com
ENTRA_VERIFIER_DID=did:web:yourtenant.verifiedid.did.msidentity.com
ENTRA_API_ENDPOINT=https://your-api.com
```

## 4. Run

```bash
python main.py
```

## 5. Test

```bash
# Register user with Entra DID
curl -X POST http://localhost:8000/api/v1/users/register \
  -H "Content-Type: application/json" \
  -d '{"user_id": "alice"}'

# Response will show did:web instead of did:key
```

## Switch Back to Local

```bash
# .env
DID_PROVIDER=local
VC_PROVIDER=local
```

## Code Changes Required

**None!** The unified interface handles both providers automatically.

## Files Added

- `app/entra_did_manager.py` - Entra DID management
- `app/entra_vc_service.py` - Entra VC issuance/verification
- `app/unified_identity.py` - Provider-agnostic interface
- `ENTRA_INTEGRATION_GUIDE.md` - Full documentation

## Files Modified

- `app/config.py` - Added Entra settings
- `requirements.txt` - Added msal library

## Migration Path

**Option 1: Immediate switch**
```bash
DID_PROVIDER=entra
VC_PROVIDER=entra
```

**Option 2: Gradual migration**
```python
# Support both providers
did_manager_local = get_did_manager("local")
did_manager_entra = get_did_manager("entra")
```

**Option 3: Hybrid (new users on Entra, existing on local)**
```python
if user.did.startswith("did:key:"):
    manager = get_did_manager("local")
else:
    manager = get_did_manager("entra")
```
