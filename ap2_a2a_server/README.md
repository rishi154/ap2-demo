## AP2 Standalone A2A Server

A lightweight, standalone Agent-to-Agent (A2A) communication server where agents can register dynamically and communicate with each other.

### Features

✅ **Dynamic Agent Registration** - Agents register themselves at runtime
✅ **Message Routing** - Routes A2A messages between agents
✅ **Agent Discovery** - Find agents by type or capability
✅ **Message Logging** - Track all A2A communications
✅ **RESTful API** - Simple HTTP-based interface
✅ **No Database Required** - In-memory registry (can be extended)

---

## Quick Start

### 1. Install Dependencies

```bash
cd ap2_a2a_server
pip install -r requirements.txt
```

### 2. Start A2A Server

```bash
python main.py
```

Server runs on: **http://localhost:9000**

### 3. Register an Agent

```bash
curl -X POST http://localhost:9000/agents/register \
  -H "Content-Type: application/json" \
  -d '{
    "agent_id": "shopping_agent",
    "agent_type": "shopping",
    "endpoint": "http://localhost:8001/receive",
    "did": "did:key:z6MkshoppingABC...",
    "public_key": "-----BEGIN PUBLIC KEY-----\n...",
    "capabilities": ["product_search", "price_comparison"]
  }'
```

### 4. Send A2A Message

```bash
curl -X POST http://localhost:9000/messages/send \
  -H "Content-Type: application/json" \
  -d '{
    "from_did": "did:key:z6MkuserXYZ...",
    "to_did": "did:key:z6MkshoppingABC...",
    "message_type": "search_product",
    "body": {"query": "shoes", "max_price": 100},
    "signature": "ecdsa_signature_here"
  }'
```

---

## API Endpoints

### Agent Management

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/agents/register` | Register new agent |
| GET | `/agents` | List all agents |
| GET | `/agents/{agent_id}` | Get agent details |
| DELETE | `/agents/{agent_id}` | Unregister agent |
| POST | `/agents/discover` | Discover agents by type/capability |

### Messaging

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/messages/send` | Send A2A message |
| GET | `/messages/log` | View message log |

### System

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/` | Server info |
| GET | `/health` | Health check |

---

## Creating Your Own Agent

### Step 1: Copy Template

```bash
cp agent_template.py my_agent.py
```

### Step 2: Customize

```python
AGENT_ID = "my_custom_agent"
AGENT_TYPE = "custom"
AGENT_PORT = 8001
AGENT_DID = "did:key:z6Mk..."  # Your DID
```

### Step 3: Implement Logic

```python
def process_request(data: dict):
    # Your agent logic here
    return {"result": "processed"}
```

### Step 4: Run Agent

```bash
python my_agent.py
```

Agent automatically registers with A2A server on startup!

---

## Example: Multi-Agent Flow

### Terminal 1: Start A2A Server
```bash
python main.py
# Running on http://localhost:9000
```

### Terminal 2: Start Shopping Agent
```bash
python shopping_agent.py
# Registers with A2A server
# Running on http://localhost:8001
```

### Terminal 3: Start Merchant Agent
```bash
python merchant_agent.py
# Registers with A2A server
# Running on http://localhost:8002
```

### Terminal 4: Send Message
```bash
curl -X POST http://localhost:9000/messages/send \
  -H "Content-Type: application/json" \
  -d '{
    "from_did": "did:key:user",
    "to_did": "did:key:shopping",
    "message_type": "find_product",
    "body": {"intent": "shoes"},
    "signature": "sig"
  }'
```

**Flow:**
1. A2A server receives message
2. Looks up agent with `to_did`
3. Forwards message to agent's endpoint
4. Agent processes and responds
5. Agent can send to next agent via A2A server

---

## Architecture

```
┌─────────────────────────────────────────┐
│     A2A Server (Port 9000)              │
│  ┌────────────────────────────────┐     │
│  │   Agent Registry               │     │
│  │  - shopping: localhost:8001    │     │
│  │  - merchant: localhost:8002    │     │
│  │  - fraud: localhost:8003       │     │
│  └────────────────────────────────┘     │
│  ┌────────────────────────────────┐     │
│  │   Message Router               │     │
│  │  - Verify sender               │     │
│  │  - Find recipient              │     │
│  │  - Forward message             │     │
│  └────────────────────────────────┘     │
└─────────────────────────────────────────┘
         │              │              │
         ▼              ▼              ▼
    ┌────────┐    ┌────────┐    ┌────────┐
    │Shopping│    │Merchant│    │ Fraud  │
    │ Agent  │    │ Agent  │    │ Agent  │
    │  8001  │    │  8002  │    │  8003  │
    └────────┘    └────────┘    └────────┘
```

---

## Benefits

### 1. **Decentralized**
- No single point of control
- Agents are independent services

### 2. **Dynamic**
- Agents register/unregister at runtime
- No hardcoded agent list

### 3. **Discoverable**
- Find agents by type or capability
- Service discovery built-in

### 4. **Scalable**
- Add agents without restarting server
- Each agent scales independently

### 5. **Simple**
- RESTful HTTP API
- No complex protocols required

---

## Integration with Existing AP2 System

### Option 1: Migrate Existing Agents

1. Extract each agent from `ap2_payment_processor_complete`
2. Wrap in FastAPI app using `agent_template.py`
3. Register with A2A server
4. Update to use A2A messaging

### Option 2: Hybrid Approach

1. Keep existing system as-is
2. Add A2A server alongside
3. Gradually migrate agents
4. Both systems coexist

### Option 3: Gateway Pattern

1. A2A server acts as gateway
2. Existing agents behind gateway
3. External agents use A2A
4. Internal agents use direct calls

---

## Production Considerations

### Security
- Add authentication (API keys, JWT)
- Verify message signatures
- Rate limiting
- HTTPS/TLS

### Persistence
- Add database for agent registry
- Store message history
- Agent health monitoring

### Scalability
- Add message queue (RabbitMQ, Kafka)
- Load balancing
- Agent clustering

### Monitoring
- Prometheus metrics
- Logging aggregation
- Distributed tracing

---

## Next Steps

1. **Start A2A Server**: `python main.py`
2. **Create Your First Agent**: Copy `agent_template.py`
3. **Register Agent**: Agent auto-registers on startup
4. **Send Messages**: Use `/messages/send` endpoint
5. **Monitor**: Check `/agents` and `/messages/log`

---

## Example Agents

See `examples/` folder for:
- `shopping_agent.py` - Product search agent
- `merchant_agent.py` - Inventory management agent
- `fraud_agent.py` - Fraud detection agent
- `payment_agent.py` - Payment processing agent

Each agent demonstrates:
- Registration with A2A server
- Receiving A2A messages
- Processing requests
- Forwarding to next agent

---

## Support

For questions or issues:
1. Check API docs: http://localhost:9000/docs
2. View agent registry: http://localhost:9000/agents
3. Check message log: http://localhost:9000/messages/log

---

## License

MIT License - Use freely in your AP2 implementations!
