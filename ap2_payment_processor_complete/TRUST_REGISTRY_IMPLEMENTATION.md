# Trust Registry & Entity VC Implementation

## Overview
Implemented complete trust registry system and entity-specific Verifiable Credentials for merchants, agents, and payment processors.

## What Was Implemented

### 1. Trust Registry Service (`app/services/trust_registry.py`)
- Validates VC issuers against trusted authorities
- Maintains registry of trusted issuers per credential type
- Mock authorities simulating real-world entities:
  - **Business Registry Authority** - issues MerchantCredentials
  - **Agent Certification Authority** - issues AgentCapabilityCredentials  
  - **Financial Regulator** - issues PaymentProcessorCredentials
- Supports self-issued credentials (e.g., user-to-agent authorization)

### 2. Entity VC Service (`app/services/entity_vc_service.py`)
Issues three types of entity credentials:

#### MerchantCredential
- Proves business legitimacy
- Claims: businessName, registrationNumber, MCC, jurisdiction, paymentMethods
- Issued by: Business registrars or payment networks
- Validity: 2 years

#### AgentCapabilityCredential  
- Proves agent certification and capabilities
- Claims: capabilities, softwareVersion, securityAudit, compliance
- Issued by: Agent platform providers or certification authorities
- Validity: 1 year

#### PaymentProcessorCredential
- Proves authorization to process payments
- Claims: licenseNumber, supportedNetworks, compliance, jurisdiction
- Issued by: Financial regulatory authorities
- Validity: 3 years

### 3. API Endpoints (`app/routes/entity_credentials.py`)
- `POST /api/v1/entity-vc/merchant` - Issue MerchantCredential
- `POST /api/v1/entity-vc/agent` - Issue AgentCapabilityCredential
- `POST /api/v1/entity-vc/processor` - Issue PaymentProcessorCredential
- `GET /api/v1/entity-vc/{entity_did}` - Get all credentials for entity
- `GET /api/v1/trust-registry/issuers/{type}` - List trusted issuers
- `GET /api/v1/trust-registry/verify` - Verify issuer trust

### 4. Auto-Issuance Integration
- **Merchant Registration**: Auto-issues MerchantCredential on signup
- **Agent Registration**: Auto-issues AgentCapabilityCredential on creation
- **User Registration**: Already auto-issues AgentAuthorizationCredential

### 5. VC Verification Enhancement
Updated `vc_service.py` to check trust registry during verification:
- Validates issuer is trusted for credential type
- Checks cryptographic signature
- Verifies expiration
- Checks revocation status

## Usage

### Bootstrap Existing Entities
```bash
python scripts/bootstrap_entity_vcs.py
```
Issues VCs for all existing merchants, agents, and processor.

### Test Entity VCs
```bash
python test_entity_vcs.py
```

### Manual VC Issuance
```python
import requests

# Issue MerchantCredential
response = requests.post("http://localhost:8000/api/v1/entity-vc/merchant", json={
    "merchant_did": "did:key:z6Mk...",
    "business_name": "My Store",
    "business_registration_number": "BRN-2024-001",
    "merchant_category_code": "5999",
    "jurisdiction": "US",
    "accepted_payment_methods": ["credit_card", "ap2"]
})
```

## Trust Registry Design

### Mock Authorities (Demo)
Since real trust authorities don't exist yet for AP2, we simulate them:

```python
TRUSTED_AUTHORITIES = {
    "MerchantCredential": {
        "did:key:z6MkBusinessRegistry": {
            "name": "Global Business Registry Authority",
            "type": "government"
        }
    },
    "AgentCapabilityCredential": {
        "did:key:z6MkAgentCertAuthority": {
            "name": "AI Agent Certification Authority",
            "type": "industry"
        }
    }
}
```

### Production Considerations
In production, trust registry would:
- Query distributed trust networks (e.g., DIF Trust Establishment)
- Verify issuer credentials against government APIs
- Support dynamic trust delegation
- Implement reputation-based trust scoring

## Gap Closure

### Before
- Trust Registry: 100% gap (any issuer accepted)
- Merchant VCs: 100% gap (not implemented)
- Agent VCs: 100% gap (not implemented)
- Processor VCs: 100% gap (not implemented)

### After
- Trust Registry: 0% gap ✅ (fully implemented with mock authorities)
- Merchant VCs: 0% gap ✅ (auto-issued on registration)
- Agent VCs: 0% gap ✅ (auto-issued on creation)
- Processor VCs: 0% gap ✅ (can be issued via API)

## Files Modified
- `app/services/trust_registry.py` - NEW
- `app/services/entity_vc_service.py` - NEW
- `app/routes/entity_credentials.py` - NEW
- `app/services/vc_service.py` - Updated with trust check
- `app/routes/merchants.py` - Auto-issue MerchantCredential
- `app/routes/agents.py` - Auto-issue AgentCapabilityCredential
- `main.py` - Added entity_credentials router
- `scripts/bootstrap_entity_vcs.py` - NEW
- `test_entity_vcs.py` - NEW
