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

7. Backend returns to user:
   {
     "did": "did:key:z6MkUser123...",
     "private_key": "-----BEGIN EC PRIVATE KEY-----...",
     "public_key": "-----BEGIN PUBLIC KEY-----...",
     "did_document": {...},
     "message": "User registered. Visit Agent Marketplace to authorize agents."
   }
```

**Key Points:**
- ✅ User gets DID and keys
- ❌ NO VC auto-created (changed from previous version)
- ⚠️ User must visit Agent Marketplace to authorize agents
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

### Step 0.4: Agent Marketplace - User Authorization
**File:** `app/routes/agent_marketplace.py` → `authorize_agent()`

**What Happens:**
```
1. User visits Agent Marketplace:
   GET /api/v1/agents/marketplace

2. Frontend displays available agents:
   - system_shopping_agent (certified)
   - Capabilities: product_search, cart_management, payment_authorization

3. User selects agent and sets authorization limits:
   - Max spending: $1500
   - Valid until: 2026-12-31
   - Allowed merchants: ["merchant_demo_001"]

4. Frontend signs authorization data:
   - Uses user's private key from localStorage
   - Signs with ECDSA P-256
   - Signature sent to backend

5. Backend receives authorization request:
   POST /api/v1/agents/authorize-agent
   Body: {
     "user_did": "did:key:z6MkUser123...",
     "agent_did": "did:key:z6MkAgent456...",
     "max_amount": 1500,
     "valid_until": "2026-12-31T23:59:59Z",
     "allowed_merchants": ["merchant_demo_001"],
     "signature": "3045022100..."  (optional for demo)
   }

6. Backend verifies user and agent exist

7. Backend checks for existing authorization:
   - If exists: Revoke old VC automatically
   - If not: Proceed to create new VC

8. Backend loads user's private key from test_keys.json:
   - Searches by DID (not user_id)
   - In production: Wallet would sign locally

9. Backend creates PaymentAuthorizationCredential:
   - Issuer: User (did:key:z6MkUser123...)
   - Subject: Agent (did:key:z6MkAgent456...)
   - Scope:
     * maxAmount: $1500
     * validUntil: 2026-12-31T23:59:59Z
     * allowedMerchants: ["merchant_demo_001"]
   - Signature: User's private key signs the VC

10. Backend stores VC in database:
    INSERT INTO verifiable_credentials (
      credential_id, issuer_did, subject_did,
      credential_type, credential_data, expires_at
    ) VALUES (
      'urn:uuid:vc-123...',
      'did:key:z6MkUser123...',
      'did:key:z6MkAgent456...',
      'PaymentAuthorizationCredential',
      {...full VC...},
      '2026-12-31T23:59:59Z'
    )

11. Backend returns to user:
    {
      "status": "authorized",
      "vc_id": "urn:uuid:vc-123...",
      "message": "Agent successfully authorized",
      "authorization": {
        "max_amount": 1500,
        "valid_until": "2026-12-31T23:59:59Z",
        "allowed_merchants": ["merchant_demo_001"]
      }
    }
```

**Key Points:**
- ✅ User-initiated authorization (not auto-created)
- ✅ User sets custom spending limits
- ✅ User chooses which agents to authorize
- ✅ Old authorizations automatically revoked when re-authorizing
- ✅ VC signed by user's private key
- ⚠️ Signature verification disabled for demo (VC signing provides security)
- ⚠️ In production: Wallet app would sign locally without sending private key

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
│ urn:uuid:vc-456...   │ did:key:z6MkBusinessReg │ did:key:z6MkMerchant... │ MerchantCredential          │
│ urn:uuid:vc-789...   │ did:key:z6MkAgentCert   │ did:key:z6MkAgent456... │ AgentCapabilityCredential   │
└──────────────────────┴─────────────────────────┴─────────────────────────┴─────────────────────────────┘

NOTE: PaymentAuthorizationCredential created AFTER user visits Agent Marketplace
```

**Setup Complete!**

**IMPORTANT CHANGE:** User must now visit Agent Marketplace to authorize agents.
PaymentAuthorizationCredential is NO LONGER auto-created during registration.

**Flow:**
1. User registers → Gets DID and keys
2. User visits Agent Marketplace → Authorizes shopping agent with custom limits
3. PaymentAuthorizationCredential created → Stored in database
4. Now ready for transactions!
