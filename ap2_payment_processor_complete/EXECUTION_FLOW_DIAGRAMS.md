# Visual Execution Flow Diagrams

## Diagram 1: User Registration with Auto-VC Issuance

```
User                    Payment Processor              Database           test_keys.json
 │                             │                          │                      │
 │ POST /users/generate-keys   │                          │                      │
 │────────────────────────────>│                          │                      │
 │                             │                          │                      │
 │                             │ Generate P-256 Keys      │                      │
 │                             │─────────┐                │                      │
 │                             │         │                │                      │
 │                             │<────────┘                │                      │
 │                             │                          │                      │
 │                             │ Generate DID from pubkey │                      │
 │                             │─────────┐                │                      │
 │                             │         │                │                      │
 │                             │<────────┘                │                      │
 │                             │                          │                      │
 │                             │ Store User               │                      │
 │                             │─────────────────────────>│                      │
 │                             │                          │                      │
 │                             │ Save Private Key         │                      │
 │                             │─────────────────────────────────────────────────>│
 │                             │                          │                      │
 │                             │ Issue AgentAuthorizationVC│                     │
 │                             │─────────┐                │                      │
 │                             │ (User signs with privkey)│                      │
 │                             │<────────┘                │                      │
 │                             │                          │                      │
 │                             │ Store VC                 │                      │
 │                             │─────────────────────────>│                      │
 │                             │                          │                      │
 │<────────────────────────────│                          │                      │
 │ Response: DID, keys, VC     │                          │                      │
 │                             │                          │                      │
```

## Diagram 2: Merchant Registration with MerchantCredential

```
Merchant              Payment Processor        Trust Registry       Database
 │                           │                        │                │
 │ POST /merchants/          │                        │                │
 │   generate-keys           │                        │                │
 │──────────────────────────>│                        │                │
 │                           │                        │                │
 │                           │ Generate Keys & DID    │                │
 │                           │──────┐                 │                │
 │                           │      │                 │                │
 │                           │<─────┘                 │                │
 │                           │                        │                │
 │                           │ Store Merchant         │                │
 │                           │───────────────────────────────────────>│
 │                           │                        │                │
 │                           │ Get Mock Authority     │                │
 │                           │───────────────────────>│                │
 │                           │                        │                │
 │                           │<───────────────────────│                │
 │                           │ Business Registry Keys │                │
 │                           │                        │                │
 │                           │ Issue MerchantCredential│               │
 │                           │──────┐                 │                │
 │                           │ (Authority signs)      │                │
 │                           │<─────┘                 │                │
 │                           │                        │                │
 │                           │ Store MerchantCredential│               │
 │                           │───────────────────────────────────────>│
 │                           │                        │                │
 │<──────────────────────────│                        │                │
 │ Response: DID, keys, VC   │                        │                │
 │                           │                        │                │
```

## Diagram 3: Complete Shopping Transaction Flow

```
User    Shopping Agent    A2A Server    Merchant Agent    Fraud Agent    Payment Network    Database
 │            │                │               │                │                │             │
 │ Shop       │                │               │                │                │             │
 │───────────>│                │               │                │                │             │
 │            │                │               │                │                │             │
 │            │ Verify User    │               │                │                │             │
 │            │ DID exists     │               │                │                │             │
 │            │───────────────────────────────────────────────────────────────────────────────>│
 │            │<───────────────────────────────────────────────────────────────────────────────│
 │            │ User found ✓   │               │                │                │             │
 │            │                │               │                │                │             │
 │            │ Create Intent  │               │                │                │             │
 │            │ Mandate        │               │                │                │             │
 │            │───────────────────────────────────────────────────────────────────────────────>│
 │            │                │               │                │                │             │
 │            │ Retrieve User's│               │                │                │             │
 │            │ VC from DB     │               │                │                │             │
 │            │<───────────────────────────────────────────────────────────────────────────────│
 │            │                │               │                │                │             │
 │            │ Verify VC Scope│               │                │                │             │
 │            │ (maxAmount,    │               │                │                │             │
 │            │  validUntil,   │               │                │                │             │
 │            │  merchants)    │               │                │                │             │
 │            │──────┐         │               │                │                │             │
 │            │      │         │               │                │                │             │
 │            │<─────┘         │               │                │                │             │
 │            │                │               │                │                │             │
 │            │ Create Cart    │               │                │                │             │
 │            │ Mandate + VC   │               │                │                │             │
 │            │───────────────────────────────────────────────────────────────────────────────>│
 │            │                │               │                │                │             │
 │            │ Send Cart to   │               │                │                │             │
 │            │ Merchant       │               │                │                │             │
 │            │───────────────>│               │                │                │             │
 │            │                │               │                │                │             │
 │            │                │ Route Message │                │                │             │
 │            │                │──────────────>│                │                │             │
 │            │                │               │                │                │             │
 │            │                │               │ Verify VC      │                │             │
 │            │                │               │ Signature      │                │             │
 │            │                │               │──────┐         │                │             │
 │            │                │               │      │         │                │             │
 │            │                │               │<─────┘         │                │             │
 │            │                │               │                │                │             │
 │            │                │               │ Verify VC Scope│                │             │
 │            │                │               │──────┐         │                │             │
 │            │                │               │      │         │                │             │
 │            │                │               │<─────┘         │                │             │
 │            │                │               │                │                │             │
 │            │                │               │ Sign Cart      │                │             │
 │            │                │               │───────────────────────────────────────────────>│
 │            │                │               │                │                │             │
 │            │ Create Payment │               │                │                │             │
 │            │ Mandate        │               │                │                │             │
 │            │───────────────────────────────────────────────────────────────────────────────>│
 │            │                │               │                │                │             │
 │            │ Analyze Fraud  │               │                │                │             │
 │            │───────────────────────────────────────────────>│                │             │
 │            │                │               │                │                │             │
 │            │<───────────────────────────────────────────────│                │             │
 │            │ fraud_score: 0.15              │                │                │             │
 │            │                │               │                │                │             │
 │            │ Route Payment  │               │                │                │             │
 │            │───────────────────────────────────────────────────────────────>│             │
 │            │                │               │                │                │             │
 │            │<───────────────────────────────────────────────────────────────│             │
 │            │ network: visa  │               │                │                │             │
 │            │                │               │                │                │             │
 │            │ Process Payment│               │                │                │             │
 │            │ (External API) │               │                │                │             │
 │            │──────┐         │               │                │                │             │
 │            │      │         │               │                │                │             │
 │            │<─────┘         │               │                │                │             │
 │            │                │               │                │                │             │
 │            │ Store Transaction              │                │                │             │
 │            │───────────────────────────────────────────────────────────────────────────────>│
 │            │                │               │                │                │             │
 │<───────────│                │               │                │                │             │
 │ Success    │                │               │                │                │             │
 │            │                │               │                │                │             │
```

## Diagram 4: VC Verification Flow (Merchant Side)

```
Merchant Agent          Trust Registry         User's Public Key        Database
      │                       │                        │                    │
      │ Receive Cart Mandate  │                        │                    │
      │ with agent_credential │                        │                    │
      │                       │                        │                    │
      │ Extract VC from       │                        │                    │
      │ cart_mandate          │                        │                    │
      │──────┐                │                        │                    │
      │      │                │                        │                    │
      │<─────┘                │                        │                    │
      │                       │                        │                    │
      │ Check Trust Registry  │                        │                    │
      │──────────────────────>│                        │                    │
      │                       │                        │                    │
      │ Is issuer trusted for │                        │                    │
      │ AgentAuthorizationVC? │                        │                    │
      │                       │                        │                    │
      │<──────────────────────│                        │                    │
      │ YES (self-issued OK)  │                        │                    │
      │                       │                        │                    │
      │ Get User's Public Key │                        │                    │
      │───────────────────────────────────────────────────────────────────>│
      │                       │                        │                    │
      │<───────────────────────────────────────────────────────────────────│
      │ public_key_pem        │                        │                    │
      │                       │                        │                    │
      │ Verify VC Signature   │                        │                    │
      │──────────────────────────────────────────────>│                    │
      │ (using user's pubkey) │                        │                    │
      │                       │                        │                    │
      │<──────────────────────────────────────────────│                    │
      │ Signature Valid ✓     │                        │                    │
      │                       │                        │                    │
      │ Check VC Expiration   │                        │                    │
      │──────┐                │                        │                    │
      │      │                │                        │                    │
      │<─────┘                │                        │                    │
      │ Not Expired ✓         │                        │                    │
      │                       │                        │                    │
      │ Check Revocation      │                        │                    │
      │───────────────────────────────────────────────────────────────────>│
      │                       │                        │                    │
      │<───────────────────────────────────────────────────────────────────│
      │ Not Revoked ✓         │                        │                    │
      │                       │                        │                    │
      │ Verify Scope          │                        │                    │
      │ - cart_total <= maxAmount                      │                    │
      │ - merchant_did in allowedMerchants             │                    │
      │ - current_time < validUntil                    │                    │
      │──────┐                │                        │                    │
      │      │                │                        │                    │
      │<─────┘                │                        │                    │
      │ Scope Valid ✓         │                        │                    │
      │                       │                        │                    │
      │ ✓ VC VERIFIED         │                        │                    │
      │ Accept Cart           │                        │                    │
      │                       │                        │                    │
```

## Diagram 5: Multi-Entity VC Ecosystem

```
┌─────────────────────────────────────────────────────────────────────┐
│                        Trust Registry                                │
│                                                                      │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │ Business Registry Authority                                   │  │
│  │ - Issues: MerchantCredentials                                │  │
│  │ - Validates: Business registration numbers                   │  │
│  └──────────────────────────────────────────────────────────────┘  │
│                                                                      │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │ Agent Certification Authority                                 │  │
│  │ - Issues: AgentCapabilityCredentials                         │  │
│  │ - Validates: Agent software, security audits                 │  │
│  └──────────────────────────────────────────────────────────────┘  │
│                                                                      │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │ Financial Regulator                                           │  │
│  │ - Issues: PaymentProcessorCredentials                        │  │
│  │ - Validates: Licenses, compliance certifications             │  │
│  └──────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────┘
                                    │
                                    │ Issues VCs
                                    ↓
┌─────────────────────────────────────────────────────────────────────┐
│                         Entity VCs                                   │
│                                                                      │
│  User ──────────> AgentAuthorizationCredential ──────> Agent        │
│  (Issuer)         - maxAmount: $1000              (Subject)         │
│                   - validUntil: 1 year                              │
│                   - allowedMerchants: [...]                         │
│                   - Self-issued (user signs)                        │
│                                                                      │
│  Business Registry ──> MerchantCredential ──────> Merchant          │
│  (Issuer)              - businessName                (Subject)      │
│                        - registrationNumber                         │
│                        - MCC, jurisdiction                          │
│                        - Valid: 2 years                             │
│                                                                      │
│  Cert Authority ────> AgentCapabilityCredential ──> Agent           │
│  (Issuer)             - capabilities: [...]       (Subject)         │
│                       - softwareVersion                             │
│                       - securityAudit: passed                       │
│                       - Valid: 1 year                               │
│                                                                      │
│  Financial Regulator ─> PaymentProcessorCredential ─> Processor    │
│  (Issuer)               - licenseNumber            (Subject)        │
│                         - supportedNetworks                         │
│                         - compliance: [PCI-DSS]                     │
│                         - Valid: 3 years                            │
└─────────────────────────────────────────────────────────────────────┘
                                    │
                                    │ Used in
                                    ↓
┌─────────────────────────────────────────────────────────────────────┐
│                      Payment Flow                                    │
│                                                                      │
│  1. Agent presents AgentAuthorizationCredential in cart mandate     │
│  2. Merchant verifies VC (signature, scope, expiration)            │
│  3. Merchant's MerchantCredential proves legitimacy                │
│  4. Agent's AgentCapabilityCredential proves certification         │
│  5. Processor's PaymentProcessorCredential proves authorization    │
└─────────────────────────────────────────────────────────────────────┘
```

## Key Takeaways

1. **User Registration**: Auto-creates AgentAuthorizationCredential with default scope
2. **Merchant Registration**: Auto-creates MerchantCredential from trusted authority
3. **Agent Registration**: Auto-creates AgentCapabilityCredential from trusted authority
4. **Transaction Flow**: Agent presents VC at every step, merchant verifies before accepting
5. **Trust Registry**: Validates all VC issuers against trusted authorities
6. **Multi-Signature**: Intent (user) → Cart (agent+user) → Cart accepted (merchant)
7. **Scope Enforcement**: Checked by both agent (before creating cart) and merchant (before accepting)
