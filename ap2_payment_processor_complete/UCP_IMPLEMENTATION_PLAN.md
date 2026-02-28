# UCP Implementation Plan for AP2 System

## Overview

This document outlines the plan to enhance the existing AP2 (Agent Payments Protocol) system with UCP (Universal Commerce Protocol) capabilities.

## Current State vs Target State

### Current State (AP2 Only)
```
User → Mandates → Shopping Agent → Merchant Agent → Payment
```
- AI-generated products
- Single merchant flow
- Agent-only commerce

### Target State (AP2 + UCP)
```
User → Mandates → Shopping Agent ↔ UCP Messages ↔ Real Merchants → Payment
```
- Real merchant integration
- Multi-merchant discovery
- Human + Agent commerce
- Price negotiation
- Order fulfillment tracking

---

## Phase 1: UCP Message Layer (Foundation)

**Duration**: 1-2 weeks

### 1.1 Define UCP Message Types

Create `app/ucp/message_types.py`:

```python
class UCPMessageType:
    # Discovery
    PRODUCT_INQUIRY = "ucp/product-inquiry/1.0"
    PRODUCT_OFFER = "ucp/product-offer/1.0"
    
    # Negotiation
    PRICE_PROPOSAL = "ucp/price-proposal/1.0"
    COUNTER_OFFER = "ucp/counter-offer/1.0"
    OFFER_ACCEPTANCE = "ucp/offer-acceptance/1.0"
    
    # Transaction
    ORDER_REQUEST = "ucp/order-request/1.0"
    ORDER_CONFIRMATION = "ucp/order-confirmation/1.0"
    PAYMENT_REQUEST = "ucp/payment-request/1.0"
    PAYMENT_CONFIRMATION = "ucp/payment-confirmation/1.0"
    
    # Fulfillment
    SHIPMENT_NOTIFICATION = "ucp/shipment/1.0"
    DELIVERY_CONFIRMATION = "ucp/delivery/1.0"
    
    # Dispute
    DISPUTE_CLAIM = "ucp/dispute-claim/1.0"
    DISPUTE_RESOLUTION = "ucp/dispute-resolution/1.0"
```

### 1.2 UCP Message Format

Create `app/ucp/messages.py`:

```python
class UCPMessage:
    """Universal Commerce Protocol Message"""
    
    @staticmethod
    def create_product_inquiry(from_did: str, to_did: str, query: dict):
        return {
            "id": f"ucp_{uuid.uuid4()}",
            "type": UCPMessageType.PRODUCT_INQUIRY,
            "from": from_did,
            "to": to_did,
            "created_time": datetime.utcnow().isoformat(),
            "body": {
                "query": query,  # {"category": "shoes", "max_price": 100}
                "preferences": query.get("preferences", {}),
                "constraints": query.get("constraints", {})
            }
        }
    
    @staticmethod
    def create_product_offer(from_did: str, to_did: str, products: list):
        return {
            "type": UCPMessageType.PRODUCT_OFFER,
            "from": from_did,
            "to": to_did,
            "body": {
                "products": products,
                "valid_until": (datetime.utcnow() + timedelta(hours=24)).isoformat(),
                "terms": {"currency": "USD", "payment_methods": ["card"]}
            }
        }
    
    @staticmethod
    def create_order_request(from_did: str, to_did: str, order_details: dict):
        return {
            "type": UCPMessageType.ORDER_REQUEST,
            "from": from_did,
            "to": to_did,
            "body": {
                "product_id": order_details["product_id"],
                "quantity": order_details["quantity"],
                "price": order_details["price"],
                "shipping_address": order_details["shipping_address"],
                "payment_method": order_details["payment_method"]
            }
        }
```

### 1.3 UCP Message Router

Create `app/ucp/router.py`:

```python
class UCPRouter:
    """Routes UCP messages to appropriate handlers"""
    
    @staticmethod
    async def route_message(message: dict):
        message_type = message.get("type")
        
        handlers = {
            UCPMessageType.PRODUCT_INQUIRY: handle_product_inquiry,
            UCPMessageType.ORDER_REQUEST: handle_order_request,
            UCPMessageType.PRICE_PROPOSAL: handle_price_proposal,
            UCPMessageType.DISPUTE_CLAIM: handle_dispute_claim
        }
        
        handler = handlers.get(message_type)
        if handler:
            return await handler(message)
        else:
            raise ValueError(f"Unknown UCP message type: {message_type}")
```

**Deliverables**:
- [ ] UCP message type definitions
- [ ] UCP message builders
- [ ] UCP message router
- [ ] Unit tests for message creation

---

## Phase 2: Merchant UCP Interface

**Duration**: 2-3 weeks

### 2.1 Merchant UCP Endpoint

Add to `app/routes/ucp_merchant.py`:

```python
@router.post("/ucp/merchant/receive")
async def merchant_ucp_receive(message: UCPMessage):
    """Merchant receives UCP messages"""
    
    if message.type == UCPMessageType.PRODUCT_INQUIRY:
        # Search inventory based on query
        products = search_inventory(message.body["query"])
        
        # Send UCP product offer
        offer = UCPMessage.create_product_offer(
            from_did=merchant_did,
            to_did=message.from_did,
            products=products
        )
        return offer
    
    elif message.type == UCPMessageType.ORDER_REQUEST:
        # Process order
        order = create_order(message.body)
        
        # Send UCP order confirmation
        confirmation = UCPMessage.create_order_confirmation(
            order_id=order.id,
            estimated_delivery=order.delivery_date
        )
        return confirmation
```

### 2.2 Merchant Registry

Create `app/ucp/merchant_registry.py`:

```python
class MerchantRegistry:
    """Registry of UCP-enabled merchants"""
    
    @staticmethod
    def register_merchant(merchant_data: dict):
        """Register merchant with UCP capabilities"""
        merchant = Merchant(
            merchant_id=merchant_data["merchant_id"],
            did=merchant_data["did"],
            business_name=merchant_data["business_name"],
            categories=merchant_data["categories"],
            ucp_enabled=True,
            ucp_endpoint=merchant_data["endpoint"]
        )
        db.add(merchant)
        db.commit()
        return merchant
    
    @staticmethod
    def discover_merchants(product_category: str) -> list:
        """Find merchants that sell product category"""
        return db.query(Merchant).filter(
            Merchant.categories.contains(product_category),
            Merchant.ucp_enabled == True
        ).all()
```

### 2.3 Merchant Inventory System

Create `app/ucp/inventory.py`:

```python
class InventoryManager:
    """Manages merchant product inventory"""
    
    @staticmethod
    def search_inventory(query: dict) -> list:
        """Search products based on UCP query"""
        filters = []
        
        if query.get("category"):
            filters.append(Product.category == query["category"])
        
        if query.get("max_price"):
            filters.append(Product.price <= query["max_price"])
        
        if query.get("features"):
            for feature in query["features"]:
                filters.append(Product.features.contains(feature))
        
        products = db.query(Product).filter(*filters).all()
        
        return [
            {
                "id": p.id,
                "name": p.name,
                "price": p.price,
                "rating": p.rating,
                "features": p.features,
                "merchant_id": p.merchant_id
            }
            for p in products
        ]
```

**Deliverables**:
- [ ] Merchant UCP endpoints
- [ ] Merchant registry with discovery
- [ ] Inventory management system
- [ ] Database schema updates
- [ ] API documentation

---

## Phase 3: Update Shopping Agent for UCP

**Duration**: 2-3 weeks

### 3.1 Modify Shopping Agent Search

Update `app/agent/langgraph_agent.py`:

```python
def search_products_ucp(state: ShoppingState) -> ShoppingState:
    """Search products using UCP instead of AI generation"""
    
    # Discover UCP merchants
    merchants = MerchantRegistry.discover_merchants(
        state['parsed_intent']['product_type']
    )
    
    logger.info(f"Found {len(merchants)} UCP merchants for {state['parsed_intent']['product_type']}")
    
    # Send UCP product inquiry to multiple merchants
    all_products = []
    for merchant in merchants:
        inquiry = UCPMessage.create_product_inquiry(
            from_did=shopping_agent_did,
            to_did=merchant.did,
            query={
                "category": state['parsed_intent']['product_type'],
                "max_price": state['max_price'],
                "features": state['parsed_intent']['key_features']
            }
        )
        
        # Sign with agent's key
        signed_inquiry = sign_didcomm_message(inquiry, agent_private_key)
        
        # Send via DIDComm
        try:
            response = await send_ucp_message(signed_inquiry, merchant.ucp_endpoint)
            
            if response.type == UCPMessageType.PRODUCT_OFFER:
                products = response.body['products']
                logger.info(f"Merchant {merchant.merchant_id} offered {len(products)} products")
                all_products.extend(products)
        except Exception as e:
            logger.error(f"Failed to get offer from {merchant.merchant_id}: {e}")
    
    state['products_found'] = all_products
    state['ucp_enabled'] = True
    return state
```

### 3.2 UCP Message Sender

Create `app/ucp/sender.py`:

```python
class UCPSender:
    """Sends UCP messages to merchants"""
    
    @staticmethod
    async def send_message(message: dict, endpoint: str, timeout: int = 30):
        """Send UCP message to merchant endpoint"""
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.post(
                endpoint,
                json=message,
                headers={"Content-Type": "application/json"}
            )
            
            if response.status_code == 200:
                return response.json()
            else:
                raise Exception(f"UCP message failed: {response.status_code}")
```

### 3.3 Update LangGraph Workflow

```python
# Replace AI product generation node with UCP query node
workflow.add_node("search", search_products_ucp)  # Instead of search_products_ai
```

**Deliverables**:
- [ ] UCP-enabled product search
- [ ] Multi-merchant query logic
- [ ] Response aggregation
- [ ] Fallback to AI if no UCP merchants
- [ ] Updated agent workflow

---

## Phase 4: Negotiation Layer (Optional)

**Duration**: 2 weeks

### 4.1 Price Negotiation

Create `app/ucp/negotiation.py`:

```python
class PriceNegotiator:
    """Handles price negotiation via UCP"""
    
    @staticmethod
    async def negotiate_price(agent_did: str, merchant_did: str, 
                             product_id: str, target_price: float,
                             max_rounds: int = 3):
        """Agent negotiates price with merchant"""
        
        current_round = 0
        
        while current_round < max_rounds:
            # Send price proposal
            proposal = UCPMessage.create_price_proposal(
                from_did=agent_did,
                to_did=merchant_did,
                product_id=product_id,
                proposed_price=target_price,
                round=current_round
            )
            
            response = await send_ucp_message(proposal, merchant_endpoint)
            
            if response.type == UCPMessageType.OFFER_ACCEPTANCE:
                # Merchant accepted
                return {
                    "success": True,
                    "final_price": target_price,
                    "rounds": current_round + 1
                }
            
            elif response.type == UCPMessageType.COUNTER_OFFER:
                # Merchant countered
                counter_price = response.body['counter_price']
                
                # Agent decides: accept or continue
                if counter_price <= target_price * 1.1:  # Within 10%
                    acceptance = UCPMessage.create_offer_acceptance(
                        offer_id=response.body['offer_id']
                    )
                    await send_ucp_message(acceptance, merchant_endpoint)
                    return {
                        "success": True,
                        "final_price": counter_price,
                        "rounds": current_round + 1
                    }
                else:
                    # Adjust target price for next round
                    target_price = (target_price + counter_price) / 2
            
            current_round += 1
        
        return {"success": False, "reason": "Max negotiation rounds reached"}
```

### 4.2 Negotiation Strategy

```python
class NegotiationStrategy:
    """AI-powered negotiation strategy"""
    
    @staticmethod
    def calculate_counter_offer(current_price: float, target_price: float, 
                               round: int, max_rounds: int) -> float:
        """Calculate counter offer using AI"""
        
        # Use Vertex AI to determine optimal counter
        prompt = f"""
        Negotiation context:
        - Current price: ${current_price}
        - Target price: ${target_price}
        - Round: {round}/{max_rounds}
        
        What counter-offer should the agent make?
        Return only a number.
        """
        
        response = model.generate_content(prompt)
        return float(response.text.strip())
```

**Deliverables**:
- [ ] Price negotiation protocol
- [ ] Multi-round negotiation logic
- [ ] AI-powered negotiation strategy
- [ ] Negotiation history tracking

---

## Phase 5: Human-to-Merchant UCP

**Duration**: 2 weeks

### 5.1 Direct User UCP Interface

Add to `app/routes/ucp_user.py`:

```python
@router.post("/ucp/user/send")
async def user_send_ucp(request: UserUCPRequest):
    """User sends UCP message directly (no agent)"""
    
    # Verify user DID
    user = get_user_by_did(request.user_did)
    if not user:
        raise HTTPException(404, "User not found")
    
    # Create UCP message based on type
    if request.message_type == "product_inquiry":
        message = UCPMessage.create_product_inquiry(
            from_did=request.user_did,
            to_did=request.merchant_did,
            query=request.query
        )
    
    elif request.message_type == "order_request":
        message = UCPMessage.create_order_request(
            from_did=request.user_did,
            to_did=request.merchant_did,
            order_details=request.order_details
        )
    
    # Sign with user's key
    signed = sign_didcomm_message(message, user.private_key)
    
    # Send to merchant
    merchant = get_merchant_by_did(request.merchant_did)
    response = await send_ucp_message(signed, merchant.ucp_endpoint)
    
    return response
```

### 5.2 Frontend UCP Interface

Add to `ap2_frontend_updated/ucp.html`:

```html
<div class="ucp-interface">
    <h2>Direct Merchant Communication (UCP)</h2>
    
    <select id="merchantSelect">
        <option value="">Select Merchant</option>
        <!-- Populated from merchant registry -->
    </select>
    
    <select id="messageType">
        <option value="product_inquiry">Product Inquiry</option>
        <option value="price_proposal">Price Proposal</option>
        <option value="order_request">Order Request</option>
    </select>
    
    <textarea id="messageBody" placeholder="Message details (JSON)"></textarea>
    
    <button onclick="sendUCPMessage()">Send UCP Message</button>
    
    <div id="ucpResponse"></div>
</div>
```

**Deliverables**:
- [ ] User UCP endpoints
- [ ] Frontend UCP interface
- [ ] Message history viewer
- [ ] Real-time UCP message updates

---

## Phase 6: Fulfillment & Tracking

**Duration**: 2 weeks

### 6.1 Order Fulfillment

Create `app/ucp/fulfillment.py`:

```python
class UCPFulfillment:
    """Handles order fulfillment via UCP"""
    
    @staticmethod
    async def notify_shipment(order_id: str, tracking_info: dict):
        """Merchant notifies shipment via UCP"""
        
        order = get_order(order_id)
        
        notification = {
            "type": UCPMessageType.SHIPMENT_NOTIFICATION,
            "from": order.merchant_did,
            "to": order.customer_did,
            "body": {
                "order_id": order_id,
                "tracking_number": tracking_info['tracking_number'],
                "carrier": tracking_info['carrier'],
                "estimated_delivery": tracking_info['eta'],
                "shipment_date": datetime.utcnow().isoformat()
            }
        }
        
        # Sign and send
        signed = sign_didcomm_message(notification, merchant_private_key)
        await send_ucp_message(signed, customer_endpoint)
        
        # Update order status
        order.status = "shipped"
        order.tracking_number = tracking_info['tracking_number']
        db.commit()
    
    @staticmethod
    async def confirm_delivery(order_id: str):
        """Customer confirms delivery via UCP"""
        
        order = get_order(order_id)
        
        confirmation = {
            "type": UCPMessageType.DELIVERY_CONFIRMATION,
            "from": order.customer_did,
            "to": order.merchant_did,
            "body": {
                "order_id": order_id,
                "delivery_date": datetime.utcnow().isoformat(),
                "condition": "good"
            }
        }
        
        signed = sign_didcomm_message(confirmation, customer_private_key)
        await send_ucp_message(signed, merchant_endpoint)
        
        # Update order status
        order.status = "delivered"
        order.delivered_at = datetime.utcnow()
        db.commit()
```

### 6.2 Tracking UI

Add to frontend:

```javascript
async function trackOrder(orderId) {
    const response = await fetch(`${API_URL}/ucp/orders/${orderId}/tracking`);
    const tracking = await response.json();
    
    displayTracking(tracking);
}

function displayTracking(tracking) {
    const timeline = tracking.events.map(event => `
        <div class="tracking-event">
            <span class="timestamp">${event.timestamp}</span>
            <span class="status">${event.status}</span>
            <span class="location">${event.location}</span>
        </div>
    `).join('');
    
    document.getElementById('trackingTimeline').innerHTML = timeline;
}
```

**Deliverables**:
- [ ] Shipment notification system
- [ ] Delivery confirmation
- [ ] Order tracking API
- [ ] Tracking UI component

---

## Phase 7: Dispute Resolution

**Duration**: 2 weeks

### 7.1 Dispute Handling

Create `app/ucp/disputes.py`:

```python
class DisputeManager:
    """Manages UCP disputes"""
    
    @staticmethod
    async def create_dispute(dispute_data: dict):
        """User/Agent creates dispute via UCP"""
        
        claim = {
            "type": UCPMessageType.DISPUTE_CLAIM,
            "from": dispute_data["claimant_did"],
            "to": dispute_data["respondent_did"],
            "body": {
                "order_id": dispute_data["order_id"],
                "claim_type": dispute_data["claim_type"],  # "not_received", "damaged", etc.
                "description": dispute_data["description"],
                "evidence": dispute_data["evidence"],
                "requested_resolution": dispute_data["resolution"],
                "amount": dispute_data.get("amount")
            }
        }
        
        # Store in dispute registry
        dispute = Dispute(
            id=str(uuid.uuid4()),
            order_id=dispute_data["order_id"],
            claimant_did=dispute_data["claimant_did"],
            respondent_did=dispute_data["respondent_did"],
            claim_type=dispute_data["claim_type"],
            status="open",
            created_at=datetime.utcnow()
        )
        db.add(dispute)
        db.commit()
        
        # Notify respondent
        signed = sign_didcomm_message(claim, claimant_private_key)
        await send_ucp_message(signed, respondent_endpoint)
        
        return {"dispute_id": dispute.id}
    
    @staticmethod
    async def resolve_dispute(dispute_id: str, resolution: dict):
        """Resolve dispute via UCP"""
        
        dispute = get_dispute(dispute_id)
        
        resolution_msg = {
            "type": UCPMessageType.DISPUTE_RESOLUTION,
            "from": dispute.respondent_did,
            "to": dispute.claimant_did,
            "body": {
                "dispute_id": dispute_id,
                "resolution_type": resolution["type"],  # "refund", "replacement", "partial_refund"
                "amount": resolution.get("amount"),
                "notes": resolution.get("notes")
            }
        }
        
        # Update dispute
        dispute.status = "resolved"
        dispute.resolution = resolution
        dispute.resolved_at = datetime.utcnow()
        db.commit()
        
        # Notify claimant
        signed = sign_didcomm_message(resolution_msg, respondent_private_key)
        await send_ucp_message(signed, claimant_endpoint)
```

**Deliverables**:
- [ ] Dispute creation API
- [ ] Dispute resolution workflow
- [ ] Evidence upload system
- [ ] Dispute UI dashboard

---

## Implementation Roadmap

### **Weeks 1-2: Foundation**
- [ ] Define UCP message types
- [ ] Create UCP message builders
- [ ] Add UCP routing layer
- [ ] Write unit tests

### **Weeks 3-5: Merchant Integration**
- [ ] Build merchant UCP endpoints
- [ ] Create merchant registry
- [ ] Add multi-merchant discovery
- [ ] Implement inventory system
- [ ] Database schema updates

### **Weeks 6-8: Agent Updates**
- [ ] Update shopping agent to use UCP
- [ ] Replace AI product generation with UCP queries
- [ ] Add merchant selection logic
- [ ] Implement response aggregation
- [ ] Add fallback mechanisms

### **Weeks 9-10: Negotiation (Optional)**
- [ ] Add price negotiation protocol
- [ ] Implement multi-round negotiation
- [ ] AI-powered negotiation strategy
- [ ] Negotiation history tracking

### **Weeks 11-12: Human Interface**
- [ ] Direct user-to-merchant UCP
- [ ] UCP message viewer in UI
- [ ] Negotiation UI
- [ ] Message history

### **Weeks 13-14: Fulfillment**
- [ ] Shipment notifications
- [ ] Delivery confirmations
- [ ] Order tracking API
- [ ] Tracking UI

### **Weeks 15-16: Disputes**
- [ ] Dispute creation
- [ ] Resolution workflow
- [ ] Evidence system
- [ ] Dispute dashboard

---

## Architecture Changes

### Before (AP2 Only)
```
Shopping Agent → Merchant Agent → Payment
     ↓
  AI generates products
```

### After (AP2 + UCP)
```
Shopping Agent → UCP Inquiry → Real Merchants (multiple)
                      ↓
                 UCP Offers
                      ↓
              Agent compares & selects
                      ↓
              UCP Order Request
                      ↓
              Merchant fulfills
                      ↓
              UCP Shipment Notification
                      ↓
              UCP Delivery Confirmation
```

---

## Key Benefits of Adding UCP

1. **Real Merchants**: Connect to actual sellers, not AI-generated products
2. **Multi-Merchant**: Agent queries multiple sellers, gets best deal
3. **Negotiation**: Agent can negotiate prices automatically
4. **Interoperability**: Any UCP-compliant merchant works
5. **Human Fallback**: Users can interact directly via UCP
6. **Fulfillment**: Track real shipments
7. **Disputes**: Handle issues via standard protocol
8. **Scalability**: Add merchants without code changes

---

## Minimal Viable UCP (Quick Start)

If you want to start small and iterate:

### Week 1: MVP
1. **Add UCP message types** (1 day)
2. **Create one UCP merchant endpoint** (2 days)
3. **Update shopping agent to query UCP merchant** (2 days)
4. **Test end-to-end flow** (1 day)

**Total: 1 week for MVP**

### What MVP Includes:
- Basic UCP message format
- Single merchant with product catalog
- Shopping agent queries merchant via UCP
- Returns real products instead of AI-generated

### What MVP Excludes:
- Multi-merchant discovery
- Price negotiation
- Fulfillment tracking
- Dispute resolution
- Human interface

Then iterate by adding one phase at a time based on priority.

---

## Testing Strategy

### Unit Tests
- UCP message creation
- Message routing
- Signature verification
- Inventory search

### Integration Tests
- Agent → Merchant UCP flow
- Multi-merchant discovery
- Negotiation rounds
- Order fulfillment

### End-to-End Tests
- Complete purchase via UCP
- Dispute creation and resolution
- Human direct purchase

---

## Database Schema Updates

### New Tables

```sql
-- UCP Merchants
CREATE TABLE ucp_merchants (
    id VARCHAR PRIMARY KEY,
    did VARCHAR UNIQUE NOT NULL,
    business_name VARCHAR,
    categories JSON,
    ucp_endpoint VARCHAR,
    ucp_enabled BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP
);

-- UCP Messages
CREATE TABLE ucp_messages (
    id VARCHAR PRIMARY KEY,
    message_type VARCHAR,
    from_did VARCHAR,
    to_did VARCHAR,
    body JSON,
    signature VARCHAR,
    created_at TIMESTAMP
);

-- Orders
CREATE TABLE orders (
    id VARCHAR PRIMARY KEY,
    customer_did VARCHAR,
    merchant_did VARCHAR,
    product_id VARCHAR,
    amount DECIMAL,
    status VARCHAR,
    tracking_number VARCHAR,
    created_at TIMESTAMP,
    delivered_at TIMESTAMP
);

-- Disputes
CREATE TABLE disputes (
    id VARCHAR PRIMARY KEY,
    order_id VARCHAR,
    claimant_did VARCHAR,
    respondent_did VARCHAR,
    claim_type VARCHAR,
    status VARCHAR,
    resolution JSON,
    created_at TIMESTAMP,
    resolved_at TIMESTAMP
);
```

---

## Success Metrics

### Phase 1-3 (Foundation + Merchant + Agent)
- [ ] UCP messages successfully created and routed
- [ ] At least 3 merchants registered
- [ ] Shopping agent queries merchants via UCP
- [ ] Real products returned instead of AI-generated

### Phase 4 (Negotiation)
- [ ] Successful price negotiation in <3 rounds
- [ ] 70%+ negotiation success rate

### Phase 5 (Human Interface)
- [ ] Users can send UCP messages directly
- [ ] Message history visible in UI

### Phase 6 (Fulfillment)
- [ ] Shipment notifications sent
- [ ] Order tracking works end-to-end

### Phase 7 (Disputes)
- [ ] Disputes created and resolved via UCP
- [ ] Evidence uploaded and reviewed

---

## Risk Mitigation

### Risk: Merchant adoption
**Mitigation**: Start with demo merchants, provide easy onboarding SDK

### Risk: UCP spec changes
**Mitigation**: Abstract UCP layer, easy to update message formats

### Risk: Performance with many merchants
**Mitigation**: Parallel queries, caching, timeout handling

### Risk: Backward compatibility
**Mitigation**: Keep AP2-only flow as fallback, gradual migration

---

## Next Steps

1. **Review this plan** with team
2. **Prioritize phases** based on business needs
3. **Start with MVP** (Week 1 plan above)
4. **Iterate** based on feedback
5. **Document** UCP integration for other developers

---

## Resources Needed

- **Backend Developer**: 1 FTE for 16 weeks
- **Frontend Developer**: 0.5 FTE for UI updates
- **QA Engineer**: 0.5 FTE for testing
- **DevOps**: Setup merchant sandbox environments

---

## Conclusion

Adding UCP to the existing AP2 system transforms it from an agent-only payment protocol to a universal commerce platform that supports:
- Real merchant integration
- Multi-party commerce
- Human + Agent interactions
- Complete order lifecycle
- Dispute resolution

The phased approach allows incremental delivery of value while maintaining the existing AP2 functionality.
