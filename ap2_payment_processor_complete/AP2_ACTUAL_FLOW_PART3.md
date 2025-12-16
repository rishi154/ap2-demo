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

## PHASE 4: TRANSACTION COMPLETION

### Step 4.1: Complete Transaction
**File:** `app/agent/langgraph_agent.py` → `complete_transaction()`

**What Happens:**
```
1. Agent generates transaction ID:
   transaction_id = f"txn_agent_{user_id[:8]}"
   Example: "txn_agent_did:key:"

2. Agent logs completion:
   logger.info("✓ Transaction completed successfully")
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
     "result": "Transaction completed successfully",
     "transaction_id": transaction_id,
     "status": "success"
   })
```

**Key Points:**
- ✅ Transaction ID generated (temporary)
- ✅ Status set to "completed"
- ⚠️ Shopping agent workflow ends here
- ⚠️ Real transaction ID comes from A2A chain (see Phase 5)
- ❌ NO Transaction table record in shopping agent

---

## PHASE 5: RETURN RESPONSE TO USER

### Step 5.1: Return Final State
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

3. API returns this to user
```

---

## FINAL DATABASE STATE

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

## PHASE 5: A2A MULTI-AGENT CHAIN (ORCHESTRATOR)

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

### Step 5.2: Merchant Agent → Fraud Agent (A2A)
**File:** `app/routes/a2a_agents.py` → `merchant_agent_receive()`

**What Happens:**
```
1. Merchant agent receives A2A message

2. Merchant agent verifies message signature

3. Merchant agent processes cart creation

4. Merchant agent creates A2A message to fraud agent:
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

### Step 5.3: Fraud Agent → Payment Agent (A2A)
**File:** `app/routes/a2a_agents.py` → `fraud_agent_receive()`

**What Happens:**
```
1. Fraud agent receives A2A message

2. Fraud agent runs fraud detection:
   - Calculates risk score (e.g., 0.15)
   - Checks modality (human_present = lower risk)
   - Makes decision: APPROVE or DECLINE

3. If APPROVED, fraud agent creates A2A message to payment agent:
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

### Step 5.4: Payment Agent → Global Payments API
**File:** `app/routes/a2a_agents.py` → `payment_agent_receive()`
**File:** `app/agent/payment_network_agent.py` → `run_payment_network_agent()`

**What Happens:**
```
1. Payment agent receives A2A message

2. Payment agent calls payment network agent:
   result = await run_payment_network_agent(
     transaction_id="txn_test",
     amount=899,
     currency="USD",
     credential_ref="visa_4111",
     merchant_id="merchant_demo_001",
     product_name="Dell XPS 13 Laptop",
     product_id="prod_001"
   )

3. Payment network agent calls REAL Global Payments API:
   POST https://apis.globalpay.com/ucp/transactions/charge
   Headers: {
     "X-GP-Version": "2021-03-22",
     "Authorization": "Bearer <API_KEY>"
   }
   Body: {
     "account_name": "transaction_processing",
     "type": "SALE",
     "channel": "CNP",
     "amount": "89900",  # cents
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

4. Global Payments returns REAL authorization:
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

5. Payment agent returns to fraud agent:
   {
     "status": "authorized",
     "authorization": {
       "authCode": "TAS336",
       "transactionID": "70774895",
       "amount": 899
     },
     "network": "visa"
   }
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
