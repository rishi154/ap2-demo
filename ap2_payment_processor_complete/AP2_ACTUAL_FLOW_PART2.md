# AP2 Complete Flow - Part 2: Transaction Phase

## PHASE 1: USER INITIATES SHOPPING

### Step 1.1: User Sends Shopping Request
**File:** `app/routes/multi_agent_a2a.py` → `orchestrate_with_a2a()`

**What Happens:**
```
User calls: POST /api/v1/multi-agent/shop
Body: {
  "user_did": "did:key:z6MkUser123...",
  "intent": "Buy laptop under $1000",
  "max_price": 1000,
  "auto_approve": false
}

Backend receives request and calls:
  run_shopping_agent(user_did, intent, max_price, auto_approve)
```

**Key Points:**
- ✅ Intent is plain text (no signature required)
- ✅ User DID identifies the user
- ✅ max_price sets budget limit
- ✅ auto_approve determines modality (human_present vs human_not_present)

---

## PHASE 2: SHOPPING AGENT WORKFLOW

### Step 2.0: Verify Intent Mandate (FIRST STEP)
**File:** `app/agent/langgraph_agent.py` → `verify_intent_mandate()`

**What Happens:**
```
1. Agent queries database:
   SELECT * FROM intent_mandates
   WHERE user_id = 'did:key:z6MkUser123...'
   AND is_valid = True
   ORDER BY created_at DESC
   LIMIT 1

2. If no intent mandate found:
   ✗ ABORT: "No intent mandate found. User must create intent mandate first."
   ✗ Workflow terminates immediately (conditional routing to END)
   ✗ No AI calls wasted

3. If intent mandate found:
   ✓ Verify not expired (expires_at > current_time)
   ✓ Verify intent matches request
   ✓ Intent mandate was signed by USER (not agent)

4. Agent stores intent_mandate_id in state

5. Workflow continues to Step 2.1
```

**Key Points:**
- ✅ FIRST validation step (before AI calls)
- ✅ Verifies user exists (has intent mandate)
- ✅ Verifies intent mandate not expired
- ✅ Intent mandate signed by USER during registration or auto-created by orchestrator
- ✅ Conditional routing: If error, workflow ends immediately
- ⚠️ This is NOT full user authorization check (that happens in Step 2.4)
- ⚠️ Only verifies intent mandate exists, not VC authorization

---

### Step 2.1: Interpret Intent (AI)
**File:** `app/agent/langgraph_agent.py` → `interpret_intent()`

**What Happens:**
```
1. Agent receives:
   - user_id: "did:key:z6MkUser123..."
   - intent: "Buy laptop under $1000"
   - max_price: 1000

⚠️ NO USER VALIDATION YET - Agent proceeds without checking if user exists!

2. Agent calls Vertex AI (Gemini):
   Prompt: "Parse this shopping intent into JSON format.
            Intent: 'Buy laptop under $1000'
            Budget: $1000
            Return JSON with: product_type, key_features, price_range, preferences"

3. Vertex AI returns:
   {
     "product_type": "laptop",
     "key_features": ["high performance", "portable"],
     "price_range": {"min": 500, "max": 1000},
     "preferences": ["good battery life", "lightweight"]
   }

4. Agent stores parsed_intent in state
```

**Key Points:**
- ✅ AI parses natural language intent
- ✅ Extracts product type, features, price range
- ✅ No database interaction yet

---

### Step 2.2: Search Products (AI)
**File:** `app/agent/langgraph_agent.py` → `search_products()`

**What Happens:**
```
1. Agent calls Vertex AI to generate mock products:
   Prompt: "Generate 3 realistic product listings for: laptop
            Features: ['high performance', 'portable']
            Price range: $500-$1000
            Return JSON array with: id, name, price, rating, reviews, features"

2. Vertex AI returns:
   [
     {
       "id": "prod_001",
       "name": "Dell XPS 13 Laptop",
       "price": 899,
       "rating": 4.7,
       "reviews": 2341,
       "features": ["Intel i7", "16GB RAM", "512GB SSD"]
     },
     {
       "id": "prod_002",
       "name": "HP Pavilion 15",
       "price": 749,
       "rating": 4.5,
       "reviews": 1823,
       "features": ["AMD Ryzen 5", "8GB RAM", "256GB SSD"]
     },
     {
       "id": "prod_003",
       "name": "Lenovo ThinkPad",
       "price": 950,
       "rating": 4.8,
       "reviews": 3102,
       "features": ["Intel i5", "16GB RAM", "1TB SSD"]
     }
   ]

3. Agent adds merchant to each product:
   product['merchant'] = 'merchant_demo_001'

4. Agent filters by max_price (all pass)

5. Agent stores products_found in state
```

**Key Points:**
- ✅ AI generates realistic product listings
- ✅ Products filtered by budget
- ✅ All products assigned to merchant_demo_001
- ✅ No database interaction yet

---

### Step 2.3: Compare and Select (AI)
**File:** `app/agent/langgraph_agent.py` → `compare_and_select()`

**What Happens:**
```
1. Agent calls Vertex AI to select best product:
   Prompt: "Compare these products and select the best one.
            Products: [3 products JSON]
            User needs: {parsed_intent}
            Budget: $1000
            Return JSON with: selected_product_id, reasoning"

2. Vertex AI returns:
   {
     "selected_product_id": "prod_001",
     "reasoning": "Dell XPS 13 offers the best balance of performance and portability with excellent reviews."
   }

3. Agent finds selected product from products_found list

4. Agent stores selected_product in state:
   {
     "id": "prod_001",
     "name": "Dell XPS 13 Laptop",
     "price": 899,
     "rating": 4.7,
     "reviews": 2341,
     "features": ["Intel i7", "16GB RAM", "512GB SSD"],
     "merchant": "merchant_demo_001"
   }
```

**Key Points:**
- ✅ AI selects best product based on user needs
- ✅ Provides reasoning for selection
- ✅ No database interaction yet
- ✅ Product price: $899 (within $1000 budget)

---

### Step 2.4: Create Cart Mandate (CRITICAL STEP)
**File:** `app/agent/langgraph_agent.py` → `create_cart_mandate()`

This is where FULL user authorization checks happen!

**Sub-step 2.4.1: Load Agent Keys**
```
1. Agent calls: load_agent_keys("system_shopping_agent")
   File: app/agent/agent_key_loader.py

2. Function queries database:
   SELECT * FROM agents WHERE agent_id = 'system_shopping_agent'

3. Function decrypts private key from database

4. Returns:
   {
     "agent_did": "did:key:z6MkAgent456...",
     "private_key": <EC Private Key object>,
     "public_key": "-----BEGIN PUBLIC KEY-----..."
   }
```

**Sub-step 2.4.2: Verify Agent Certification (Self-Check)**
```
1. Agent calls: AgentVerification.verify_agent_certified(
     agent_did="did:key:z6MkAgent456...",
     required_capability="payment_authorization"
   )
   File: app/services/agent_verification.py

2. Function queries database:
   SELECT * FROM verifiable_credentials
   WHERE subject_did = 'did:key:z6MkAgent456...'
   AND credential_type = 'AgentCapabilityCredential'
   AND revoked = False

3. Function checks:
   ✓ VC exists
   ✓ VC not expired (validUntil > now)
   ✓ VC has "payment_authorization" in capabilities list
   ✓ Issuer is Agent Certification Authority

4. Returns: (True, None) if certified, (False, error_message) if not

⚠️ NOTE: This is SELF-VERIFICATION (agent checking itself)
   - Useful for defensive programming and early error detection
   - NOT a security control (agent could skip this check)
   - Real verification happens when Merchant Agent receives A2A message (see Part 3)
```

**Sub-step 2.4.3: Verify User DID Exists (FIRST USER VALIDATION!)**
```
⚠️ THIS IS WHERE USER IS FINALLY VALIDATED!

1. Agent queries database:
   SELECT * FROM verifiable_credentials
   WHERE issuer_did = 'did:key:z6MkUser123...'
   AND subject_did = 'did:key:z6MkAgent456...'
   AND revoked = False

2. If no VC found:
   ✗ ABORT: "No authorization VC found. User must authorize agent via Agent Marketplace."
   ✗ This means user hasn't visited Agent Marketplace to authorize this agent
   ✗ All previous AI work (interpret, search, select) was wasted!

3. If VC found:
   ✓ User exists in database (has a VC record)
   ✓ User has authorized this agent via Agent Marketplace
   ✓ VC was created when user clicked "Authorize Agent" in marketplace
   ✓ User validation PASSED

⚠️ SECURITY ISSUE: User validation happens too late!
   - Unauthenticated users can consume AI resources
   - Intent interpretation, product search, and selection happen before validation
   - Should validate user BEFORE calling expensive AI APIs
```

**Sub-step 2.4.4: Retrieve User's VC**
```
1. Agent gets VC from database query result:
   user_vc = {
     "id": "urn:uuid:vc-123...",
     "type": ["VerifiableCredential", "PaymentAuthorizationCredential"],
     "issuer": "did:key:z6MkUser123...",
     "issuanceDate": "2024-12-16T10:00:00Z",  ← Created via Agent Marketplace
     "expirationDate": "2026-12-31T23:59:59Z",
     "credentialSubject": {
       "id": "did:key:z6MkAgent456...",
       "paymentScope": {
         "maxAmount": 1500,  ← User-defined limit from marketplace
         "validUntil": "2026-12-31T23:59:59Z",
         "allowedMerchants": ["merchant_demo_001"]
       }
     },
     "proof": {
       "type": "JsonWebSignature2020",
       "created": "2024-12-16T10:00:00Z",
       "jws": "eyJhbGc...signature_by_user"
     }
   }

NOTE: This VC was created when user authorized agent via Agent Marketplace,
      NOT during user registration. User set custom limits ($1500, not $1000).
```

**Sub-step 2.4.5: Verify VC Scope**
```
1. Agent calls: ScopeEnforcement.verify_payment_scope(
     user_vc,
     amount=899,
     merchant_id="merchant_demo_001"
   )
   File: app/services/scope_enforcement.py

2. Function checks:
   ✓ amount (899) <= VC.maxAmount (1000)
   ✓ current_time < VC.validUntil
   ✓ merchant_id in VC.allowedMerchants

3. If any check fails:
   ✗ ABORT: "Payment scope violation: [specific error]"

4. Returns: (True, None) if valid, (False, error_message) if not
```

**Sub-step 2.4.6: Verify Merchant Legitimacy**
```
1. Agent queries database:
   SELECT * FROM merchants WHERE merchant_id = 'merchant_demo_001'

2. If merchant not found:
   ✗ ABORT: "Merchant not found"

3. Agent gets merchant DID: "did:key:z6MkMerchant789..."

4. Agent calls: MerchantVerification.verify_merchant_legitimate(
     merchant_did="did:key:z6MkMerchant789..."
   )
   File: app/services/merchant_verification.py

5. Function queries database:
   SELECT * FROM verifiable_credentials
   WHERE subject_did = 'did:key:z6MkMerchant789...'
   AND credential_type = 'MerchantCredential'
   AND revoked = False

6. Function checks:
   ✓ MerchantCredential exists
   ✓ Not expired
   ✓ Issuer is Business Registry Authority
   ✓ Merchant verification status is "verified"

7. Returns: (True, None) if legitimate, (False, error_message) if not
```

**Sub-step 2.4.7: Build Cart Data**
```
cart_data = {
  "merchant_id": "merchant_demo_001",
  "user_id": "did:key:z6MkUser123...",
  "agent_did": "did:key:z6MkAgent456...",
  "items": [{
    "product_id": "prod_001",
    "name": "Dell XPS 13 Laptop",
    "price": 899,
    "quantity": 1
  }],
  "total_price": 899,
  "agent_credential": user_vc  ← VC ATTACHED HERE
}
```

**Sub-step 2.4.8: Agent Signs Cart**
```
1. Agent calls: Signer.sign_data(cart_data, agent_private_key)
   File: app/crypto_utils.py

2. Function:
   - Serializes cart_data to JSON
   - Hashes with SHA-256
   - Signs hash with agent's private key (ECDSA P-256)
   - Returns signature as hex string

3. agent_signature = "3045022100a1b2c3d4e5f6...128_chars"
```

**IMPORTANT: User does NOT sign cart!**
- ❌ User is not involved in cart signing
- ✅ Agent signs with its own key
- ✅ VC proves user authorized agent
- ✅ VC was pre-signed by user during registration

**Sub-step 2.4.9: Store Cart Mandate**
```
1. Agent calls: MandateStorage.store_cart_mandate(
     mandate_id="cart_agent_did:key:",
     user_did="did:key:z6MkUser123...",
     merchant_id="merchant_demo_001",
     items=[{...}],
     total_price=899,
     agent_signature=agent_signature
   )
   File: app/mandate_storage.py

2. Function inserts into database:
   INSERT INTO cart_mandates (
     id, user_id, merchant_id, items, total_price,
     merchant_signature, user_signature, is_valid
   ) VALUES (
     'cart_agent_did:key:',
     'did:key:z6MkUser123...',
     'merchant_demo_001',
     '[{"product_id":"prod_001",...}]',
     899,
     'agent_signature_hex',
     'agent_signature_hex',  ← Same signature used for both!
     True
   )

3. Cart mandate stored successfully
```

**Sub-step 2.4.10: Return Cart Mandate**
```
cart_mandate = {
  "mandate_id": "cart_agent_did:key:",
  "type": "cart",
  "merchant_id": "merchant_demo_001",
  "user_id": "did:key:z6MkUser123...",
  "agent_did": "did:key:z6MkAgent456...",
  "agent_credential": user_vc,
  "items": [{...}],
  "total_price": 899,
  "created_at": "2024-01-15T10:30:00Z",
  "expires_at": "2024-01-15T11:30:00Z",
  "signature": {
    "agent": "3045022100a1b2c3d4...",
    "algorithm": "ECDSA-P256-SHA256",
    "note": "Agent signs with delegated authority via VC"
  }
}

Agent stores cart_mandate_id in state
```

**Key Points:**
- ✅ Agent certification verified
- ✅ User DID verified to exist
- ✅ VC retrieved from database
- ✅ VC scope verified (amount, merchant, expiration)
- ✅ Merchant legitimacy verified
- ✅ Agent signs cart (NOT user)
- ✅ VC attached as proof of authorization
- ✅ Cart mandate stored in database
- ⚠️ Shopping agent phase ends here
- ⚠️ A2A communication happens NEXT (see Part 3, Phase 5)
- ⚠️ Orchestrator will send cart to merchant agent via A2A
