# AP2 Complete Flow - Part 3: Payment & Completion

## PHASE 3: PAYMENT MANDATE CREATION

### Step 3.1: Authorize Payment
**File:** `app/agent/langgraph_agent.py` → `authorize_payment()`

**Sub-step 3.1.1: Verify Cart Mandate Exists**
```
1. Agent calls: MandateStorage.verify_cart_mandate_exists(
     mandate_id="cart_agent_did:key:"
   )
   File: app/mandate_storage.py

2. Function queries database:
   SELECT * FROM cart_mandates WHERE id = 'cart_agent_did:key:'

3. Function checks:
   ✓ Cart mandate exists
   ✓ is_valid = True

4. If not found or invalid:
   ✗ ABORT: "Cart mandate not found"

5. Returns: True if valid, False if not
```

**Sub-step 3.1.2: Determine Payment Modality**
```
1. Agent checks auto_approve flag:
   - If auto_approve = True:
     modality = "human_not_present"  (autonomous agent)
   - If auto_approve = False:
     modality = "human_present"  (user approval required)

2. In our example: auto_approve = False
   Therefore: modality = "human_present"
```

**Sub-step 3.1.3: Load Agent Keys (Again)**
```
1. Agent calls: load_agent_keys("system_shopping_agent")

2. Returns agent's private key and DID
```

**Sub-step 3.1.4: Build Payment Data**
```
payment_data = {
  "cart_mandate_id": "cart_agent_did:key:",
  "user_id": "did:key:z6MkUser123...",
  "agent_did": "did:key:z6MkAgent456...",
  "amount": 899,
  "currency": "USD",
  "modality": "human_present",
  "credential_ref": "visa_4111"  ← Hardcoded payment method
}
```

**Sub-step 3.1.5: Agent Signs Payment Data**
```
1. Agent calls: Signer.sign_data(payment_data, agent_private_key)

2. Function signs with agent's private key (ECDSA P-256)

3. agent_signature = "304502210098a7b6c5d4..."
```

**Sub-step 3.1.6: Store Payment Mandate**
```
1. Agent calls: MandateStorage.store_payment_mandate(
     mandate_id="payment_agent_did:key:",
     cart_mandate_id="cart_agent_did:key:",
     amount=899,
     modality="human_present",
     credential_ref="visa_4111"
   )

2. Function inserts into database:
   INSERT INTO payment_mandates (
     id, cart_mandate_id, modality, amount, credential_ref, is_valid
   ) VALUES (
     'payment_agent_did:key:',
     'cart_agent_did:key:',
     'human_present',
     899,
     'visa_4111',
     True
   )

3. Payment mandate stored successfully
```

**Sub-step 3.1.7: Return Payment Mandate**
```
payment_mandate = {
  "mandate_id": "payment_agent_did:key:",
  "type": "payment",
  "cart_mandate_id": "cart_agent_did:key:",
  "user_id": "did:key:z6MkUser123...",
  "agent_did": "did:key:z6MkAgent456...",
  "amount": 899,
  "currency": "USD",
  "modality": "human_present",
  "credential_ref": "visa_4111",
  "created_at": "2024-01-15T10:30:05Z",
  "signature": {
    "agent": "304502210098a7b6c5d4...",
    "algorithm": "ECDSA-P256-SHA256",
    "note": "Agent signs with its own DID"
  }
}

Agent stores payment_mandate_id in state
```

**Key Points:**
- ✅ Cart mandate verified to exist
- ✅ Payment modality determined
- ✅ Agent signs payment mandate
- ✅ Payment mandate stored in database
- ⚠️ Shopping agent completes here
- ⚠️ Fraud/payment processing happens AFTER in A2A chain (see Phase 5)

---

## PHASE 4: SHOPPING AGENT COMPLETION

### Step 4.1: Complete Shopping Agent Workflow
**File:** `app/agent/langgraph_agent.py` → `complete_transaction()`

**What Happens:**
```
1. Agent generates temporary transaction ID:
   transaction_id = f"txn_agent_{user_id[:8]}"
   Example: "txn_agent_did:key:"

2. Agent logs completion:
   logger.info("✓ Shopping agent workflow completed")
   logger.info(f"  Transaction ID: {transaction_id}")
   logger.info(f"  Product: Dell XPS 13 Laptop")
   logger.info(f"  Amount: $899")
   logger.info(f"  User: did:key:z6MkUser123...")

3. Agent updates state:
   state['transaction_id'] = transaction_id
   state['status'] = "completed"

4. Agent adds step to results:
   state['steps'].append({
     "step": "complete_transaction",
     "result": "Shopping agent workflow completed",
     "transaction_id": transaction_id,
     "status": "success"
   })
```

**Key Points:**
- ✅ Temporary transaction ID generated
- ✅ Shopping agent status set to "completed"
- ⚠️ Shopping agent workflow ends here
- ⚠️ This is NOT the final transaction - just Shopping Agent completing
- ⚠️ Real transaction happens in Phase 5 (A2A chain)
- ⚠️ Real transaction ID comes from Global Payments API
- ❌ NO Transaction table record created

---

### Step 4.2: Return Shopping Agent State to Orchestrator
**File:** `app/agent/langgraph_agent.py` → `run_shopping_agent()`

**What Happens:**
```
1. Shopping agent workflow completes

2. Final state returned:
   {
     "user_id": "did:key:z6MkUser123...",
     "intent": "Buy laptop under $1000",
     "max_price": 1000,
     "auto_approve": false,
     
     "parsed_intent": {
       "product_type": "laptop",
       "key_features": ["high performance", "portable"],
       "price_range": {"min": 500, "max": 1000}
     },
     
     "products_found": [
       {...3 products...}
     ],
     
     "selected_product": {
       "id": "prod_001",
       "name": "Dell XPS 13 Laptop",
       "price": 899,
       "rating": 4.7,
       "merchant": "merchant_demo_001"
     },
     
     "cart_mandate_id": "cart_agent_did:key:",
     "payment_mandate_id": "payment_agent_did:key:",
     "transaction_id": "txn_agent_did:key:",
     
     "status": "completed",
     
     "steps": [
       {
         "step": "interpret_intent",
         "result": {...},
         "status": "success"
       },
       {
         "step": "search_products",
         "result": "Found 3 products",
         "products": [...],
         "status": "success"
       },
       {
         "step": "compare_and_select",
         "result": "Dell XPS 13 offers the best balance...",
         "selected": {...},
         "status": "success"
       },
       {
         "step": "create_cart_mandate",
         "result": "Cart mandate with VC: Dell XPS 13 Laptop",
         "cart_id": "cart_agent_did:key:",
         "mandate": {...full cart mandate...},
         "vc_presented": true,
         "status": "success"
       },
       {
         "step": "create_payment_mandate",
         "result": "Payment mandate signed by agent for $899",
         "payment_id": "payment_agent_did:key:",
         "mandate": {...full payment mandate...},
         "modality": "human_present",
         "status": "success"
       },
       {
         "step": "complete_transaction",
         "result": "Transaction completed successfully",
         "transaction_id": "txn_agent_did:key:",
         "status": "success"
       }
     ],
     
     "error": ""
   }

3. Shopping agent returns state to orchestrator

4. Orchestrator receives shopping agent result

⚠️ IMPORTANT: Shopping agent is now complete, but transaction is NOT complete!
   - Cart mandate created ✅
   - Payment mandate created ✅
   - But NO payment authorization yet ❌
   - Orchestrator will now start A2A chain (Phase 5)
```

---

## PHASE 5: A2A MULTI-AGENT CHAIN (REAL TRANSACTION)

⚠️ **THIS IS WHERE THE REAL TRANSACTION HAPPENS**

Shopping Agent completed in Phase 4, but the actual payment authorization happens here through the A2A chain: Merchant → Fraud → Payment → Global Payments API.

---

## DATABASE STATE AFTER SHOPPING AGENT (Before A2A Chain)

```
cart_mandates table:
┌──────────────────────┬─────────────────────────┬──────────────────┬─────────────┬──────────────────┐
│ id                   │ user_id                 │ merchant_id      │ total_price │ merchant_signature│
├──────────────────────┼─────────────────────────┼──────────────────┼─────────────┼──────────────────┤
│ cart_agent_did:key:  │ did:key:z6MkUser123...  │ merchant_demo_001│ 899         │ 3045022100a1b2...│
└──────────────────────┴─────────────────────────┴──────────────────┴─────────────┴──────────────────┘

payment_mandates table:
┌──────────────────────┬──────────────────────┬────────────────┬────────┬────────────────┐
│ id                   │ cart_mandate_id      │ modality       │ amount │ credential_ref │
├──────────────────────┼──────────────────────┼────────────────┼────────┼────────────────┤
│ payment_agent_did:key│ cart_agent_did:key:  │ human_present  │ 899    │ visa_4111      │
└──────────────────────┴──────────────────────┴────────────────┴────────┴────────────────┘

transactions table:
(EMPTY - No transaction records stored!)
```

---

### Step 5.1: Orchestrator Sends A2A Message to Merchant Agent
**File:** `app/routes/multi_agent_a2a.py` → `orchestrate_with_a2a()`

**What Happens:**
```
1. Orchestrator receives shopping agent result

2. Orchestrator loads agent keys:
   - Shopping agent DID and private key
   - Merchant agent DID

3. Orchestrator creates A2A message:
   merchant_message = A2AMessaging.create_message(
     from_did=shopping_agent_did,
     to_did=merchant_agent_did,
     message_type="create_cart",
     body={
       "user_id": user_did,
       "merchant_id": "merchant_demo_001",
       "product_ids": ["prod_001"],
       "product_price": 899
     },
     private_key=shopping_agent_private_key
   )

4. Orchestrator sends HTTP POST to merchant agent:
   POST http://localhost:8000/api/v1/agents/merchant/receive
   Body: {"message": merchant_message}
   Timeout: 90 seconds (synchronous chain)

5. Orchestrator WAITS for response (synchronous)
```

### Step 5.2: Merchant Agent Receives and Verifies Shopping Agent
**File:** `app/routes/a2a_agents.py` → `merchant_agent_receive()`

**Sub-step 5.2.1: Verify Shopping Agent Identity**
```
1. Merchant agent receives A2A message from Shopping Agent

2. Extract sender DID from message:
   sender_did = message["from"]  # Shopping Agent's DID

3. Query database to verify sender exists:
   SELECT * FROM agents WHERE did = 'did:key:z6MkAgent456...'

4. If sender not found:
   ✗ ABORT: 401 "Unknown sender"
   ✗ Shopping Agent not registered in system

5. If sender found:
   ✓ Shopping Agent exists in database
   ✓ Retrieve Shopping Agent's public key
```

**Sub-step 5.2.2: Verify A2A Message Signature**
```
1. Load Shopping Agent's public key from database:
   sender_public_key = KeyManager.load_public_key(sender.public_key)

2. Verify message signature:
   A2AMessaging.verify_message(message, sender_public_key)

3. Function checks:
   ✓ Message has valid signature field
   ✓ Signature matches message body
   ✓ Signature created by Shopping Agent's private key
   ✓ Cryptographic verification passes

4. If signature invalid:
   ✗ ABORT: 401 "Invalid signature"
   ✗ Message was tampered with or not from claimed sender

5. If signature valid:
   ✓ Message authenticity confirmed
   ✓ Shopping Agent identity verified
   ✓ Proceed to process cart

⚠️ WHAT'S VERIFIED:
   ✓ Shopping Agent exists (registered in database)
   ✓ Message signature is cryptographically valid
   ✓ Message was signed by Shopping Agent's private key

⚠️ WHAT'S NOT VERIFIED:
   ✗ Shopping Agent's AgentCapabilityCredential (certification)
   ✗ Shopping Agent has "payment_authorization" capability
   ✗ Shopping Agent is certified by Agent Certification Authority
   
   In production, Merchant Agent should also verify Shopping Agent's
   AgentCapabilityCredential before trusting the cart mandate.
```

**Sub-step 5.2.3: Process Cart Creation (Merchant Agent Workflow)**
**File:** `app/agent/merchant_agent.py` → `run_merchant_agent()`

```
1. Extract cart data from A2A message body:
   - merchant_id: "merchant_demo_001"
   - product_ids: ["prod_001"]
   - user_id: "did:key:z6MkUser123..."
   - product_price: 899

2. Call merchant agent workflow:
   result = await run_merchant_agent(
     merchant_id="merchant_demo_001",
     product_ids=["prod_001"],
     user_id="did:key:z6MkUser123...",
     product_price=899
   )

3. Merchant Agent LangGraph Workflow (3 nodes):

   NODE 1: Check Pricing
   ----------------
   File: app/agent/merchant_agent.py → check_pricing()
   
   a. Merchant agent calls Vertex AI:
      Prompt: "Analyze pricing strategy for products: ['prod_001']
               Consider: market rates, competitor pricing, demand.
               Return JSON with: {product_id: {base_price, suggested_price, discount}}"
   
   b. Vertex AI returns pricing analysis:
      {
        "prod_001": {
          "base_price": 899,
          "suggested_price": 899,
          "discount": 0
        }
      }
   
   c. Store pricing in state
   d. Add step to results: "Pricing analyzed"
   
   NODE 2: Check Inventory
   ----------------
   File: app/agent/merchant_agent.py → check_inventory()
   
   a. Mock inventory check (no AI call):
      inventory = {
        "prod_001": {
          "available": True,
          "quantity": 50,
          "warehouse": "US-EAST-1"
        }
      }
   
   b. Store inventory in state
   c. Add step to results: "1 items in stock"
   
   NODE 3: Create Cart
   ----------------
   File: app/agent/merchant_agent.py → create_cart()
   
   a. Build cart items:
      items = [{
        "product_id": "prod_001",
        "price": 899,  ← Uses product_price from Shopping Agent
        "quantity": 1
      }]
   
   b. Calculate total:
      total = 899
   
   c. Create cart_data:
      cart_data = {
        "merchant_id": "merchant_demo_001",
        "user_id": "did:key:z6MkUser123...",
        "items": [{"product_id": "prod_001", "price": 899, "quantity": 1}],
        "total_price": 899,
        "created_at": "2024-01-15T10:30:00Z"
      }
   
   d. Store cart_data in state
   e. Set status = "completed"
   f. Add step to results: "Cart created: $899"

4. Merchant agent workflow returns:
   {
     "merchant_id": "merchant_demo_001",
     "action": "create_cart",
     "product_ids": ["prod_001"],
     "user_id": "did:key:z6MkUser123...",
     "product_price": 899,
     "pricing": {"prod_001": {"base_price": 899, "suggested_price": 899, "discount": 0}},
     "inventory": {"prod_001": {"available": True, "quantity": 50, "warehouse": "US-EAST-1"}},
     "cart_data": {
       "merchant_id": "merchant_demo_001",
       "user_id": "did:key:z6MkUser123...",
       "items": [{"product_id": "prod_001", "price": 899, "quantity": 1}],
       "total_price": 899,
       "created_at": "2024-01-15T10:30:00Z"
     },
     "status": "completed",
     "steps": [
       {"step": "check_pricing", "result": "Pricing analyzed", "status": "success"},
       {"step": "check_inventory", "result": "1 items in stock", "status": "success"},
       {"step": "create_cart", "result": "Cart created: $899", "status": "success"}
     ]
   }

⚠️ KEY POINTS:
   ✅ Merchant Agent uses LangGraph workflow (3 nodes)
   ✅ Pricing analysis uses Vertex AI
   ✅ Inventory check is mocked (no real inventory system)
   ✅ Cart creation uses product_price from Shopping Agent
   ✅ No database writes (cart_data only in memory)
   ✅ Workflow returns cart_data to A2A handler
```

**Sub-step 5.2.4: Load Merchant Agent Keys**
```
1. Merchant agent loads its own keys:
   merchant_keys = load_agent_keys("system_merchant_agent")
   File: app/agent/agent_key_loader.py

2. Function queries database:
   SELECT * FROM agents WHERE agent_id = 'system_merchant_agent'

3. Function decrypts private key from database

4. Returns:
   {
     "agent_did": "did:key:z6MkMerchantAgent...",
     "private_key": <EC Private Key object>,
     "public_key": "-----BEGIN PUBLIC KEY-----..."
   }

✅ PURPOSE: Merchant Agent needs its private key to SIGN the A2A message to Fraud Agent
```

**Sub-step 5.2.5: Forward to Fraud Agent**
```
1. Merchant agent creates A2A message to fraud agent:
   fraud_message = A2AMessaging.create_message(
     from_did=merchant_agent_did,
     to_did=fraud_agent_did,
     message_type="check_fraud",
     body={
       "cart_data": {...},
       "user_id": user_did,
       "merchant_id": "merchant_demo_001",
       "amount": 899
     },
     private_key=merchant_agent_private_key
   )

5. Merchant agent sends HTTP POST to fraud agent (SYNCHRONOUS):
   POST http://localhost:8000/api/v1/agents/fraud/receive
   Timeout: 60 seconds

6. Merchant agent WAITS for fraud response
```

### Step 5.3: Fraud Agent Receives and Verifies Merchant Agent
**File:** `app/routes/a2a_agents.py` → `fraud_agent_receive()`

**Sub-step 5.3.1: Verify Merchant Agent Identity and Signature**
```
1. Fraud agent receives A2A message from Merchant Agent

2. Query database to verify sender exists:
   SELECT * FROM agents WHERE did = message["from"]

3. If sender not found:
   ✗ ABORT: 401 "Unknown sender"

4. Load Merchant Agent's public key and verify signature:
   A2AMessaging.verify_message(message, sender_public_key)

5. If signature invalid:
   ✗ ABORT: 401 "Invalid signature"

6. If verification passes:
   ✓ Merchant Agent identity verified
   ✓ Message signature valid
   ✓ Proceed to fraud detection

⚠️ WHAT'S VERIFIED:
   ✓ Merchant Agent exists in database
   ✓ Message signature is cryptographically valid

⚠️ WHAT'S NOT VERIFIED:
   ✗ Merchant Agent's AgentCapabilityCredential
```

**Sub-step 5.3.2: Run Fraud Detection (Fraud Agent Workflow)**
**File:** `app/agent/fraud_agent.py` → `run_fraud_agent()`

```
1. Extract fraud check data from A2A message body:
   - transaction_id: "txn_did:key:"
   - user_id: "did:key:z6MkUser123..."
   - merchant_id: "merchant_demo_001"
   - amount: 899
   - modality: "human_present"

2. Call fraud agent workflow:
   result = await run_fraud_agent(
     transaction_id="txn_did:key:",
     user_id="did:key:z6MkUser123...",
     merchant_id="merchant_demo_001",
     amount=899,
     modality="human_present"
   )

3. Fraud Agent LangGraph Workflow (3 nodes):

   NODE 1: Analyze Behavior
   ----------------
   File: app/agent/fraud_agent.py → analyze_behavior()
   
   a. Fraud agent calls Vertex AI:
      Prompt: "Analyze this transaction for fraud risk:
               User: did:key:z6MkUser123...
               Amount: $899
               Modality: human_present
               History: 0 past transactions
               Return JSON with: {risk_score: 0-1, factors: [list of concerns]}"
   
   b. Vertex AI returns risk analysis:
      {
        "risk_score": 0.1,
        "factors": ["New user", "First transaction"]
      }
   
   c. Store risk_score and risk_factors in state
   d. Add step to results: "Risk: 0.1"
   
   NODE 2: Check Patterns
   ----------------
   File: app/agent/fraud_agent.py → check_patterns()
   
   a. Check for known fraud patterns:
      - High amount check: if amount > $500 → add 0.15 to risk_score
      - Modality check: if human_not_present → add 0.05 to risk_score
      - New user check: if no history → add 0.05 to risk_score
   
   b. In our example:
      - Amount $899 > $500 → risk_score += 0.15 (now 0.25)
      - Modality is human_present → no change
      - No user history → risk_score += 0.05 (now 0.30)
   
   c. Update risk_factors:
      risk_factors = ["New user", "First transaction", "High transaction amount", "New user - no history"]
   
   d. Store updated risk_score and risk_factors
   e. Add step to results: "3 patterns found"
   
   NODE 3: Make Decision
   ----------------
   File: app/agent/fraud_agent.py → make_decision()
   
   a. Get fraud threshold from environment:
      threshold = 0.7 (from FRAUD_THRESHOLD env var)
   
   b. Compare risk_score to threshold:
      if risk_score (0.30) < threshold (0.7):
        recommendation = "APPROVE"
        status = "approved"
      else:
        recommendation = "REVIEW"
        status = "flagged"
   
   c. In our example:
      risk_score = 0.30 < 0.7 → APPROVE
   
   d. Log audit trail:
      AuditLogger.log(
        action="fraud_check_completed",
        entity_type="transaction",
        entity_id="txn_did:key:",
        details={
          "recommendation": "APPROVE",
          "risk_score": 0.30,
          "risk_factors": [...],
          "user_id": "did:key:z6MkUser123...",
          "amount": 899
        }
      )
   
   e. Store recommendation and status
   f. Add step to results: "APPROVE (score: 0.30)"

4. Fraud agent workflow returns:
   {
     "transaction_id": "txn_did:key:",
     "user_id": "did:key:z6MkUser123...",
     "merchant_id": "merchant_demo_001",
     "amount": 899,
     "modality": "human_present",
     "cart_mandate_id": null,
     "user_history": [],
     "risk_score": 0.30,
     "risk_factors": ["New user", "First transaction", "High transaction amount", "New user - no history"],
     "recommendation": "APPROVE",
     "status": "approved",
     "steps": [
       {"step": "analyze_behavior", "result": "Risk: 0.30", "status": "success"},
       {"step": "check_patterns", "result": "3 patterns found", "status": "success"},
       {"step": "make_decision", "result": "APPROVE (score: 0.30)", "status": "success"}
     ]
   }

5. If DECLINED (risk_score >= 0.7):
   ✗ Return error to Merchant Agent
   ✗ Transaction blocked
   ✗ No forwarding to Payment Agent

⚠️ KEY POINTS:
   ✅ Fraud Agent uses LangGraph workflow (3 nodes)
   ✅ Behavior analysis uses Vertex AI
   ✅ Pattern checking uses rule-based logic
   ✅ Decision based on threshold (0.7)
   ✅ Audit trail logged to database
   ✅ No database writes for fraud results (only audit log)
   ✅ Workflow returns decision to A2A handler
```

**Sub-step 5.3.3: Load Fraud Agent Keys**
```
1. Fraud agent loads its own keys:
   fraud_keys = load_agent_keys("system_fraud_agent")
   File: app/agent/agent_key_loader.py

2. Function queries database:
   SELECT * FROM agents WHERE agent_id = 'system_fraud_agent'

3. Function decrypts private key from database

4. Returns:
   {
     "agent_did": "did:key:z6MkFraudAgent...",
     "private_key": <EC Private Key object>,
     "public_key": "-----BEGIN PUBLIC KEY-----..."
   }

✅ PURPOSE: Fraud Agent needs its private key to SIGN the A2A message to Payment Agent
```

**Sub-step 5.3.4: Forward to Payment Agent (if APPROVED)**
```
1. If APPROVED, fraud agent creates A2A message to payment agent:
   payment_message = A2AMessaging.create_message(
     from_did=fraud_agent_did,
     to_did=payment_agent_did,
     message_type="authorize_payment",
     body={
       "transaction_id": "txn_test",
       "amount": 899,
       "user_id": user_did,
       "merchant_id": "merchant_demo_001",
       "fraud_approved": True
     },
     private_key=fraud_agent_private_key
   )

4. Fraud agent sends HTTP POST to payment agent (SYNCHRONOUS):
   POST http://localhost:8000/api/v1/agents/payment/receive
   Timeout: 60 seconds

5. Fraud agent WAITS for payment response
```

### Step 5.4: Payment Agent Receives and Verifies Fraud Agent
**File:** `app/routes/a2a_agents.py` → `payment_agent_receive()`
**File:** `app/agent/payment_network_agent.py` → `run_payment_network_agent()`

**Sub-step 5.4.1: Verify Fraud Agent Identity and Signature**
```
1. Payment agent receives A2A message from Fraud Agent

2. Query database to verify sender exists:
   SELECT * FROM agents WHERE did = message["from"]

3. If sender not found:
   ✗ ABORT: 401 "Unknown sender"

4. Load Fraud Agent's public key and verify signature:
   A2AMessaging.verify_message(message, sender_public_key)

5. If signature invalid:
   ✗ ABORT: 401 "Invalid signature"

6. If verification passes:
   ✓ Fraud Agent identity verified
   ✓ Message signature valid
   ✓ Proceed to payment processing

⚠️ WHAT'S VERIFIED:
   ✓ Fraud Agent exists in database
   ✓ Message signature is cryptographically valid

⚠️ WHAT'S NOT VERIFIED:
   ✗ Fraud Agent's AgentCapabilityCredential
```

**Sub-step 5.4.2: Process Payment (Payment Network Agent Workflow)**
**File:** `app/agent/payment_network_agent.py` → `run_payment_network_agent()`

```
1. Extract payment data from A2A message body:
   - transaction_id: "txn_test"
   - amount: 899
   - user_id: "did:key:z6MkUser123..."
   - merchant_id: "merchant_demo_001"
   - fraud_approved: True

2. Call payment network agent workflow:
   result = await run_payment_network_agent(
     transaction_id="txn_test",
     amount=899,
     currency="USD",
     credential_ref="visa_4111",
     merchant_id="merchant_demo_001",
     product_name="Dell XPS 13 Laptop",
     product_id="prod_001"
   )

3. Payment Network Agent LangGraph Workflow (3 nodes):

   NODE 1: Route to Network
   ----------------
   File: app/agent/payment_network_agent.py → route_network()
   
   a. Identify card network from credential_ref:
      credential = "visa_4111".lower()
      if 'visa' in credential → card_network = 'VISA'
      elif 'mastercard' in credential → card_network = 'Mastercard'
      elif 'amex' in credential → card_network = 'Amex'
      else → card_network = 'VISA' (default)
   
   b. In our example:
      card_network = 'VISA'
   
   c. Select processor:
      processor = 'Global Payments'
      endpoint = "https://stagegw.transnox.com/servlets/Transnox_API_server"
   
   d. Create routing decision:
      routing_decision = {
        "card_network": "VISA",
        "processor": "Global Payments",
        "endpoint": "https://stagegw.transnox.com/...",
        "reason": "Card type: VISA, Processor handles network routing"
      }
   
   e. Store network, endpoint, routing_decision in state
   f. Add step to results: "Routed to Global Payments (Card: VISA)"
   
   NODE 2: Optimize Routing
   ----------------
   File: app/agent/payment_network_agent.py → optimize_routing()
   
   a. Payment agent calls Vertex AI:
      Prompt: "Analyze payment routing optimization:
               Network: VISA
               Amount: $899
               Currency: USD
               Consider: transaction fees, success rates, processing time.
               Return JSON with: {optimized: bool, alternative_network: string, reason: string}"
   
   b. Vertex AI returns optimization analysis:
      {
        "optimized": false,
        "alternative_network": null,
        "reason": "Current routing is optimal for VISA transactions"
      }
   
   c. If optimization suggests alternative:
      - Log suggestion
      - Add to routing_decision['optimization']
   
   d. In our example: No optimization needed
   e. Add step to results: "Routing optimized"
   
   NODE 3: Authorize Payment
   ----------------
   File: app/agent/payment_network_agent.py → authorize_payment()
   
   a. Verify payment mandate exists (optional check):
      if payment_mandate_id provided:
        MandateStorage.verify_payment_mandate_exists(payment_mandate_id)
   
   b. Call REAL Global Payments API:
      File: app/services/global_payments.py → authorize_sale()
      
      global_payments.authorize_sale(
        amount=899,
        currency="USD",
        card_number="4111111111111111",  # Test card
        exp_month="12",
        exp_year="25",
        cvv="123",
        product_name="Dell XPS 13 Laptop",
        product_code="prod_001",
        quantity=1,
        tax_rate=0.01  # 1% tax
      )
   
   c. Global Payments API call:
      POST https://stagegw.transnox.com/servlets/Transnox_API_server
      Headers: {
        "X-GP-Version": "2021-03-22",
        "Authorization": "Bearer <API_KEY>"
      }
      Body: {
        "account_name": "transaction_processing",
        "type": "SALE",
        "channel": "CNP",
        "amount": "89900",  # cents (899 * 100)
        "currency": "USD",
        "reference": "txn_test",
        "payment_method": {
          "name": "Jane Doe",
          "entry_mode": "ECOM",
          "card": {
            "number": "4111111111111111",
            "expiry_month": "12",
            "expiry_year": "25"
          }
        }
      }
   
   d. Global Payments returns REAL authorization:
      {
        "id": "TRN_70774895",
        "status": "CAPTURED",
        "amount": "89900",
        "currency": "USD",
        "reference": "txn_test",
        "payment_method": {
          "result": "00",
          "message": "APPROVAL",
          "card": {
            "brand": "VISA",
            "authcode": "TAS336"
          }
        }
      }
   
   e. Parse Global Payments response:
      if gp_result['success']:
        authorization_result = {
          "network": "VISA",
          "authorization_code": "TAS336",
          "transaction_id": "70774895",
          "status": "CAPTURED",
          "processor_response": "00"
        }
        status = "authorized"
      else:
        authorization_result = {
          "network": "VISA",
          "status": "declined",
          "error": gp_result['error']
        }
        status = "declined"
   
   f. Log audit trail:
      AuditLogger.log(
        action="payment_authorized",
        entity_type="transaction",
        entity_id="txn_test",
        details={
          "amount": 899,
          "network": "VISA",
          "authorization_code": "TAS336",
          "merchant_id": "merchant_demo_001"
        }
      )
   
   g. Store authorization_result and status
   h. Add step to results: "Status: authorized"

4. Payment network agent workflow returns:
   {
     "transaction_id": "txn_test",
     "amount": 899,
     "currency": "USD",
     "credential_ref": "visa_4111",
     "merchant_id": "merchant_demo_001",
     "product_name": "Dell XPS 13 Laptop",
     "product_id": "prod_001",
     "payment_mandate_id": null,
     "network": "VISA",
     "endpoint": "https://stagegw.transnox.com/...",
     "routing_decision": {
       "card_network": "VISA",
       "processor": "Global Payments",
       "endpoint": "https://stagegw.transnox.com/...",
       "reason": "Card type: VISA, Processor handles network routing"
     },
     "authorization_result": {
       "network": "VISA",
       "authorization_code": "TAS336",
       "transaction_id": "70774895",
       "status": "CAPTURED",
       "processor_response": "00"
     },
     "status": "authorized",
     "steps": [
       {"step": "route_to_processor", "result": "Routed to Global Payments (Card: VISA)", "status": "success"},
       {"step": "optimize_routing", "result": "Routing optimized", "status": "success"},
       {"step": "authorize_payment", "result": "Status: authorized", "status": "success"}
     ]
   }

5. Payment agent (A2A handler) returns to fraud agent:
   {
     "status": "authorized",
     "authorization": {
       "authCode": "TAS336",
       "transactionID": "70774895",
       "amount": 899
     },
     "network": "VISA"
   }

⚠️ KEY POINTS:
   ✅ Payment Network Agent uses LangGraph workflow (3 nodes)
   ✅ Network routing identifies card type (VISA/Mastercard/Amex)
   ✅ Routing optimization uses Vertex AI
   ✅ Authorization calls REAL Global Payments API
   ✅ Real transaction ID returned from Global Payments
   ✅ Audit trail logged to database
   ✅ No database writes for payment results (only audit log)
   ✅ Workflow returns authorization to A2A handler
   ✅ This is the ONLY agent that calls external payment API
```

### Step 5.5: Response Bubbles Back Up Chain

**What Happens:**
```
1. Payment agent → Fraud agent:
   {
     "status": "authorized",
     "authorization": {"authCode": "TAS336", "transactionID": "70774895"}
   }

2. Fraud agent → Merchant agent:
   {
     "status": "approved",
     "risk_score": 0.15,
     "payment_result": {
       "status": "authorized",
       "authorization": {"authCode": "TAS336", "transactionID": "70774895"}
     }
   }

3. Merchant agent → Orchestrator:
   {
     "status": "cart_created",
     "cart_data": {...},
     "fraud_result": {
       "status": "approved",
       "risk_score": 0.15,
       "payment_result": {
         "status": "authorized",
         "authorization": {"authCode": "TAS336", "transactionID": "70774895"}
       }
     }
   }

4. Orchestrator extracts REAL transaction ID:
   txn_id = merchant_result['fraud_result']['payment_result']['authorization']['transactionID']
   auth_code = merchant_result['fraud_result']['payment_result']['authorization']['authCode']
   
   Result: txn_id = "70774895", auth_code = "TAS336"

5. Orchestrator returns to user:
   {
     "status": "completed",
     "final_result": {
       "product": "Dell XPS 13 Laptop",
       "price": 899,
       "order_number": "70774895",  ← REAL transaction ID from Global Payments
       "authorization_code": "TAS336",
       "a2a_chain": "Shopping → Merchant → Fraud → Payment"
     }
   }
```

**Key Points:**
- ✅ Full A2A communication chain implemented
- ✅ Synchronous chain (orchestrator waits for completion)
- ✅ Real fraud detection with risk scoring
- ✅ Real Global Payments API integration
- ✅ Real transaction ID and auth code returned
- ✅ 90-second timeout to accommodate full chain
- ⚠️ Chain is synchronous (not fire-and-forget)

---

## WHAT IS NOT IMPLEMENTED

### ❌ Transaction Storage
- No Transaction table record created
- Transaction ID from Global Payments not stored in database
- No transaction history in local database
- No audit trail of completed transactions in DB
- Transaction data only returned in API response

---

## SUMMARY: WHAT ACTUALLY HAPPENS

```
1. User Registration (ONE-TIME)
   ✓ User gets DID and keys
   ❌ NO VC auto-created (changed!)
   ✓ User must visit Agent Marketplace next

1.5. Agent Marketplace Authorization (USER-INITIATED)
   ✓ User browses available agents
   ✓ User selects agent and sets custom limits
   ✓ User authorizes agent (creates VC)
   ✓ VC stored in database
   ✓ Old authorizations auto-revoked when re-authorizing

2. Merchant Registration (ONE-TIME)
   ✓ Merchant gets DID and keys
   ✓ MerchantCredential issued by Business Registry
   ✓ Proves merchant legitimacy

3. Agent Registration (ONE-TIME)
   ✓ Agent gets DID and keys
   ✓ AgentCapabilityCredential issued by Cert Authority
   ✓ Proves agent is certified

4. Shopping Transaction (COMPLETE FLOW)
   ✓ User sends intent to orchestrator
   ✓ Orchestrator auto-creates intent mandate (if not exists)
   ✓ Shopping agent verifies intent mandate (STEP 0)
   ✓ Shopping agent interprets intent with AI
   ✓ Shopping agent searches products with AI
   ✓ Shopping agent selects best product with AI
   ✓ Shopping agent verifies agent certification
   ✓ Shopping agent verifies user VC authorization
   ✓ Shopping agent verifies VC scope (amount, merchant, expiry)
   ✓ Shopping agent verifies merchant legitimacy
   ✓ Shopping agent creates cart mandate (signed by agent)
   ✓ Shopping agent creates payment mandate (signed by agent)
   ✓ Shopping agent returns to orchestrator
   ✓ Orchestrator sends A2A message to merchant agent
   ✓ Merchant agent forwards to fraud agent (A2A)
   ✓ Fraud agent runs risk assessment
   ✓ Fraud agent forwards to payment agent (A2A)
   ✓ Payment agent calls Global Payments API
   ✓ Global Payments authorizes transaction
   ✓ Response bubbles back: Payment → Fraud → Merchant → Orchestrator
   ✓ Orchestrator extracts real transaction ID
   ✓ User receives order confirmation with real transaction ID

5. What's Stored in Database
   ✓ Intent mandate (user-signed)
   ✓ Cart mandate (agent-signed)
   ✓ Payment mandate (agent-signed)
   ✗ Transaction record (NOT stored)
   ✗ Global Payments transaction ID (NOT stored)
   ✗ Authorization code (NOT stored)

6. What's NOT Implemented
   ✗ Transaction table/storage
   ✗ Order history persistence
   ✗ Async/webhook pattern (currently synchronous)
   ✗ Transaction status polling endpoint
   ✗ Refund/cancellation flow User sends intent (plain text)
   ✓ Agent verifies user DID exists
   ✓ AI interprets intent
   ✓ AI searches products
   ✓ AI selects best product
   ✓ Agent verifies agent certification
   ✓ Agent verifies merchant legitimacy
   ✓ Agent retrieves user's VC
   ✓ Agent verifies VC scope
   ✓ Agent signs cart mandate
   ✓ Cart mandate stored in database
   ✓ Agent signs payment mandate
   ✓ Payment mandate stored in database
   ✓ Transaction ID generated
   ✓ Response returned to user

5. What's Missing
   ✗ A2A communication
   ✗ Merchant agent interaction
   ✗ Fraud detection
   ✗ Payment network routing
   ✗ External payment processing
   ✗ Transaction database storage
```

---

## KEY SECURITY FEATURES THAT WORK

1. **VC-Based Authorization**
   - User pre-authorizes agent via VC
   - VC limits spending (maxAmount)
   - VC limits merchants (allowedMerchants)
   - VC has expiration (validUntil)

2. **Agent Certification**
   - Agent must have valid AgentCapabilityCredential
   - Must have "payment_authorization" capability
   - Issued by trusted Certification Authority

3. **Merchant Verification**
   - Merchant must have valid MerchantCredential
   - Issued by trusted Business Registry
   - Proves merchant is legitimate business

4. **Scope Enforcement**
   - Amount checked against VC maxAmount
   - Merchant checked against VC allowedMerchants
   - Expiration checked against VC validUntil

5. **Cryptographic Signatures**
   - Agent signs cart with ECDSA P-256
   - Agent signs payment with ECDSA P-256
   - All signatures verifiable with public keys

6. **Audit Trail**
   - Cart mandate stored in database
   - Payment mandate stored in database
   - All actions logged

**This is the ACTUAL implementation - simplified but secure!**
