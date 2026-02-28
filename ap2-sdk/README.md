# AP2 SDK - Agent Payments Protocol

**Version**: 0.1.0  
**Status**: Alpha

A Python SDK for building agentic commerce applications using the Agent Payments Protocol (AP2).

## What is AP2?

AP2 enables autonomous AI agents to make payments on behalf of users with cryptographically verifiable authorization. It provides:

- **Decentralized Identity** (DIDs) for agents and users
- **Verifiable Credentials** (VCs) for authorization delegation
- **DIDComm Messaging** for secure agent-to-agent communication
- **Mandate System** for traceable payment workflows
- **Scope Enforcement** for payment limits and restrictions

## Installation

```bash
pip install ap2-sdk
```

Or install from source:

```bash
git clone https://github.com/your-org/ap2-sdk
cd ap2-sdk
pip install -e .
```

## Quick Start

### 1. Generate Identity

```python
from ap2_sdk import DIDManager, CryptoUtils

# Generate key pair
private_key, public_key = CryptoUtils.generate_key_pair()

# Create DID
user_did = DIDManager.generate_did_from_public_key(public_key)
print(f"User DID: {user_did}")
# Output: did:key:z6Mk...
```

### 2. Issue Authorization Credential

```python
from ap2_sdk import CredentialService

# User issues credential to agent
credential = CredentialService.issue_credential(
    issuer_did=user_did,
    issuer_private_key=user_private_key,
    subject_did=agent_did,
    credential_type="PaymentAuthorization",
    claims={
        "paymentScope": {
            "maxAmount": 1000,
            "allowedCategories": ["groceries", "restaurants"],
            "validUntil": "2025-12-31T23:59:59Z"
        }
    }
)
```

### 3. Verify Authorization

```python
from ap2_sdk import ScopeEnforcement

# Verify payment is within scope
is_valid, error = ScopeEnforcement.verify_payment_scope(
    credential=credential,
    amount=95.00,
    merchant_id="did:key:merchant123"
)

if is_valid:
    print("Payment authorized!")
else:
    print(f"Authorization failed: {error}")
```

### 4. Create Mandates

```python
from ap2_sdk import MandateService

# Create intent mandate
intent = MandateService.create_intent_mandate(
    user_did=user_did,
    intent_text="Buy groceries under $100"
)

# Create cart mandate
cart = MandateService.create_cart_mandate(
    buyer_did=user_did,
    seller_did=merchant_did,
    items=[{"name": "Milk", "price": 4.99}],
    total_price=4.99,
    intent_mandate_id=intent["mandate_id"]
)

# Create payment mandate
payment = MandateService.create_payment_mandate(
    cart_mandate_id=cart["mandate_id"],
    amount=4.99,
    modality="autonomous"
)
```

## Core Modules

### Identity

- **DIDManager**: Generate and resolve DIDs
- **CredentialService**: Issue and verify Verifiable Credentials

### Security

- **CryptoUtils**: ECDSA P-256 signing and verification
- **ScopeEnforcement**: Validate payment authorization scopes
- **TrustRegistry**: Manage trusted credential issuers

### Mandates

- **MandateService**: Create intent, cart, and payment mandates

### Messaging

- **DIDCommMessaging**: Secure agent-to-agent messaging (coming soon)
- **A2AClient**: Agent discovery and communication (coming soon)

### Orchestration

- **AgentBase**: Base class for building agents (coming soon)
- **WorkflowOrchestrator**: Multi-agent workflows (coming soon)

## Use Cases

This SDK enables building applications for:

- **SME Procurement**: Autonomous supplier discovery and purchasing
- **Subscription Management**: Automatic subscription optimization
- **Corporate Travel**: Policy-compliant travel booking
- **Healthcare Payments**: Automated copay and claims processing
- **Freelance Escrow**: Trustless payment escrow for gig work

## Architecture

```
Your Application
├── Business Logic (RFQ, Negotiation, etc.)
├── Domain Models (PurchaseOrder, Invoice, etc.)
└── Custom Agents (InventoryAgent, RFQAgent, etc.)
         ↓ uses
    AP2 SDK
    ├── Identity (DIDs, VCs)
    ├── Security (Crypto, Scope, Trust)
    ├── Mandates (Intent, Cart, Payment)
    └── Messaging (DIDComm, A2A)
```

## Example: SME Procurement

```python
from ap2_sdk import (
    DIDManager, CredentialService, MandateService,
    ScopeEnforcement, CryptoUtils
)

# 1. Restaurant owner authorizes procurement agent
owner_private_key, owner_public_key = CryptoUtils.generate_key_pair()
owner_did = DIDManager.generate_did_from_public_key(owner_public_key)

agent_private_key, agent_public_key = CryptoUtils.generate_key_pair()
agent_did = DIDManager.generate_did_from_public_key(agent_public_key)

# 2. Issue authorization credential
auth_credential = CredentialService.issue_credential(
    issuer_did=owner_did,
    issuer_private_key=owner_private_key,
    subject_did=agent_did,
    credential_type="PaymentAuthorization",
    claims={
        "paymentScope": {
            "maxAmount": 5000,
            "allowedCategories": ["food_supplies"],
            "requiresApproval": True,
            "approvalThreshold": 1000
        }
    }
)

# 3. Agent creates purchase order
cart = MandateService.create_cart_mandate(
    buyer_did=owner_did,
    seller_did="did:key:sysco_supplier",
    items=[{"name": "Chicken", "quantity": 100, "price": 3.20}],
    total_price=320.00
)

# 4. Verify authorization
is_valid, error = ScopeEnforcement.verify_payment_scope(
    credential=auth_credential,
    amount=320.00
)

if is_valid:
    # 5. Create payment mandate
    payment = MandateService.create_payment_mandate(
        cart_mandate_id=cart["mandate_id"],
        amount=320.00,
        modality="autonomous"
    )
    print(f"Purchase order created: {payment['mandate_id']}")
```

## Development

### Running Tests

```bash
pytest tests/
```

### Building Documentation

```bash
cd docs
make html
```

## Roadmap

### v0.1.0 (Current)
- ✅ DID generation and resolution
- ✅ Verifiable Credential issuance/verification
- ✅ ECDSA P-256 cryptography
- ✅ Scope enforcement
- ✅ Trust registry
- ✅ Mandate system

### v0.2.0 (Next)
- [ ] DIDComm v2 messaging
- [ ] A2A client and server
- [ ] Agent base classes
- [ ] Workflow orchestration
- [ ] Payment gateway integration

### v0.3.0 (Future)
- [ ] Multi-signature mandates
- [ ] Replay attack prevention
- [ ] Mandate expiration enforcement
- [ ] Advanced fraud detection

## Contributing

Contributions welcome! Please read [CONTRIBUTING.md](CONTRIBUTING.md).

## License

MIT License - see [LICENSE](LICENSE) for details.

## Support

- Documentation: https://docs.ap2protocol.org
- Issues: https://github.com/your-org/ap2-sdk/issues
- Discord: https://discord.gg/ap2protocol

## Citation

If you use AP2 SDK in your research, please cite:

```bibtex
@software{ap2_sdk,
  title = {AP2 SDK: Agent Payments Protocol},
  author = {AP2 Team},
  year = {2024},
  url = {https://github.com/your-org/ap2-sdk}
}
```
