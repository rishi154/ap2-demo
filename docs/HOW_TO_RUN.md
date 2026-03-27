# How to Run AP2 Payment Processor

Complete step-by-step guide to set up and run the AP2 Payment Processor system.

---

## Prerequisites

- **Python 3.9+** installed
- **Google Cloud Project** with Vertex AI enabled
- **Global Payments credentials** (optional - system works without it)
- **Windows** (based on your system)

---

## Step 1: Install Python Dependencies

Open Command Prompt or PowerShell in the project directory:

```bash
cd c:\work\projects\ap2_payment_processor_complete
pip install -r requirements.txt
```

### Dependencies Installed:
- FastAPI (web framework)
- SQLAlchemy (database)
- Cryptography (ECDSA signatures)
- LangGraph (agent workflows)
- Google Cloud AI Platform (Vertex AI)
- HTTPX (HTTP client)

---

## Step 2: Configure Environment Variables

### Option A: Use Existing .env File

Check if `.env` file exists:
```bash
dir .env
```

If it exists, verify it has:
```bash
type .env
```

### Option B: Create New .env File

Copy from example:
```bash
copy .env.example .env
```

Edit `.env` file with your settings:

```bash
# Server Configuration
DEBUG=true
HOST=0.0.0.0
PORT=8080

# Database
DATABASE_URL=sqlite:///./ap2_processor.db

# Fraud Detection
FRAUD_THRESHOLD=0.7

# Google Cloud / Vertex AI (REQUIRED for AI features)
GOOGLE_PROJECT_ID=your-google-project-id
GOOGLE_LOCATION=us-central1
MODEL=gemini-2.0-flash-exp

# Global Payments (OPTIONAL - system works without it)
GLOBAL_PAYMENTS_TERMINAL_ID=your-terminal-id
GLOBAL_PAYMENTS_API_KEY=your-api-key
GLOBAL_PAYMENTS_GATEWAY_URL=https://stagegw.transnox.com/servlets/Transnox_API_server

# Tax Rate (for testing)
DEFAULT_TAX_RATE=0.01
```

### Important Notes:
- **GOOGLE_PROJECT_ID** is REQUIRED for AI agent features
- **Global Payments** credentials are optional (system will work without real payment processing)
- **FRAUD_THRESHOLD** controls fraud detection sensitivity (0.7 = 70% risk threshold)

---

## Step 3: Set Up Google Cloud Credentials

### For Vertex AI to work, you need:

1. **Create Google Cloud Project**:
   - Go to https://console.cloud.google.com
   - Create new project or use existing
   - Enable Vertex AI API

2. **Set up authentication**:

   **Option A: Service Account (Recommended)**
   ```bash
   # Download service account JSON key from Google Cloud Console
   # Set environment variable
   set GOOGLE_APPLICATION_CREDENTIALS=C:\path\to\service-account-key.json
   ```

   **Option B: gcloud CLI**
   ```bash
   # Install gcloud CLI
   # Run authentication
   gcloud auth application-default login
   ```

---

## Step 4: Initialize Database

The database will be automatically created on first run, but you can verify:

```bash
# Check if database exists
dir ap2_processor.db

# If you want to start fresh, delete it
del ap2_processor.db
```

Database will be created with these tables:
- users
- merchants
- agents
- verifiable_credentials
- intent_mandates
- cart_mandates
- payment_mandates
- transactions
- audit_logs

---

## Step 5: Run the Backend Server

### Start the server:

```bash
python main.py
```

### Expected Output:

```
INFO:     Started server process [12345]
INFO:     Waiting for application startup.
INFO:     Starting AP2 Payment Processor Backend
INFO:     Initializing database...
INFO:     ✓ Database initialized
INFO:     Initializing agents...
INFO:     ✓ Agents initialized
INFO:     ✓ Use /api/v1/users/generate-keys to register users
INFO:     Application startup complete.
INFO:     Uvicorn running on http://0.0.0.0:8080 (Press CTRL+C to quit)
```

### Server is now running at:
- **Main URL**: http://localhost:8080
- **API Docs**: http://localhost:8080/docs
- **Alternative Docs**: http://localhost:8080/redoc

---

## Step 6: Access the Frontend

### Option 1: Direct Browser Access

Open your browser and go to:
```
http://localhost:8080
```

This will automatically redirect to `http://localhost:8080/index.html`

### Option 2: Open Frontend Files Directly

If frontend is in separate directory:
```bash
cd ..\ap2_frontend_updated
# Open index.html in your browser
start index.html
```

---

## Step 7: Test the System

### Test 1: Health Check

Open browser or use curl:
```bash
curl http://localhost:8080/health
```

Expected response:
```json
{
  "status": "healthy",
  "service": "AP2 Payment Processor",
  "version": "0.1.0"
}
```

### Test 2: API Documentation

Visit: http://localhost:8080/docs

You should see interactive Swagger UI with all API endpoints.

### Test 3: Register a User

**Via Frontend:**
1. Go to http://localhost:8080
2. Click "User Registration" tab
3. Enter user ID (e.g., "alice")
4. Click "Generate Keys & Register"
5. Keys will be saved to browser localStorage

**Via API:**
```bash
curl -X POST http://localhost:8080/api/v1/users/generate-keys \
  -H "Content-Type: application/json" \
  -d "{\"user_id\": \"alice\"}"
```

### Test 4: Agent Marketplace

1. After registering user, go to "Agent Marketplace" tab
2. Browse available agents
3. Click "Authorize Agent" on Shopping Agent
4. Set spending limits (e.g., $1500)
5. Click "Authorize"

### Test 5: Run AI Agent Shopping

1. Go to "AI Agent" tab
2. Select your user from dropdown
3. Enter intent: "Buy laptop under $1000"
4. Set max price: 1000
5. Click "Run AI Agent"
6. Watch the 6-step workflow execute
7. View results and mandates

---

## Step 8: Verify Everything Works

### Check Backend Logs

You should see:
```
INFO:     [SHOPPING AGENT] Starting workflow
INFO:     [SHOPPING AGENT] Step 1: Interpret intent
INFO:     [SHOPPING AGENT] Step 2: Search products
INFO:     [SHOPPING AGENT] Step 3: Compare and select
INFO:     [SHOPPING AGENT] Step 4: Create cart mandate
INFO:     [SHOPPING AGENT] Step 5: Create payment mandate
INFO:     [SHOPPING AGENT] Step 6: Complete transaction
INFO:     ✓ Transaction completed successfully
```

### Check Frontend Console

Open browser DevTools (F12) and check Console:
```
✅ User registered successfully
✅ Agent authorized
✅ Shopping agent completed
✅ Cart mandate created
✅ Payment mandate created
```

### Check Database

```bash
# Install SQLite browser or use command line
sqlite3 ap2_processor.db

# Check tables
.tables

# Check users
SELECT * FROM users;

# Check agents
SELECT * FROM agents;

# Check verifiable credentials
SELECT * FROM verifiable_credentials;

# Exit
.quit
```

---

## Common Issues and Solutions

### Issue 1: "Module not found" Error

**Solution:**
```bash
pip install -r requirements.txt --upgrade
```

### Issue 2: "Google Cloud credentials not found"

**Solution:**
```bash
# Set environment variable
set GOOGLE_APPLICATION_CREDENTIALS=C:\path\to\service-account-key.json

# Or use gcloud CLI
gcloud auth application-default login
```

### Issue 3: "Port 8080 already in use"

**Solution:**
```bash
# Change port in .env file
PORT=8081

# Or kill process using port 8080
netstat -ano | findstr :8080
taskkill /PID <process_id> /F
```

### Issue 4: "Database locked" Error

**Solution:**
```bash
# Stop server (CTRL+C)
# Delete database
del ap2_processor.db
# Restart server
python main.py
```

### Issue 5: Frontend Not Loading

**Solution:**
```bash
# Check if frontend directory exists
dir ..\ap2_frontend_updated

# If not, update path in main.py:
# app.mount("/", StaticFiles(directory="path/to/frontend", html=True), name="static")
```

### Issue 6: AI Agent Fails

**Solution:**
- Check Vertex AI credentials
- Verify GOOGLE_PROJECT_ID in .env
- Check Vertex AI API is enabled in Google Cloud Console
- Check quota limits

### Issue 7: Signature Verification Fails

**Solution:**
- This is expected for Agent Marketplace (signature verification disabled)
- Check browser console for errors
- Verify keys are saved in localStorage

---

## Development Mode

### Run with Auto-Reload

```bash
uvicorn main:app --reload --host 0.0.0.0 --port 8080
```

### Run with Debug Logging

```bash
# Edit main.py
logging.basicConfig(level=logging.DEBUG)

# Or set in .env
DEBUG=true
```

### Run Tests

```bash
# Run all tests
pytest

# Run specific test
pytest test_user_registration.py

# Run with verbose output
pytest -v
```

---

## Production Deployment

### Using Docker

```bash
# Build image
docker build -t ap2-processor .

# Run container
docker run -p 8080:8080 --env-file .env ap2-processor
```

### Using Docker Compose

```bash
# Start all services
docker-compose up -d

# View logs
docker-compose logs -f

# Stop services
docker-compose down
```

---

## API Endpoints Quick Reference

### User Management
- `POST /api/v1/users/generate-keys` - Register user
- `GET /api/v1/users` - List users

### Agent Marketplace
- `GET /api/v1/agents/marketplace` - List agents
- `GET /api/v1/agents/marketplace/{agent_did}` - Agent details
- `POST /api/v1/agents/authorize-agent` - Authorize agent

### Mandates
- `POST /api/v1/mandates/intent` - Create intent mandate
- `POST /api/v1/mandates/cart` - Create cart mandate
- `POST /api/v1/mandates/payment` - Create payment mandate

### Multi-Agent
- `POST /api/v1/multi-agent/shop` - Run shopping agent
- `POST /api/v1/multi-agent/a2a/process` - Run full A2A chain

### Agents (A2A Endpoints)
- `POST /api/v1/agents/merchant/receive` - Merchant agent
- `POST /api/v1/agents/fraud/receive` - Fraud agent
- `POST /api/v1/agents/payment/receive` - Payment agent

---

## Next Steps

1. **Read Documentation**:
   - AP2_ACTUAL_FLOW_PART1.md - User registration and setup
   - AP2_ACTUAL_FLOW_PART2.md - Shopping agent workflow
   - AP2_ACTUAL_FLOW_PART3.md - A2A multi-agent chain
   - AGENT_MARKETPLACE_FLOW.md - Agent authorization

2. **Explore Features**:
   - Try different shopping intents
   - Test fraud detection with high amounts
   - View mandate signatures
   - Check audit logs

3. **Customize**:
   - Adjust fraud threshold
   - Add new agents
   - Modify AI prompts
   - Add new products

4. **Monitor**:
   - Check backend logs
   - View database records
   - Monitor API calls
   - Track agent performance

---

## Support

For issues or questions:
1. Check documentation files in project root
2. Review API docs at http://localhost:8080/docs
3. Check backend logs for errors
4. Verify environment variables in .env

---

## Summary

```bash
# Quick Start Commands
cd c:\work\projects\ap2_payment_processor_complete
pip install -r requirements.txt
# Edit .env with your Google Cloud credentials
python main.py
# Open http://localhost:8080 in browser
```

**System is ready when you see:**
- ✓ Database initialized
- ✓ Agents initialized
- ✓ Server running on http://0.0.0.0:8080

**You can now:**
- Register users
- Authorize agents via marketplace
- Run AI shopping agent
- View mandates and signatures
- Test full A2A chain
