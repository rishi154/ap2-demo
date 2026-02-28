# Azure AD vs Microsoft Entra ID - Clarification

## What Happened?

In **July 2023**, Microsoft rebranded **Azure Active Directory (Azure AD)** to **Microsoft Entra ID**.

## Key Points

✅ **Same Service** - The underlying technology and APIs remain the same
✅ **New Name** - "Microsoft Entra ID" replaces "Azure Active Directory"
✅ **Azure Portal** - Now shows "Microsoft Entra ID" in the navigation
✅ **Documentation** - Microsoft is updating docs to use new terminology
✅ **APIs** - Endpoints still use `login.microsoftonline.com` (no breaking changes)

## What Changed?

### In Azure Portal

**Before (2023):**
```
Azure Portal → Azure Active Directory → Verified ID
```

**Now (2024):**
```
Azure Portal → Microsoft Entra ID → Verified ID
```

### In Documentation

**Old URLs:**
- `https://learn.microsoft.com/azure/active-directory/...`

**New URLs:**
- `https://learn.microsoft.com/entra/...`

### Product Names

| Old Name | New Name |
|----------|----------|
| Azure Active Directory | Microsoft Entra ID |
| Azure AD B2C | Microsoft Entra External ID |
| Azure AD Verifiable Credentials | Microsoft Entra Verified ID |
| Azure AD Conditional Access | Microsoft Entra Conditional Access |

## What Didn't Change?

✅ **API Endpoints** - Still `login.microsoftonline.com`
✅ **Tenant IDs** - Same tenant IDs
✅ **Client IDs** - Same application IDs
✅ **Authentication** - Same OAuth 2.0 / OpenID Connect
✅ **Pricing** - Same pricing structure
✅ **Features** - All features remain the same

## For AP2 Integration

### What You'll See in Azure Portal

1. Navigate to **Microsoft Entra ID** (not "Azure Active Directory")
2. Look for **Verified ID** under Security section
3. Everything else works exactly as documented

### Code Impact

**None!** The code uses:
- OAuth 2.0 endpoints (unchanged)
- REST APIs (unchanged)
- Same authentication flow

### Configuration

```bash
# These haven't changed
ENTRA_TENANT_ID=your-tenant-id
ENTRA_CLIENT_ID=your-client-id
ENTRA_CLIENT_SECRET=your-secret

# API endpoints are the same
https://login.microsoftonline.com/{tenant}/oauth2/v2.0/token
https://verifiedid.did.msidentity.com/v1.0/{tenant}/...
```

## Why the Rebrand?

Microsoft created **Microsoft Entra** as a family of identity products:

- **Microsoft Entra ID** - Core identity (formerly Azure AD)
- **Microsoft Entra Verified ID** - Verifiable credentials (formerly Azure AD VC)
- **Microsoft Entra Permissions Management** - Cloud permissions
- **Microsoft Entra Workload ID** - App/service identities

## Updated Navigation Path

### To Enable Verified ID:

1. **Azure Portal** (portal.azure.com)
2. Search for **"Microsoft Entra ID"** or **"Entra"**
3. Click **Microsoft Entra ID** in results
4. Left menu → **Security** section
5. Click **Verified ID**
6. Click **Get Started**

### Alternative Path:

1. **Azure Portal**
2. Search directly for **"Verified ID"**
3. Click **Verified ID** in results
4. Click **Get Started**

## Screenshots Location

If you see "Azure Active Directory" in older screenshots or documentation, just look for "Microsoft Entra ID" in your portal - it's the same thing.

## Summary

- ✅ **Azure AD** = **Microsoft Entra ID** (same service, new name)
- ✅ Portal shows "Microsoft Entra ID" now
- ✅ All APIs, endpoints, and code remain unchanged
- ✅ Documentation being updated to new terminology
- ✅ No action required for existing integrations

## References

- **Official Announcement**: https://www.microsoft.com/security/blog/2023/07/11/microsoft-entra-new-identity-solutions/
- **Migration Guide**: https://learn.microsoft.com/entra/fundamentals/new-name
- **Verified ID Docs**: https://learn.microsoft.com/entra/verified-id/
