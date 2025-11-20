# AI Agent Setup Guide

## Overview

The AI Shopping Agent uses:
- **LangGraph**: Workflow orchestration
- **Google Vertex AI**: LLM reasoning (Gemini Pro)
- **AP2 Protocol**: Secure payment processing

## Architecture

```
User Intent → LangGraph Agent → Vertex AI LLM → Product Search → 
Price Comparison → Cart Creation → Payment Authorization → Complete
```

## Setup Instructions

### 1. Install Dependencies

```bash
cd ap2_payment_processor_complete
pip install -r requirements.txt
```

### 2. Configure Google Cloud

1. **Install Google Cloud SDK**
   - Download from: https://cloud.google.com/sdk/docs/install
   - Or use: `curl https://sdk.cloud.google.com | bash`

2. **Login to Google Cloud**
   ```bash
   gcloud auth application-default login
   ```
   This opens browser for authentication.

3. **Set Project**
   ```bash
   gcloud config set project YOUR_PROJECT_ID
   ```

4. **Enable Vertex AI API**
   ```bash
   gcloud services enable aiplatform.googleapis.com
   ```

5. **Set Environment Variable**
   ```bash
   export GOOGLE_CLOUD_PROJECT=YOUR_PROJECT_ID
   ```

That's it! No service account needed.

### 3. Update .env File

```bash
cp .env.example .env
```

Edit `.env`:
```
GOOGLE_CLOUD_PROJECT=your-project-id
VERTEX_AI_LOCATION=us-central1
```

### 4. Start Backend

```bash
python main.py
```

Expected output:
```
✓ Database initialized successfully
✓ Test users seeded successfully
INFO: Application startup complete.
INFO: Uvicorn running on http://0.0.0.0:8000
```

### 5. Test AI Agent

#### Via Frontend:
1. Open http://localhost:3000
2. Click "🤖 AI Agent" tab
3. Enter shopping intent: "Find white running shoes under 100"
4. Click "🚀 Run AI Agent"

#### Via API:
```bash
curl -X POST http://localhost:8000/api/v1/agent/execute \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "user_demo",
    "intent": "Find white running shoes under 100",
    "max_price": 100,
    "auto_approve": false
  }'
```

## Agent Workflow

### Step 1: Intent Interpretation
```
Input: "Find white running shoes under 100"
LLM: Parses into structured data
Output: {
  "product_type": "running shoes",
  "key_features": ["white", "athletic"],
  "price_range": {"max": 100}
}
```

### Step 2: Product Search
```
Searches: Multiple merchants/catalogs
Filters: By price, features, availability
Output: List of matching products
```

### Step 3: Compare & Select
```
LLM: Analyzes products
Considers: Price, ratings, reviews, features
Output: Best product selection with reasoning
```

### Step 4: Create Cart Mandate
```
Creates: Cart with selected product
Signatures: Merchant + User
Output: Cart mandate ID
```

### Step 5: Authorize Payment
```
Creates: Payment mandate
Fraud Check: Agent-presence signals
Output: Payment authorization
```

### Step 6: Complete Transaction
```
Finalizes: Purchase
Output: Transaction ID
```

## Configuration Options

### LLM Settings

Edit `app/agent/langgraph_agent.py`:

```python
llm = ChatVertexAI(
    model_name="gemini-pro",        # or "gemini-pro-vision"
    temperature=0.7,                # 0.0 = deterministic, 1.0 = creative
    max_output_tokens=1024,         # Response length
    top_p=0.95,                     # Nucleus sampling
    top_k=40                        # Top-k sampling
)
```

### Agent Modes

**Human-in-Loop (Default):**
```json
{
  "auto_approve": false
}
```
- Agent recommends, user approves
- Modality: "human_present"
- Lower fraud risk

**Autonomous:**
```json
{
  "auto_approve": true
}
```
- Agent decides and executes
- Modality: "human_not_present"
- Higher fraud risk, faster execution

## Troubleshooting

### Error: "Could not automatically determine credentials"

**Solution:**
```bash
gcloud auth application-default login
```

### Error: "Permission denied on Vertex AI"

**Solution:**
Ensure your Google account has Vertex AI permissions:
```bash
gcloud projects add-iam-policy-binding YOUR_PROJECT_ID \
    --member="user:YOUR_EMAIL@gmail.com" \
    --role="roles/aiplatform.user"
```

### Error: "Quota exceeded"

**Solution:**
- Check Vertex AI quotas in Google Cloud Console
- Request quota increase if needed
- Use rate limiting in production

### Error: "Model not found"

**Solution:**
- Ensure Vertex AI API is enabled
- Check model availability in your region
- Try different model: "gemini-pro" or "text-bison"

## Cost Estimation

### Vertex AI Pricing (Gemini Pro):
- Input: $0.00025 per 1K characters
- Output: $0.0005 per 1K characters

### Example Transaction:
- Intent parsing: ~500 chars → $0.0001
- Product comparison: ~2000 chars → $0.0005
- **Total per transaction: ~$0.001**

### Monthly Estimate (1000 transactions):
- **~$1.00/month**

## Production Considerations

### 1. Rate Limiting
```python
from slowapi import Limiter

limiter = Limiter(key_func=get_remote_address)

@app.post("/agent/execute")
@limiter.limit("10/minute")
async def execute_agent(...):
    ...
```

### 2. Caching
```python
from functools import lru_cache

@lru_cache(maxsize=100)
def search_products(query: str):
    # Cache product searches
    ...
```

### 3. Error Handling
```python
try:
    result = await run_shopping_agent(...)
except Exception as e:
    logger.error(f"Agent failed: {e}")
    # Fallback to manual flow
```

### 4. Monitoring
```python
import logging

logging.info(f"Agent started: {user_id}")
logging.info(f"Agent completed: {transaction_id}")
```

## Next Steps

1. **Add Real Product APIs**: Integrate Amazon, eBay, etc.
2. **Improve LLM Prompts**: Fine-tune for better decisions
3. **Add Memory**: Store user preferences
4. **Multi-Agent**: Separate agents for search, comparison, purchase
5. **Streaming**: Real-time progress updates

## References

- LangGraph: https://langchain-ai.github.io/langgraph/
- Vertex AI: https://cloud.google.com/vertex-ai/docs
- Gemini API: https://ai.google.dev/docs
- AP2 Protocol: (internal documentation)

## Support

For issues:
1. Check logs: `tail -f logs/agent.log`
2. Verify credentials: `gcloud auth list`
3. Test LLM: `python -m app.agent.langgraph_agent`
