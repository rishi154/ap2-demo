# Agent Workflows Summary

This document provides a quick reference for all agent workflows in the AP2 system.

---

## 1. Shopping Agent Workflow

**File:** `app/agent/langgraph_agent.py`  
**Type:** LangGraph StateGraph (6 nodes)  
**Purpose:** Interpret user intent, search products, create cart and payment mandates

### Nodes:
1. **verify_intent_mandate** - Verify user has valid intent mandate
2. **interpret_intent** - Parse natural language intent (Vertex AI)
3. **search_products** - Generate product listings (Vertex AI)
4. **compare_and_select** - Select best product (Vertex AI)
5. **create_cart_mandate** - Verify authorization, create cart mandate
6. **authorize_payment** - Create payment mandate
7. **complete_transaction** - Generate transaction ID

### Key Features:
- ✅ Uses Vertex AI for 3 steps (interpret, search, select)
- ✅ Verifies user authorization via VC
- ✅ Verifies merchant legitimacy
- ✅ Creates cart and payment mandates
- ✅ Stores mandates in database
- ✅ Loads agent keys to sign mandates

### Database Writes:
- Intent mandates (if auto-created)
- Cart mandates
- Payment mandates

---

## 2. Merchant Agent Workflow

**File:** `app/agent/merchant_agent.py`  
**Type:** LangGraph StateGraph (3 nodes)  
**Purpose:** Check pricing, verify inventory, create cart

### Nodes:
1. **check_pricing** - Analyze pricing strategy (Vertex AI)
2. **check_inventory** - Verify product availability (mocked)
3. **create_cart** - Build cart with items and total

### Key Features:
- ✅ Uses Vertex AI for pricing analysis
- ✅ Mock inventory check (no real inventory system)
- ✅ Uses product_price from Shopping Agent
- ✅ Creates cart_data structure
- ❌ No database writes (cart_data in memory only)
- ✅ Loads agent keys to sign A2A message to Fraud Agent

### Database Writes:
- None (cart_data only in memory)

---

## 3. Fraud Agent Workflow

**File:** `app/agent/fraud_agent.py`  
**Type:** LangGraph StateGraph (3 nodes)  
**Purpose:** Analyze transaction risk, detect fraud patterns, make approval decision

### Nodes:
1. **analyze_behavior** - Analyze user behavior patterns (Vertex AI)
2. **check_patterns** - Check for known fraud patterns (rule-based)
3. **make_decision** - Compare risk score to threshold, approve/decline

### Key Features:
- ✅ Uses Vertex AI for behavior analysis
- ✅ Rule-based pattern detection (high amount, new user, modality)
- ✅ Configurable fraud threshold (default 0.7)
- ✅ Audit trail logged to database
- ❌ No database writes for fraud results (only audit log)
- ✅ Loads agent keys to sign A2A message to Payment Agent

### Database Writes:
- Audit logs only

### Risk Factors Checked:
- High transaction amount (> $500)
- Autonomous agent transaction (human_not_present)
- New user with no history
- Cart mandate missing

---

## 4. Payment Network Agent Workflow

**File:** `app/agent/payment_network_agent.py`  
**Type:** LangGraph StateGraph (3 nodes)  
**Purpose:** Route to payment processor, optimize routing, authorize payment

### Nodes:
1. **route_network** - Identify card network and select processor
2. **optimize_routing** - Optimize routing based on fees/success rates (Vertex AI)
3. **authorize_payment** - Call Global Payments API for authorization

### Key Features:
- ✅ Identifies card network (VISA/Mastercard/Amex)
- ✅ Uses Vertex AI for routing optimization
- ✅ Calls REAL Global Payments API
- ✅ Returns real transaction ID and auth code
- ✅ Audit trail logged to database
- ❌ No database writes for payment results (only audit log)
- ❌ Does NOT load agent keys (last agent, doesn't forward)

### Database Writes:
- Audit logs only

### External API:
- **Global Payments API** (https://stagegw.transnox.com/...)
  - Real payment authorization
  - Real transaction IDs
  - Real auth codes

---

## Agent Communication Flow

```
User
  ↓
Shopping Agent (6 nodes)
  ↓ (A2A message signed by Shopping Agent)
Merchant Agent (3 nodes)
  ↓ (A2A message signed by Merchant Agent)
Fraud Agent (3 nodes)
  ↓ (A2A message signed by Fraud Agent)
Payment Network Agent (3 nodes)
  ↓ (HTTP call to external API)
Global Payments API
```

---

## Key Loading Pattern

| Agent | Loads Keys? | Purpose |
|-------|-------------|---------|
| Shopping Agent | ✅ Yes | Sign cart and payment mandates, sign A2A message |
| Merchant Agent | ✅ Yes | Sign A2A message to Fraud Agent |
| Fraud Agent | ✅ Yes | Sign A2A message to Payment Agent |
| Payment Network Agent | ❌ No | Last agent, doesn't forward to anyone |

---

## AI Usage Summary

| Agent | AI Calls | Purpose |
|-------|----------|---------|
| Shopping Agent | 3 | Interpret intent, search products, select product |
| Merchant Agent | 1 | Analyze pricing strategy |
| Fraud Agent | 1 | Analyze user behavior patterns |
| Payment Network Agent | 1 | Optimize payment routing |
| **Total** | **6** | **AI calls per transaction** |

---

## Database Writes Summary

| Agent | Writes To Database? | What Gets Written |
|-------|---------------------|-------------------|
| Shopping Agent | ✅ Yes | Intent mandates, cart mandates, payment mandates |
| Merchant Agent | ❌ No | Cart data only in memory |
| Fraud Agent | ✅ Yes (audit only) | Audit logs for fraud decisions |
| Payment Network Agent | ✅ Yes (audit only) | Audit logs for payment authorizations |

---

## Workflow Execution Times (Approximate)

| Agent | Nodes | AI Calls | Approx Time |
|-------|-------|----------|-------------|
| Shopping Agent | 6 | 3 | 10-15 seconds |
| Merchant Agent | 3 | 1 | 3-5 seconds |
| Fraud Agent | 3 | 1 | 3-5 seconds |
| Payment Network Agent | 3 | 1 + API call | 5-10 seconds |
| **Total** | **15** | **6 + 1 API** | **21-35 seconds** |

---

## LangGraph Workflow Pattern

All agents follow the same LangGraph pattern:

```python
from langgraph.graph import StateGraph, END

# 1. Define state
class AgentState(TypedDict):
    input_data: dict
    results: dict
    status: str
    steps: List[dict]

# 2. Define node functions
def node_1(state: AgentState) -> AgentState:
    # Process data
    # Update state
    return state

def node_2(state: AgentState) -> AgentState:
    # Process data
    # Update state
    return state

# 3. Create workflow
workflow = StateGraph(AgentState)
workflow.add_node("node1", node_1)
workflow.add_node("node2", node_2)
workflow.set_entry_point("node1")
workflow.add_edge("node1", "node2")
workflow.add_edge("node2", END)

# 4. Compile and run
agent = workflow.compile()
result = agent.invoke(initial_state)
```

---

## Error Handling

All agents follow consistent error handling:

1. **Validation Errors** - Return error in state, workflow continues or ends
2. **AI Call Failures** - Use fallback values, log error, continue
3. **Database Errors** - Log error, return error state
4. **External API Errors** - Log error, return declined status

---

## Logging Pattern

All agents use consistent logging:

```python
logger.info(f"[AGENT NAME] Starting workflow")
logger.info(f"[AGENT NAME] Node 1: Processing...")
logger.info(f"[AGENT NAME] Node 2: Processing...")
logger.info(f"[AGENT NAME] Completed: {status}")
```

---

## Testing Agents Individually

Each agent can be tested independently:

```python
# Shopping Agent
from app.agent.langgraph_agent import run_shopping_agent
result = await run_shopping_agent(
    user_did="did:key:z6Mk...",
    intent="Buy laptop under $1000",
    max_price=1000,
    auto_approve=False
)

# Merchant Agent
from app.agent.merchant_agent import run_merchant_agent
result = await run_merchant_agent(
    merchant_id="merchant_demo_001",
    product_ids=["prod_001"],
    user_id="did:key:z6Mk...",
    product_price=899
)

# Fraud Agent
from app.agent.fraud_agent import run_fraud_agent
result = await run_fraud_agent(
    transaction_id="txn_test",
    user_id="did:key:z6Mk...",
    merchant_id="merchant_demo_001",
    amount=899,
    modality="human_present"
)

# Payment Network Agent
from app.agent.payment_network_agent import run_payment_network_agent
result = await run_payment_network_agent(
    transaction_id="txn_test",
    amount=899,
    currency="USD",
    credential_ref="visa_4111",
    merchant_id="merchant_demo_001",
    product_name="Dell XPS 13 Laptop",
    product_id="prod_001"
)
```

---

## Summary

- **4 agents** with **15 total nodes**
- **6 AI calls** per transaction (Vertex AI)
- **1 external API call** (Global Payments)
- **3 agents** load keys for signing
- **1 agent** writes to database (Shopping Agent)
- **2 agents** write audit logs (Fraud, Payment Network)
- **Total execution time**: 21-35 seconds per transaction

All agents use LangGraph for workflow orchestration, Vertex AI for intelligent decision-making, and follow consistent patterns for error handling, logging, and state management.
