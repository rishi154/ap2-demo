"""Quick test to verify AWS Bedrock configuration"""
import boto3
import json
import os

# Load credentials
AWS_ACCESS_KEY_ID = "AKIA55MVPZY2OXF3O4UJ"
AWS_SECRET_ACCESS_KEY = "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"
AWS_REGION = "us-east-1"

print("Testing AWS Bedrock Configuration...")
print(f"Region: {AWS_REGION}")
print(f"Access Key: {AWS_ACCESS_KEY_ID[:10]}...")

try:
    # Test 1: Check credentials
    print("\n1. Testing AWS credentials...")
    sts = boto3.client(
        'sts',
        region_name=AWS_REGION,
        aws_access_key_id=AWS_ACCESS_KEY_ID,
        aws_secret_access_key=AWS_SECRET_ACCESS_KEY
    )
    identity = sts.get_caller_identity()
    print(f"   [OK] Credentials valid")
    print(f"   Account: {identity['Account']}")
    print(f"   User ARN: {identity['Arn']}")
    
    # Test 2: List available models
    print("\n2. Checking Bedrock model access...")
    bedrock = boto3.client(
        'bedrock',
        region_name=AWS_REGION,
        aws_access_key_id=AWS_ACCESS_KEY_ID,
        aws_secret_access_key=AWS_SECRET_ACCESS_KEY
    )
    
    models = bedrock.list_foundation_models()
    claude_models = [m for m in models['modelSummaries'] if 'claude' in m['modelId'].lower()]
    print(f"   [OK] Found {len(claude_models)} Claude models")
    for model in claude_models[:5]:
        print(f"     - {model['modelId']}")
    
    # Test 3: Try inference
    print("\n3. Testing Bedrock inference...")
    bedrock_runtime = boto3.client(
        'bedrock-runtime',
        region_name=AWS_REGION,
        aws_access_key_id=AWS_ACCESS_KEY_ID,
        aws_secret_access_key=AWS_SECRET_ACCESS_KEY
    )
    
    model_id = "anthropic.claude-3-sonnet-20240229-v1:0"
    print(f"   Using model: {model_id}")
    
    body = json.dumps({
        "anthropic_version": "bedrock-2023-05-31",
        "max_tokens": 100,
        "messages": [{"role": "user", "content": "Say 'Hello, Bedrock is working!' in one sentence."}],
        "temperature": 0.7
    })
    
    response = bedrock_runtime.invoke_model(modelId=model_id, body=body)
    response_body = json.loads(response['body'].read())
    result = response_body['content'][0]['text']
    
    print(f"   [OK] Inference successful!")
    print(f"   Response: {result}")
    
    print("\n[SUCCESS] ALL TESTS PASSED - Bedrock is configured correctly!")
    
except Exception as e:
    print(f"\n[ERROR] {str(e)}")
    print(f"\nError type: {type(e).__name__}")
    
    if "AccessDeniedException" in str(e):
        print("\nDiagnosis:")
        if "INVALID_PAYMENT_INSTRUMENT" in str(e):
            print("   - Payment method issue detected")
            print("   - This is intermittent - AWS may be checking payment status")
        elif "model access" in str(e).lower():
            print("   - Model access not granted")
        print("\nSolutions:")
        print("   1. Verify payment method in AWS Console")
        print("   2. Check model access in Bedrock Console")
        print("   3. Wait a few minutes and retry")
