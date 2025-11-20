# AI Agent Setup Guide - AWS Bedrock

## Overview

The AI Shopping Agent uses:
- **LangGraph**: Workflow orchestration
- **AWS Bedrock**: LLM reasoning (Claude 3 Sonnet)
- **AP2 Protocol**: Secure payment processing

## Architecture

```
User Intent → LangGraph Agent → AWS Bedrock (Claude) → Product Search → 
Price Comparison → Cart Creation → Payment Authorization → Complete
```

## Setup Instructions

### 1. Install Dependencies

```bash
cd ap2_payment_processor_complete
pip install -r requirements.txt
```

### 2. Configure AWS Credentials

#### Option A: AWS CLI (Recommended)

```bash
# Install AWS CLI
pip install awscli

# Configure credentials
aws configure
```

Enter:
- AWS Access Key ID
- AWS Secret Access Key
- Default region: `us-east-1`
- Default output format: `json`

#### Option B: Environment Variables

```bash
export AWS_ACCESS_KEY_ID=your-access-key
export AWS_SECRET_ACCESS_KEY=your-secret-key
export AWS_REGION=us-east-1
```

#### Option C: IAM Role (if running on EC2/ECS)

No configuration needed - uses instance role automatically.

### 3. Enable Bedrock Model Access

1. **Go to AWS Console**
   - Navigate to Amazon Bedrock
   - Click "Model access" in left sidebar

2. **Request Access to Claude**
   - Click "Manage model access"
   - Select "Anthropic Claude 3 Sonnet"
   - Click "Request model access"
   - Wait for approval (usually instant)

### 4. Update .env File

```bash
cp .env.example .env
```

Edit `.env`:
```
AWS_REGION=us-east-1
```

### 5. Start Backend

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

### 6. Test AI Agent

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

### Step 1: Intent Interpretation (Claude)
```
Input: "Find white running shoes under 100"
Claude: Parses into structured data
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

### Step 3: Compare & Select (Claude)
```
Claude: Analyzes products
Considers: Price, ratings, reviews, features
Output: Best product selection with reasoning
```

### Step 4-6: AP2 Flow
- Create cart mandate
- Authorize payment
- Complete transaction

## Available Models

### Claude 3 Models (Recommended):

**Claude 3 Sonnet** (Default)
```python
MODEL_ID = "anthropic.claude-3-sonnet-20240229-v1:0"
```
- Balanced performance and cost
- Best for most use cases

**Claude 3 Haiku** (Fastest/Cheapest)
```python
MODEL_ID = "anthropic.claude-3-haiku-20240307-v1:0"
```
- Fastest responses
- Lower cost
- Good for simple tasks

**Claude 3 Opus** (Most Capable)
```python
MODEL_ID = "anthropic.claude-3-opus-20240229-v1:0"
```
- Highest quality
- Best reasoning
- Higher cost

### Other Models:

**Claude 2.1**
```python
MODEL_ID = "anthropic.claude-v2:1"
```

**Amazon Titan**
```python
MODEL_ID = "amazon.titan-text-express-v1"
```

## Configuration

### Change Model

Edit `app/agent/langgraph_agent.py`:

```python
MODEL_ID = "anthropic.claude-3-haiku-20240307-v1:0"  # Change here
```

### Adjust Parameters

```python
body = json.dumps({
    "anthropic_version": "bedrock-2023-05-31",
    "max_tokens": 1024,           # Response length
    "temperature": 0.7,           # 0.0 = deterministic, 1.0 = creative
    "top_p": 0.95,               # Nucleus sampling
    "top_k": 250,                # Top-k sampling
    "messages": [...]
})
```

## Troubleshooting

### Error: "Could not connect to the endpoint URL"

**Solution:**
```bash
aws configure
# Enter correct credentials and region
```

### Error: "Access denied to model"

**Solution:**
1. Go to AWS Bedrock Console
2. Click "Model access"
3. Request access to Claude models
4. Wait for approval

### Error: "ValidationException: The provided model identifier is invalid"

**Solution:**
Check model ID is correct and available in your region:
```bash
aws bedrock list-foundation-models --region us-east-1
```

### Error: "ThrottlingException: Rate exceeded"

**Solution:**
- Reduce request frequency
- Implement retry logic with exponential backoff
- Request quota increase in AWS Console

## Cost Estimation

### AWS Bedrock Pricing (Claude 3 Sonnet):
- Input: $0.003 per 1K tokens
- Output: $0.015 per 1K tokens

### Example Transaction:
- Intent parsing: ~200 tokens → $0.0006
- Product comparison: ~800 tokens → $0.012
- **Total per transaction: ~$0.013**

### Monthly Estimate (1000 transactions):
- **~$13.00/month**

### Cost Optimization:
- Use Claude 3 Haiku: **~$1.00/month** (10x cheaper)
- Cache common queries
- Reduce max_tokens

## Regions

Bedrock is available in:
- `us-east-1` (N. Virginia) - Recommended
- `us-west-2` (Oregon)
- `ap-southeast-1` (Singapore)
- `eu-central-1` (Frankfurt)

Check availability: https://docs.aws.amazon.com/bedrock/latest/userguide/what-is-bedrock.html#bedrock-regions

## Security Best Practices

### 1. Use IAM Roles (Production)
```json
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Action": [
      "bedrock:InvokeModel"
    ],
    "Resource": "arn:aws:bedrock:*::foundation-model/*"
  }]
}
```

### 2. Rotate Credentials
```bash
aws iam create-access-key --user-name your-user
aws iam delete-access-key --access-key-id OLD_KEY
```

### 3. Use AWS Secrets Manager
```python
import boto3

secrets = boto3.client('secretsmanager')
secret = secrets.get_secret_value(SecretId='bedrock-api-key')
```

## Production Considerations

### 1. Error Handling
```python
from botocore.exceptions import ClientError

try:
    response = bedrock.invoke_model(...)
except ClientError as e:
    if e.response['Error']['Code'] == 'ThrottlingException':
        # Retry with backoff
        time.sleep(2)
    elif e.response['Error']['Code'] == 'ValidationException':
        # Invalid input
        logger.error(f"Invalid request: {e}")
```

### 2. Retry Logic
```python
from tenacity import retry, stop_after_attempt, wait_exponential

@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
def call_bedrock_with_retry(prompt):
    return call_bedrock(prompt)
```

### 3. Monitoring
```python
import time

start = time.time()
response = bedrock.invoke_model(...)
latency = time.time() - start

logger.info(f"Bedrock latency: {latency}s")
```

## Next Steps

1. **Add Real Product APIs**: Integrate Amazon, eBay, etc.
2. **Improve Prompts**: Fine-tune for better decisions
3. **Add Streaming**: Real-time responses
4. **Multi-Agent**: Separate agents for different tasks
5. **Add Memory**: Store conversation history

## References

- AWS Bedrock: https://aws.amazon.com/bedrock/
- Claude API: https://docs.anthropic.com/claude/reference/
- LangGraph: https://langchain-ai.github.io/langgraph/
- Boto3: https://boto3.amazonaws.com/v1/documentation/api/latest/index.html

## Support

For issues:
1. Check AWS credentials: `aws sts get-caller-identity`
2. Verify model access in Bedrock Console
3. Check CloudWatch logs for errors
4. Test with AWS CLI: `aws bedrock list-foundation-models`
