# AP2 Complete Flow - Part 1: Setup Phase

## PHASE 0: ONE-TIME SETUP (Before Any Transaction)

### Step 0.1: User Registration
**File:** `app/routes/users.py` → `generate_keys_and_register()`

**What Happens:**
```
1. User calls: POST /api/v1/users/generate-keys?user_id=alice

2. Backend generates ECDSA key pair:
   - Algorithm: P-256 (secp256r1)
   - Private key: Kept by user (returned once)
   - Public key: Stored in database

3. Backend generates DID from public key:
   - Format: did:key:z6Mk... (multibase encoded)
   - DID is user's unique identifier

4. Backend creates W3C DID Document:
   {
     "@context": ["https://www.w3.org/ns/did/v1"],
     "id": "did:key:z6MkUser123...",
     "verificationMethod": [{
       "id": "did:key:z6MkUser123...#key-1",
       "type": "JsonWebKey2020",
       "controller": "did:key:z6MkUser123...",
       "publicKeyJwk": {...}
     }]
   }

5. Backend stores User in database:
   - Table: users
   - Fields: did, user_id, public_key, did_document

6. Backend saves private key to test_keys.json:
   {
     "did:key:z6MkUser123...": {
       "did": "did:key:z6MkUser123...",
       "private_key": "-----BEGIN EC PRIVATE KEY-----...",
       "public_key": "-----BEGIN PUBLIC KEY-----..."
     }
   }

7. Backend AUTO-CREATES AgentAuthorizationCredential:
   - Issuer: User (did:key:z6MkUser123...)
   - Subject: Shopping Agent (did:key:z6MkAgent456...)
   - Scope:
     * maxAmount: $1000
     * validUntil: 1 year from now
     * allowedMerchants: ["merchant_demo_001"]
   - Signature: User's private key signs the VC

8. Backend stores VC in database:
   - Table: verifiable_credentials
   - Fields: credential_id, issuer_did, subject_did, credential_data

9. Backend returns to user:
   {
     "did": "did:key:z6MkUser123...",
     "private_key": "-----BEGIN EC PRIVATE KEY-----...",
     "public_key": "-----BEGIN PUBLIC KEY-----...",
     "vc_id": "urn:uuid:vc-123...",
     "vc_scope": {
       "maxAmount": 1000,
       "validUntil": "2025-12-31T23:59:59Z",
       "allowedMerchants": ["merchant_demo_001"]
     }
   }
```

**Key Points:**
- ✅ User gets DID and keys
- ✅ VC is PRE-CREATED and stored in database
- ✅ User authorized shopping agent to spend up to $1000
- ⚠️ Private key returned ONCE - user must save it

---

### Step 0.2: Merchant Registration
**File:** `app/routes/merchants.py` → `generate_merchant_keys()`

**What Happens:**
```
1. Merchant calls: POST /api/v1/merchants/generate-keys
   Body: {
     "merchant_id": "merchant_demo_001",
     "business_name": "Demo Store"
   }

2. Backend generates ECDSA key pair for merchant

3. Backend generates merchant DID: did:key:z6MkMerchant789...

4. Backend stores Merchant in database:
   - Table: merchants
   - Fields: did, merchant_id, business_name, public_key

5. Backend gets Mock Business Registry Authority:
   - Authority DID: did:key:z6MkBusinessRegistry
   - Authority has its own private key (mock)

6. Backend issues MerchantCredential:
   - Issuer: Business Registry Authority
   - Subject: Merchant DID
   - Claims:
     * businessName: "Demo Store"
     * registrationNumber: "BRN-merchant_demo_001-2024"
     * merchantCategoryCode: "5411"
     * jurisdiction: "US"
   - Signature: Authority's private key signs the VC
   - Valid for: 2 years

7. Backend stores MerchantCredential in database:
   - Table: verifiable_credentials
   - Proves merchant is legitimate business

8. Backend returns to merchant:
   {
     "did": "did:key:z6MkMerchant789...",
     "private_key": "-----BEGIN EC PRIVATE KEY-----...",
     "credential": {
       "id": "urn:uuid:merchant-vc-456...",
       "issuer": "did:key:z6MkBusinessRegistry",
       "credentialSubject": {...}
     }
   }
```

**Key Points:**
- ✅ Merchant gets DID and keys
- ✅ MerchantCredential proves legitimacy
- ✅ Issued by trusted Business Registry Authority
- ✅ Can be verified by anyone

---

### Step 0.3: Shopping Agent Registration
**File:** `app/routes/agents.py` → `generate_agent_keys()`

**What Happens:**
```
1. Admin calls: POST /api/v1/agents/generate-keys
   Body: {
     "agent_id": "system_shopping_agent",
     "agent_type": "shopping"
   }

2. Backend generates ECDSA key pair for agent

3. Backend generates agent DID: did:key:z6MkAgent456...

4. Backend ENCRYPTS private key for storage:
   - Agent needs its key to sign on behalf of users
   - Encrypted with system key
   - Stored in database (not returned to admin)

5. Backend stores Agent in database:
   - Table: agents
   - Fields: did, agent_id, agent_type, public_key, private_key_encrypted

6. Backend gets Mock Agent Certification Authority:
   - Authority DID: did:key:z6MkAgentCertAuthority
   - Authority has its own private key (mock)

7. Backend issues AgentCapabilityCredential:
   - Issuer: Agent Certification Authority
   - Subject: Agent DID
   - Capabilities (based on agent_type):
     * shopping: ["product_search", "cart_management", "payment_authorization"]
     * merchant: ["order_processing", "inventory_management"]
     * fraud: ["fraud_detection", "risk_assessment"]
   - Claims:
     * softwareVersion: "1.0.0"
     * securityAudit: "passed"
     * complianceCertifications: ["AP2-Compliant"]
   - Signature: Authority's private key signs the VC
   - Valid for: 1 year

8. Backend stores AgentCapabilityCredential in database:
   - Table: verifiable_credentials
   - Proves agent is certified and trusted

9. Backend returns to admin:
   {
     "did": "did:key:z6MkAgent456...",
     "private_key": "-----BEGIN EC PRIVATE KEY-----...",
     "status": "registered",
     "private_key_stored": true
   }
```

**Key Points:**
- ✅ Agent gets DID and keys
- ✅ Private key ENCRYPTED and stored in database
- ✅ AgentCapabilityCredential proves certification
- ✅ Has "payment_authorization" capability
- ⚠️ Agent can load its own key from database

---

## DATABASE STATE AFTER SETUP

```
users table:
┌─────────────────────────┬──────────┬─────────────┬──────────────┐
│ did                     │ user_id  │ public_key  │ did_document │
├─────────────────────────┼──────────┼─────────────┼──────────────┤
│ did:key:z6MkUser123...  │ alice    │ -----BEGIN  │ {...}        │
└─────────────────────────┴──────────┴─────────────┴──────────────┘

merchants table:
┌─────────────────────────┬──────────────────┬──────────────┬─────────────┐
│ did                     │ merchant_id      │ business_name│ public_key  │
├─────────────────────────┼──────────────────┼──────────────┼─────────────┤
│ did:key:z6MkMerchant... │ merchant_demo_001│ Demo Store   │ -----BEGIN  │
└─────────────────────────┴──────────────────┴──────────────┴─────────────┘

agents table:
┌─────────────────────────┬────────────────────────┬────────────┬──────────────────────┐
│ did                     │ agent_id               │ agent_type │ private_key_encrypted│
├─────────────────────────┼────────────────────────┼────────────┼──────────────────────┤
│ did:key:z6MkAgent456... │ system_shopping_agent  │ shopping   │ encrypted_key_data   │
└─────────────────────────┴────────────────────────┴────────────┴──────────────────────┘

verifiable_credentials table:
┌──────────────────────┬─────────────────────────┬─────────────────────────┬─────────────────────────────┐
│ credential_id        │ issuer_did              │ subject_did             │ credential_type             │
├──────────────────────┼─────────────────────────┼─────────────────────────┼─────────────────────────────┤
│ urn:uuid:vc-123...   │ did:key:z6MkUser123...  │ did:key:z6MkAgent456... │ PaymentAuthorizationCred... │
│ urn:uuid:vc-456...   │ did:key:z6MkBusinessReg │ did:key:z6MkMerchant... │ MerchantCredential          │
│ urn:uuid:vc-789...   │ did:key:z6MkAgentCert   │ did:key:z6MkAgent456... │ AgentCapabilityCredential   │
└──────────────────────┴─────────────────────────┴─────────────────────────┴─────────────────────────────┘
```

**Setup Complete! Now ready for transactions.**
