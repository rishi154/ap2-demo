# AP2 & UCP — Protocol, Flows & Concepts

---

## AP2 vs UCP — What Each Does

Two protocols, different jobs, designed to work together.

| | AP2 — Agent Payments Protocol | UCP — Universal Commerce Protocol |
|---|---|---|
| **What it is** | Trust and authorization layer | Commerce and checkout workflow |
| **Answers** | Who is allowed to do what — and can you prove it? | How does checkout flow between buyer, merchant, and payment handler? |
| **Core building blocks** | DIDs, Verifiable Credentials, mandate chain, agent certification, scope enforcement | Session objects, typed message types (`dev.ucp.checkout.*`), payment credential field (carrier — contents defined by AP2 + MC VI) |
| **Who defined it** | Google (Agent Payments Protocol) | Google (ucp.dev) |
| **Mastercard VI** | — | Aligned with AP2 and UCP; protocol agnostic — defines the L2 + L3 signed mandate chain as a tamper-resistant authorization record that works ecosystem-wide; launched March 2026 in partnership with Google |
| **Where it runs** | Payment Processor (:8080) — identity, mandates, fraud, authorization | Merchant Server (:8081) — sessions, catalog; A2A Server (:9000) — message routing |
| **Without the other** | AP2 alone = trust with no standard checkout format | UCP alone = standard checkout with no cryptographic proof of who authorised it |
| **Together** | UCP defines the checkout flow. AP2 provides the signed mandate chain that travels inside it. | |

### The simplest mental model

```
UCP  =  the envelope        (how the message is addressed and routed)
AP2  =  the contents        (the signed proof of who authorised what)
```

A UCP checkout session carries an AP2 mandate chain in its body.
Without AP2, UCP is a well-formatted checkout with no authorization proof.
Without UCP, AP2 mandates have no standard transport or session model.

### Where each protocol shows up in the flows

| Flow | UCP | AP2 |
|---|---|---|
| AP2 — Autonomous Shopping | No (direct HTTP) | Yes — full mandate chain + VC delegation |
| Flow 2 — UCP REST | Yes — session + SD-JWT L1 | Partial — basic mandate only |
| Flow 3 — UCP A2A | Yes — typed messages + SD-JWT L1 | Partial — basic mandate only |
| Flow 4 — UCP + AP2 Immediate | Yes — full session | Yes — L1 + L2 + L3 (user signs L3) |
| Flow 5 — UCP + Agent Autonomous | Yes — full session | Yes — L1 + L2 + L3 (agent signs L3) |

Flow 5 is the only flow where both protocols are fully exercised together — UCP carries the checkout, AP2 proves the AI agent was authorised.

---

### What each flow demonstrates and why it exists

These five flows are a deliberate progression. Each one adds one new concept on top of the previous — so you can point at any flow and say "this is the minimum you need to demonstrate X."

**AP2 — Autonomous Shopping**
The AI does everything. The user types an intent ("running shoes under $100") and the agent interprets it, searches for products, picks the best match, and completes the purchase — no user interaction after that. Built to show the core AP2 mandate chain and W3C VC agent delegation pattern: the agent holds a certified DID, signs each step, and the payment processor verifies that chain. No UCP involved — this is pure AP2 over direct HTTP. The simplest way to see what AP2 actually does.

**Flow 2 — UCP REST**
The user picks a product and checks out with two direct REST calls to the Merchant Server. No AI, no agent delegation. Built to show what a UCP-compliant checkout looks like at its most basic — a structured session object, a typed completion call, and an SD-JWT PaymentCredential as the L1 credential. The baseline every merchant integration starts from.

**Flow 3 — UCP A2A**
Same as Flow 2 — user picks, user buys — but the checkout messages travel through the A2A agent message bus instead of going to the merchant directly. Built to show how UCP works in a wallet or browser-extension model where a third party (an agent bus, a super-app, a wallet provider) relays messages between the buyer and merchant without either side needing to know about the other's transport.

**Flow 4 — UCP + AP2 Immediate**
User picks a product, but before completing checkout the browser builds a full Verifiable Intent mandate chain (L1 + L2 + L3) and signs all three layers with the user's own key. The merchant and processor verify the chain cryptographically. Built to show the "Immediate Mode" of Mastercard Verifiable Intent — where the user *is* the agent, pre-authorising a specific transaction with a tamper-evident proof that travels with the payment and can be verified offline by any party.

**Flow 5 — UCP + Agent Autonomous**
The complete picture. The user delegates to an AI agent by embedding the agent's public key in L2 (`cnf.jwk`). The agent then autonomously browses the real UCP catalog, selects a product using Gemini, and signs L3a and L3b server-side with its own ECDSA private key — proving it was the authorised agent, not an impersonator. Built to show "Autonomous Mode" Verifiable Intent: UCP provides the checkout structure, AP2 provides the trust chain, and Mastercard VI provides the portable proof format that any payment network or regulator can verify. This is the production target for AI commerce.

---

## Verifiable Intent (VI)

**What is it?**
Mastercard's specification for a tamper-resistant authorization record that works ecosystem-wide. Aligned with Google's AP2 and UCP but protocol agnostic — not tied exclusively to UCP. Launched March 2026 in partnership with Google. VI answers the three questions every payment network and regulator needs answered for AI commerce: *did a real person consent? was the agent authorised? is this the exact purchase they agreed to?*

**The three layers:**

| Layer | Name | Signed by | What it proves |
|---|---|---|---|
| L1 | PaymentCredential | Bank (issuer) | This card is real and bank-verified |
| L2 | Intent Mandate | User | "I authorise up to $X at these merchants" — user's key |
| L3a | Payment Mandate | User (Flow 4) or AI Agent (Flow 5) | The specific charge amount and reference |
| L3b | Checkout Mandate | User (Flow 4) or AI Agent (Flow 5) | The specific product/basket purchased |

**Immediate Mode vs Autonomous Mode:**
- **Immediate Mode (Flow 4):** User signs L2 *and* L3 — user is present, user is the signer. Answers: "did this human explicitly pre-authorise this charge?"
- **Autonomous Mode (Flow 5):** User signs L2 (delegates to agent), AI agent signs L3 with its own key. Answers: "was this AI agent authorised, and did it act within scope?"

The key signal is `cnf.jwk` in L2 — whose public key is embedded there:
- Flow 4: user's own public key → user will sign L3
- Flow 5: agent's public key → agent will sign L3

**Why it matters:**
Without VI, a payment record says "this card was charged." With VI, it says "this person signed this specific intent, this agent executed within that scope, and here is the mathematical proof — verifiable by anyone with the public keys, without access to any database."

**Where it lives in this project:**
- `app/agent/sd_jwt_builder.py` — builds and signs L3a + L3b server-side (Flow 5)
- `ap2_frontend_updated/app.js` → `buildSDJWT()` / `buildL3Mandates()` — builds L2 and L3 in browser (Flow 4)
- `POST /api/v1/ucp/mandates/intent` — registers L2 on the processor
- `POST /api/v1/ucp/checkout-sessions/{id}/complete` — carries full L1+L2+L3 chain at checkout completion

**AP2 Mandates vs Mastercard VI — comparison:**

| Aspect | AP2 Mandates | Mastercard Verifiable Intent |
|---|---|---|
| **Purpose** | Agent payment authorization protocol | Trust layer for provable user intent in agentic AI commerce |
| **Core Mechanism** | Signed authorization contracts (VCs handle identity separately) | SD-JWT delegation chain with selective disclosure |
| **Alignment** | Google-led open protocol (works with UCP) | Aligned with AP2 and UCP; protocol agnostic |
| **Structure** | Intent → Cart → Payment Mandates | L1 (Bank VC) → L2 (Intent/Delegation) → L3 (Fulfillment) |
| **Agent Modes** | Real-time (human present) + Delegated (autonomous) | Immediate (human signs L3) + Autonomous (agent signs L3) |
| **Scope** | End-to-end payments across rails | Authorization proof + accountability/disputes |
| **Implementation** | AP2 spec; tamper-proof audit trail | Open-sourced on GitHub + Mastercard Agent Pay APIs |
| **Standards** | ECDSA P-256 signatures (JWS); VCs use JWT format | SD-JWT + FIDO Alliance, EMVCo, IETF, W3C standards |

VI and AP2 mandates are complementary — AP2 defines the mandate/delegation concept, VI provides the portable SD-JWT encoding and the ecosystem-wide trust record. VI does not replace AP2; it makes AP2 mandate chains verifiable offline by any party.

---

## Core Identity Concepts

### 1. DID (Decentralized Identifier)

**What is it?**
- A globally unique identifier that doesn't require a central authority
- Format: `did:key:z6MkpTHR8VNsBxYAAWHut2Geadd9jSwuBV8xRoAnwWsdvktH`
- W3C standard for self-sovereign identity

**Importance:**
- Enables identity without usernames/passwords
- User controls their identity (not Facebook, Google, etc.)
- Cryptographically verifiable
- Works across different systems

**Who generates it?**
- Generated by the entity itself (user, merchant, agent)
- Derived from public key using multibase encoding
- File: `app/did_utils.py → generate_did_from_public_key()`

**Who consumes it?**
- All parties in AP2 ecosystem
- Used as primary identifier in all transactions
- Referenced in mandates, VCs, signatures

**Frequency:**
- Generated ONCE during registration
- Never changes (tied to key pair)
- If keys compromised, new DID must be created

**Example:**
```json
{
  "user_did": "did:key:z6MkpTHR8VNsBxYAAWHut2Geadd9jSwuBV8xRoAnwWsdvktH",
  "merchant_did": "did:key:z6MkrJVnaZkeFzdQyMZjGNWrw6gFN9i1xgEZ7fJ7Xq8xqGpV"
}
```

---

### 2. DID Document

**What is it?**
- JSON document describing how to interact with a DID
- Contains public keys, service endpoints, authentication methods
- W3C DID Core specification compliant

**Importance:**
- Provides public key for signature verification
- Enables DID resolution (DID → public key)
- Defines authentication and authorization methods

**Who generates it?**
- Generated automatically when DID is created
- File: `app/did_utils.py → did_to_did_document()`

**Who consumes it?**
- Anyone needing to verify signatures from that DID
- DID resolvers
- Other parties in transactions

**Frequency:**
- Generated ONCE during registration
- Can be updated if keys rotate (rare)

**Example:**
```json
{
  "@context": ["https://www.w3.org/ns/did/v1"],
  "id": "did:key:z6Mk...",
  "verificationMethod": [{
    "id": "did:key:z6Mk...#key-1",
    "type": "EcdsaSecp256r1VerificationKey2019",
    "controller": "did:key:z6Mk...",
    "publicKeyPem": "-----BEGIN PUBLIC KEY-----\n..."
  }],
  "authentication": ["did:key:z6Mk...#key-1"]
}
```

---

### 3. Public Key / Private Key Pair

**What is it?**
- Asymmetric cryptographic key pair (P-256 ECDSA)
- Public key: Shared openly, used to verify signatures
- Private key: Kept secret, used to create signatures

**Importance:**
- Foundation of all security in AP2
- Enables digital signatures
- Proves identity without passwords

**Who generates it?**
- Generated by entity during registration
- File: `app/crypto_utils.py → KeyGenerator.generate_key_pair()`

**Who consumes it?**
- Private key: Only the owner (NEVER shared)
- Public key: Everyone (for signature verification)

**Frequency:**
- Generated ONCE during registration
- Should rotate periodically (not implemented in demo)

**Storage:**
- Private key: `test_keys.json` (demo only - insecure!)
- Public key: Database, DID document
- Production: Private key in hardware wallet/HSM

---

## Verifiable Credentials (VCs)

### 4. Verifiable Credential (VC)

**What is it?**
- Cryptographically signed digital certificate
- W3C standard for tamper-proof credentials
- Contains claims about a subject, signed by issuer

**Importance:**
- Proves authorization without sharing private keys
- Enables delegation (user → agent)
- Tamper-proof and verifiable
- Can be revoked

**Who generates it?**
- Issuer creates and signs with their private key
- Types:
  - User issues AgentAuthorizationCredential
  - Business Registry issues MerchantCredential
  - Cert Authority issues AgentCapabilityCredential

**Who consumes it?**
- Subject (receives the credential)
- Verifiers (merchants, payment processors)
- Stored in database for reuse

**Frequency:**
- AgentAuthorizationCredential: Once per user-agent relationship
- MerchantCredential: Once per merchant (valid 2 years)
- AgentCapabilityCredential: Once per agent (valid 1 year)
- Can be revoked anytime

**Example:**
```json
{
  "@context": ["https://www.w3.org/2018/credentials/v1"],
  "id": "urn:uuid:12345",
  "type": ["VerifiableCredential", "AgentAuthorizationCredential"],
  "issuer": "did:key:z6MkUser...",
  "issuanceDate": "2024-01-01T00:00:00Z",
  "expirationDate": "2025-01-01T00:00:00Z",
  "credentialSubject": {
    "id": "did:key:z6MkAgent...",
    "paymentScope": {
      "maxAmount": 1000,
      "validUntil": "2025-01-01T00:00:00Z",
      "allowedMerchants": ["did:key:z6MkMerchant..."]
    }
  },
  "proof": {
    "type": "EcdsaSecp256r1Signature2019",
    "jws": "eyJhbGc..."
  }
}
```

---

### 5. AgentAuthorizationCredential

**What is it?**
- VC issued by user to authorize an agent
- Contains payment scope limits
- Self-issued (user signs with their private key)

**Importance:**
- CRITICAL: Enables agent to act on user's behalf WITHOUT user's private key
- Defines what agent can/cannot do
- Merchant verifies this before accepting payments

**Who generates it?**
- User issues to agent
- Auto-created during user registration
- File: `app/routes/users.py → generate_keys_and_register()`

**Who consumes it?**
- Agent: Presents in cart mandates
- Merchant: Verifies before accepting cart
- Payment processor: Validates authorization

**Frequency:**
- Once per user-agent relationship
- Long-lived (typically 30-365 days)
- Reused for multiple transactions
- User can revoke anytime

**Scope Fields:**
- `maxAmount`: Maximum transaction amount (e.g., $1000)
- `validUntil`: Expiration timestamp
- `allowedMerchants`: List of merchant DIDs agent can pay

---

### 6. MerchantCredential

**What is it?**
- VC proving merchant is legitimate business
- Issued by trusted business registry authority
- Contains business registration details

**Importance:**
- Proves merchant legitimacy
- Prevents fraud (fake merchants)
- Required for payment acceptance

**Who generates it?**
- Business Registry Authority (mock in demo)
- Auto-issued during merchant registration
- File: `app/services/entity_vc_service.py → issue_merchant_credential()`

**Who consumes it?**
- Payment processors: Verify before routing payments
- Users/Agents: Check merchant legitimacy
- Fraud detection systems

**Frequency:**
- Once per merchant
- Valid for 2 years
- Must renew before expiration

**Claims:**
- `businessName`: Legal business name
- `businessRegistrationNumber`: Government registration ID
- `merchantCategoryCode`: MCC (e.g., 5999 for retail)
- `jurisdiction`: Operating country/region
- `acceptedPaymentMethods`: Supported payment types

---

### 7. AgentCapabilityCredential

**What is it?**
- VC proving agent is certified and trusted
- Issued by agent certification authority
- Lists agent's capabilities and security status

**Importance:**
- Proves agent software is certified
- Shows security audit status
- Defines what agent can do

**Who generates it?**
- Agent Certification Authority (mock in demo)
- Auto-issued during agent registration
- File: `app/services/entity_vc_service.py → issue_agent_capability_credential()`

**Who consumes it?**
- Users: Check before authorizing agent
- Merchants: Verify agent legitimacy
- Payment processors: Validate agent certification

**Frequency:**
- Once per agent
- Valid for 1 year
- Must renew annually

**Claims:**
- `capabilities`: [product_search, cart_management, payment_authorization]
- `softwareVersion`: Agent version number
- `securityAuditStatus`: passed/failed
- `complianceCertifications`: [AP2-Compliant, ISO27001]

---

### 8. Trust Registry

**What is it?**
- Database of trusted VC issuers
- Maps credential types to authorized issuers
- Validates issuer legitimacy

**Importance:**
- Prevents fake credentials
- Ensures only trusted authorities issue VCs
- Critical for security

**Who generates it?**
- Maintained by payment processor
- File: `app/services/trust_registry.py`

**Who consumes it?**
- VC verification logic
- Checked during every VC validation

**Frequency:**
- Static configuration (rarely changes)
- Updated when new authorities added/removed

**Example:**
```python
TRUSTED_AUTHORITIES = {
    "MerchantCredential": {
        "did:key:z6MkBusinessRegistry": {
            "name": "Global Business Registry Authority",
            "type": "government"
        }
    },
    "AgentAuthorizationCredential": {
        "self-issued": True  # Users can issue to their agents
    }
}
```

---

## Mandate System

### 9. Intent Mandate

**What is it?**
- User's high-level shopping intent
- Natural language expression of what user wants
- First step in payment flow

**Importance:**
- Captures user's permission to shop
- Provides context for agent actions
- Audit trail of user intent

**Who generates it?**
- User creates (agent facilitates)
- User signs with their private key
- File: `app/agent/langgraph_agent.py → verify_intent_mandate()` (verifies existing mandate; mandate created via `POST /api/v1/mandates/intent`)

**Who consumes it?**
- Shopping agent: Uses to guide shopping
- Audit systems: Tracks user intentions
- Linked to cart mandate for traceability

**Frequency:**
- Once per shopping session
- Short-lived (minutes to hours)

**Example:**
```json
{
  "id": "intent_uuid_123",
  "user_did": "did:key:z6MkUser...",
  "intent_text": "Buy laptop under $1000",
  "conditions": {
    "maxAmount": 1000,
    "category": "electronics"
  },
  "signature": "user_signature_hex",
  "created_at": "2024-01-01T10:00:00Z",
  "expires_at": "2024-01-01T12:00:00Z"
}
```

---

### 10. Cart Mandate

**What is it?**
- Specific shopping cart with items and prices
- Includes agent's VC proving authorization
- Signed by agent, user, and merchant

**Importance:**
- MOST CRITICAL MANDATE: Contains VC proving delegation
- Binds user, agent, merchant to specific transaction
- Immutable record of what was agreed

**Who generates it?**
- Shopping agent creates cart
- Agent signs first
- User signs to approve
- Merchant signs to accept
- File: `app/agent/langgraph_agent.py → create_cart_mandate()`

**Who consumes it?**
- Merchant: Verifies VC and signatures before accepting
- Payment processor: Uses for payment authorization
- Audit systems: Transaction record

**Frequency:**
- Once per shopping cart
- Created after intent, before payment

**Key Fields:**
- `agent_credential`: Full VC proving user authorized agent
- `items`: List of products with prices
- `total_price`: Cart total
- `signatures`: { agent, user, merchant }

**Example:**
```json
{
  "id": "cart_uuid_456",
  "intent_mandate_id": "intent_uuid_123",
  "user_did": "did:key:z6MkUser...",
  "merchant_did": "did:key:z6MkMerchant...",
  "items": [
    {"name": "Laptop", "price": 899, "quantity": 1}
  ],
  "total_price": 899.00,
  "signatures": {
    "agent": "agent_sig_hex",
    "user": "user_sig_hex",
    "merchant": "merchant_sig_hex"
  },
  "agent_credential": {
    "@context": ["https://www.w3.org/2018/credentials/v1"],
    "type": ["VerifiableCredential", "AgentAuthorizationCredential"],
    "issuer": "did:key:z6MkUser...",
    "credentialSubject": {
      "id": "did:key:z6MkAgent...",
      "paymentScope": {
        "maxAmount": 1000,
        "validUntil": "2025-01-01T00:00:00Z",
        "allowedMerchants": ["did:key:z6MkMerchant..."]
      }
    },
    "proof": { "jws": "..." }
  }
}
```

---

### 11. Payment Mandate

**What is it?**
- Authorization to execute payment
- Links to cart mandate
- Specifies payment method (modality)

**Importance:**
- Final authorization before money moves
- Specifies how payment will be made
- Links payment to cart

**Who generates it?**
- Shopping agent creates after cart accepted
- File: `app/agent/langgraph_agent.py → authorize_payment()` (node 6 in the shopping agent workflow)

**Who consumes it?**
- Payment network: Routes payment
- Payment processor: Executes transaction
- Audit systems: Payment record

**Frequency:**
- Once per cart
- Created immediately before payment

**Example:**
```json
{
  "id": "payment_uuid_789",
  "cart_mandate_id": "cart_uuid_456",
  "modality": "credit_card",
  "amount": 899.00,
  "credential_ref": "user_payment_credential_id"
}
```

---

## Communication & Security

### 12. A2A (Agent-to-Agent) Communication

**What is it?**
- Protocol for agents to communicate
- Separate A2A server routes messages between agents
- Decouples agents from direct connections

**Importance:**
- Enables autonomous agent interactions
- Provides message routing and discovery
- Audit trail of all agent communications

**Who generates it?**
- Any agent sending messages
- A2A server routes messages
- File: `app/a2a_client.py → send_a2a_message()`

**Who consumes it?**
- Target agent receives message
- A2A server logs for audit

**Frequency:**
- Multiple times per transaction
- Shopping agent → Merchant agent (cart proposal)
- Merchant agent → Shopping agent (cart acceptance)

**Message Types:**
- `cart_proposal`: Agent sends cart to merchant
- `cart_acceptance`: Merchant accepts cart
- `payment_notification`: Payment completed

---

### 13. Digital Signature

**What is it?**
- Cryptographic proof that entity signed data
- Created using private key
- Verified using public key
- ECDSA with P-256 curve and SHA-256 hash

**Importance:**
- Proves authenticity (who signed)
- Proves integrity (data not tampered)
- Non-repudiation (can't deny signing)

**Who generates it?**
- Any entity signing data
- File: `app/crypto_utils.py → Signer.sign_data()`

**Who consumes it?**
- Anyone verifying the signature
- File: `app/crypto_utils.py → Signer.verify_signature()`

**Frequency:**
- Every mandate creation
- Every VC issuance
- Every message authentication

**Process:**
1. Hash data with SHA-256
2. Sign hash with private key
3. Encode signature as hex
4. Attach to data

**Verification:**
1. Extract signature
2. Hash data with SHA-256
3. Verify signature with public key
4. Returns true/false

---

### 14. Scope Enforcement

**What is it?**
- Validation that transaction is within VC scope limits
- Checks maxAmount, validUntil, allowedMerchants

**Importance:**
- CRITICAL SECURITY: Prevents agents from exceeding authorization
- Protects users from unauthorized transactions
- Enforced at multiple points

**Who generates it?**
- Validation logic (not generated, executed)
- File: `app/services/scope_enforcement.py → validate_payment_scope()`

**Who consumes it?**
- Shopping agent: Before creating cart
- Merchant agent: Before accepting cart
- Payment processor: Before processing payment

**Frequency:**
- Every cart mandate creation
- Every cart mandate acceptance

**Checks:**
```python
def validate_payment_scope(vc, amount, merchant_did):
    # Check 1: Amount within limit
    if amount > vc.maxAmount:
        return False, "Amount exceeds scope"
    
    # Check 2: Not expired
    if current_time > vc.validUntil:
        return False, "VC expired"
    
    # Check 3: Merchant allowed
    if merchant_did not in vc.allowedMerchants:
        return False, "Merchant not in scope"
    
    return True, None
```

---

### 15. Nonce (Number Used Once)

**What is it?**
- Random value used once per transaction
- Prevents replay attacks

**Importance:**
- Security: Prevents attacker from reusing captured messages
- Ensures each transaction is unique

**Who generates it?**
- Generated for each mandate
- File: `app/mandate_service.py → generate_nonce()`

**Who consumes it?**
- Stored in nonce tracking system
- Checked before accepting mandate

**Frequency:**
- Once per mandate
- Never reused

**Implementation:**
```python
nonce = secrets.token_hex(16)  # 32 character hex string
```

---

## Transaction Processing

### 16. Transaction

**What is it?**
- Final record of completed payment
- Links to payment mandate
- Includes fraud score and network used

**Importance:**
- Permanent record of money movement
- Used for reconciliation and reporting
- Audit trail

**Who generates it?**
- Payment processor after successful payment
- File: `app/agent/langgraph_agent.py → complete_transaction()` (node 7 in the shopping agent workflow)

**Who consumes it?**
- User: Receipt/confirmation
- Merchant: Revenue tracking
- Auditors: Compliance checking

**Frequency:**
- Once per successful payment

**Example:**
```json
{
  "id": "txn_uuid_999",
  "payment_mandate_id": "payment_uuid_789",
  "merchant_id": "merchant_demo_001",
  "user_id": "alice",
  "amount": 899.00,
  "status": "completed",
  "network": "visa",
  "fraud_score": 0.15,
  "created_at": "2024-01-01T10:05:00Z"
}
```

---

### 17. Fraud Score

**What is it?**
- Risk assessment score (0.0 - 1.0)
- 0.0 = no risk, 1.0 = high risk
- Calculated by fraud detection agent

**Importance:**
- Prevents fraudulent transactions
- Protects merchants and users
- Blocks high-risk payments

**Who generates it?**
- Fraud detection agent
- File: `app/agent/fraud_agent.py → analyze_transaction()`

**Who consumes it?**
- Payment processor: Blocks if score > threshold
- Stored in transaction record

**Frequency:**
- Once per transaction attempt

**Factors:**
- Transaction amount
- User history
- Merchant reputation
- Time of day
- Geographic location

---

## Summary Table

| Term | Generated By | Consumed By | Frequency | Lifespan |
|------|-------------|-------------|-----------|----------|
| DID | Entity (self) | Everyone | Once | Permanent |
| DID Document | Entity (self) | Verifiers | Once | Permanent |
| Key Pair | Entity (self) | Self (private), All (public) | Once | Until rotation |
| AgentAuthorizationCredential | User | Agent, Merchant | Once per relationship | 30-365 days |
| MerchantCredential | Business Registry | Payment processors | Once | 2 years |
| AgentCapabilityCredential | Cert Authority | Users, Merchants | Once | 1 year |
| Intent Mandate | User | Agent | Once per session | Minutes-Hours |
| Cart Mandate | Agent | Merchant, Processor | Once per cart | Until payment |
| Payment Mandate | Agent | Payment Network | Once per payment | Until processed |
| Transaction | Payment Processor | All parties | Once per payment | Permanent |
| Digital Signature | Any entity | Verifiers | Every action | N/A |
| Nonce | System | System | Once per mandate | Single use |
| Fraud Score | Fraud Agent | Payment Processor | Once per transaction | N/A |

---

## Key Insights

1. **VCs are long-lived, mandates are short-lived**
   - VC: Created once, used many times (months/years)
   - Mandates: Created per transaction (minutes/hours)

2. **Trust flows through signatures**
   - User signs VC → Agent presents VC → Merchant verifies signature
   - Each party signs what they approve

3. **Scope enforcement happens multiple times**
   - Agent checks before creating cart
   - Merchant checks before accepting cart
   - Processor checks before payment

4. **DIDs replace traditional identifiers**
   - No usernames, emails, or account numbers
   - Self-sovereign identity
   - Cryptographically verifiable

5. **A2A enables autonomous commerce**
   - Agents negotiate without human intervention
   - Messages routed through A2A server
   - Full audit trail maintained
