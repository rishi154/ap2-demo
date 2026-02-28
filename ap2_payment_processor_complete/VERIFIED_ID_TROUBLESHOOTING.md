# Troubleshooting: "Verified ID" Not Visible in Microsoft Entra

## Why You Don't See "Verified ID"

Microsoft Entra Verified ID requires:

1. ✅ **Azure AD Premium P2** or **Microsoft Entra ID P2** license
2. ✅ **Global Administrator** role
3. ✅ **Supported region** (not available in all countries)
4. ✅ **Preview features enabled** (if in preview)

---

## Quick Checks

### 1. Check Your License

**Path:** Azure Portal → Microsoft Entra ID → Licenses → All products

**Required:** One of these:
- Azure AD Premium P2
- Microsoft Entra ID P2
- Microsoft 365 E5
- Enterprise Mobility + Security E5

**If you don't have it:**
- Start a **free trial** (30 days)
- Or purchase a license

### 2. Check Your Role

**Path:** Azure Portal → Microsoft Entra ID → Roles and administrators

**Required:** Global Administrator

**If you're not:**
- Ask your admin to grant you Global Administrator role
- Or ask them to enable Verified ID for you

### 3. Check Region Availability

Verified ID is available in most regions but not all.

**Supported regions:**
- United States
- Europe
- Asia Pacific
- Most other major regions

**Not yet available:**
- Some government clouds
- Some specific countries (check Microsoft docs)

---

## How to Enable Verified ID

### Option 1: Direct Link (Fastest)

1. Go directly to: https://portal.azure.com/#view/Microsoft_AAD_DecentralizedIdentity/InitialMenuBlade
2. If you see "Get Started", click it
3. If you see "Access Denied", you need licensing or permissions

### Option 2: Search in Portal

1. Azure Portal → Search bar at top
2. Type: **"Verified ID"**
3. Click **Verified ID** in results
4. If not found, you need licensing

### Option 3: Through Microsoft Entra ID

1. Azure Portal → **Microsoft Entra ID**
2. Left menu → **Security** section
3. Look for **Verified ID**
4. If not visible, expand "Show more" or check licensing

### Option 4: Through Identity Governance

1. Azure Portal → **Microsoft Entra ID**
2. Left menu → **Identity Governance**
3. Look for **Verified ID**

---

## If Still Not Visible

### Enable Preview Features

Some tenants need to enable preview features:

1. Azure Portal → **Microsoft Entra ID**
2. Left menu → **Properties**
3. Scroll to **Access management for Azure resources**
4. Enable preview features if available

### Start Free Trial

If you don't have Premium P2:

**Option A: M365 Admin Center (Recommended)**

1. Go to **M365 Admin Center**: https://admin.microsoft.com
2. Left menu → **Billing** → **Purchase services**
3. Search for **"Azure Active Directory Premium P2"** or **"Microsoft Entra ID P2"**
4. Click **Details** → **Start free trial** (30 days)
5. Complete the trial signup
6. Go to **Users** → **Active users** → Select your user
7. Click **Licenses and apps** → Check **Azure AD Premium P2**
8. Click **Save changes**
9. Wait 5-10 minutes for provisioning
10. Go back to Azure Portal and look for Verified ID

**Option B: Azure Portal (Limited)**

1. Azure Portal → **Microsoft Entra ID** → **Overview**
2. Look for banner: **"Try Azure AD Premium"**
3. Click **Try** if available
4. Note: This may redirect you to M365 Admin Center

**Option C: Direct Trial Link**

1. Go to: https://signup.microsoft.com/get-started/signup?products=c4c4eea0-3d4f-4c8e-8c8e-5c6e8c8e8c8e
2. Sign in with your Azure account
3. Complete trial activation

---

## Alternative: Use Microsoft Entra Verified ID Service (Preview)

If the portal option isn't available, you can use the **Request Service API** directly:

### 1. Register App (No Verified ID UI needed)

1. Azure Portal → **App Registrations** → **New registration**
2. Name: `AP2 Payment Processor`
3. Click **Register**
4. Note: **Application (client) ID** and **Directory (tenant) ID**

### 2. Create Client Secret

1. Go to **Certificates & secrets**
2. Click **New client secret**
3. Copy the **Value**

### 3. Grant Permissions

1. Go to **API permissions**
2. Click **Add a permission**
3. Select **Microsoft Graph**
4. Select **Application permissions**
5. Add: `VerifiableCredential.Create.All`
6. Click **Grant admin consent**

### 4. Use Request Service API Directly

You can now use the Verified ID Request Service API without the portal UI:

```bash
# Get access token
curl -X POST https://login.microsoftonline.com/{tenant}/oauth2/v2.0/token \
  -d "client_id={client_id}" \
  -d "client_secret={client_secret}" \
  -d "scope=3db474b9-6a0c-4840-96ac-1fceb342124f/.default" \
  -d "grant_type=client_credentials"

# Use API directly
curl -X POST https://verifiedid.did.msidentity.com/v1.0/{tenant}/verifiableCredentials/createIssuanceRequest \
  -H "Authorization: Bearer {access_token}" \
  -H "Content-Type: application/json" \
  -d '{...}'
```

---

## Workaround: Use Local DID/VC (Recommended for Now)

If you can't access Entra Verified ID, **use the local implementation**:

```bash
# .env
DID_PROVIDER=local
VC_PROVIDER=local
```

**Benefits:**
- ✅ No Azure licensing required
- ✅ No permissions needed
- ✅ Works immediately
- ✅ Same functionality for development
- ✅ Can migrate to Entra later

**The code already supports both!** Just keep using local mode until you have Entra access.

---

## Check Service Status

Verify Entra Verified ID is available in your tenant:

```bash
# PowerShell
Connect-AzureAD
Get-AzureADServicePrincipal -Filter "DisplayName eq 'Verifiable Credentials Service'"
```

If this returns nothing, the service isn't enabled in your tenant.

---

## Contact Microsoft Support

If you have Premium P2 and still don't see it:

1. Azure Portal → **Help + support**
2. Click **New support request**
3. Issue type: **Technical**
4. Service: **Azure Active Directory**
5. Problem type: **Verifiable Credentials**
6. Describe: "Cannot see Verified ID option in portal"

---

## Summary: What to Do Now

### Immediate Solution (Recommended)
```bash
# Use local implementation - works perfectly for development
DID_PROVIDER=local
VC_PROVIDER=local
```

### If You Need Entra Verified ID

**Check:**
1. Do you have Azure AD Premium P2? → Start free trial
2. Are you Global Admin? → Ask admin for access
3. Is it available in your region? → Check Microsoft docs

**Then:**
1. Try direct link: https://portal.azure.com/#view/Microsoft_AAD_DecentralizedIdentity/InitialMenuBlade
2. Or use Request Service API directly (see above)

### Long-term

Once you have access:
1. Enable Verified ID in portal
2. Create credential contracts
3. Update `.env` to use `DID_PROVIDER=entra`
4. Migrate from local to Entra

---

## Resources

- **Licensing**: https://learn.microsoft.com/entra/verified-id/verifiable-credentials-faq#licensing
- **Prerequisites**: https://learn.microsoft.com/entra/verified-id/verifiable-credentials-configure-tenant
- **Free Trial**: https://azure.microsoft.com/pricing/details/active-directory/
- **Request Service API**: https://learn.microsoft.com/entra/verified-id/get-started-request-api
