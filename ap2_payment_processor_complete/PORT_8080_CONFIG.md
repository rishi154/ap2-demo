# Port 8080 Configuration

The AP2 Payment Processor has been configured to run on **port 8080** instead of the default port 8000.

## Changes Made

### 1. Backend Configuration (.env)
```bash
PORT=8080
```

### 2. Frontend Configuration (app.js)
```javascript
const API_URL = 'http://localhost:8080/api/v1';
```

### 3. Agent Marketplace (agent_marketplace.html)
```javascript
const API_BASE = 'http://localhost:8080';
```

### 4. A2A Orchestrator (multi_agent_a2a.py)
```python
from app.config import settings
# Uses: f"http://localhost:{settings.PORT}/api/v1/agents/merchant/receive"
```

### 5. A2A Agents (a2a_agents.py)
```python
from app.config import settings
# Uses: f"http://localhost:{settings.PORT}/api/v1/agents/fraud/receive"
# Uses: f"http://localhost:{settings.PORT}/api/v1/agents/payment/receive"
```

## How to Run

```bash
# Start the backend
python main.py
```

Server will start on: **http://localhost:8080**

## Access Points

- **Main Application**: http://localhost:8080
- **API Documentation**: http://localhost:8080/docs
- **Health Check**: http://localhost:8080/health
- **Agent Marketplace**: http://localhost:8080/agent_marketplace.html

## Verify Configuration

Check the startup logs:
```
INFO:     Uvicorn running on http://0.0.0.0:8080 (Press CTRL+C to quit)
```

## Troubleshooting

### Port Already in Use
If port 8080 is already in use, you can change it:

1. Edit `.env` file:
   ```bash
   PORT=8081
   ```

2. Update frontend files:
   - `app.js`: Change `localhost:8080` to `localhost:8081`
   - `agent_marketplace.html`: Change `localhost:8080` to `localhost:8081`

3. Restart server

### Check Port Availability (Windows)
```bash
netstat -ano | findstr :8080
```

If port is in use, kill the process:
```bash
taskkill /PID <process_id> /F
```

## Configuration Files Updated

- ✅ `.env` - Backend port configuration
- ✅ `app.js` - Frontend API URL
- ✅ `agent_marketplace.html` - Marketplace API URL
- ✅ `app/routes/multi_agent_a2a.py` - A2A orchestrator endpoints
- ✅ `app/routes/a2a_agents.py` - A2A agent-to-agent communication

All components are now configured to use port 8080 dynamically from settings.
