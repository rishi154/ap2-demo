# Dynamic Trust Registry - Implementation

## What Changed

**Before**: Hardcoded mock authority DIDs in trust registry
**After**: Dynamic authority registration with real generated DIDs

## Why This Is Better

### More Realistic
- Authorities register themselves (like real-world)
- Each authority gets unique generated DID
- Trust registry is dynamic, not static
- Simulates distributed trust network

### How It Works

```python
# On startup
TrustRegistry.initialize_authorities()
  ↓
# Registers Business Registry Authority
authority = register_authority(
    "MerchantCredential",
    "Global Business Registry Authority"
)
  ↓
# Generates real keys and DID
private_key, public_key = generate_key_pair()
issuer_did = generate_did_from_public_key(public_key)  # Real DID!
  ↓
# Adds to trust registry
TRUSTED_AUTHORITIES["MerchantCredential"][issuer_did] = {...}
  ↓
# Caches keys for credential issuance
_authority_cache[issuer_did] = {private_key, public_key}
```

## Files Modified

1. **app/services/trust_registry.py**
   - Removed hardcoded mock DIDs
   - Added `register_authority()` - registers authority with real DID
   - Added `initialize_authorities()` - registers default authorities on startup
   - Added `get_authority_for_credential_type()` - gets registered authority
   - Added `_authority_cache` - stores authority keys

2. **app/services/entity_vc_service.py**
   - Updated to use `get_authority_for_credential_type()`
   - No longer uses hardcoded DIDs

3. **app/startup/database_init.py**
   - Calls `TrustRegistry.initialize_authorities()` on startup

## Startup Flow

```
1. Database initialized
2. Trust registry initialized
   - Business Registry Authority registered (real DID generated)
   - Agent Certification Authority registered (real DID generated)
   - Financial Regulator registered (real DID generated)
3. System agents created
4. Agent credentials issued using registered authorities
5. Credentials verified against trust registry ✓
```

## Example

```python
# Authority registration (happens once on startup)
authority = TrustRegistry.register_authority(
    credential_type="AgentCapabilityCredential",
    authority_name="AI Agent Certification Authority",
    authority_type="industry"
)
# Returns: {
#   "issuer_did": "did:key:z6Mk...",  ← Real generated DID
#   "private_key": <key>,
#   "public_key": <key>,
#   "name": "AI Agent Certification Authority"
# }

# Later, when issuing credential
authority = TrustRegistry.get_authority_for_credential_type("AgentCapabilityCredential")
vc = issue_credential(
    issuer_did=authority["issuer_did"],  ← Uses registered DID
    issuer_private_key=authority["private_key"]
)

# Verification
is_trusted = TrustRegistry.is_trusted_issuer(
    "AgentCapabilityCredential",
    vc["issuer"]  ← Matches registered DID ✓
)
```

## Benefits

1. **Realistic**: Simulates how real trust registries work
2. **Dynamic**: Authorities can be added/removed at runtime
3. **Unique**: Each authority gets unique DID (not hardcoded)
4. **Flexible**: Easy to add new authority types
5. **Testable**: Can register test authorities for different scenarios

## Production Path

In production, this would become:
- Distributed ledger (blockchain) for trust registry
- Authorities register via governance process
- Multi-signature approval for new authorities
- Revocation mechanisms
- Authority rotation/renewal

Current implementation provides foundation for production system!
