"""Test user registration and key-to-user binding"""
import requests
import json

API_URL = "http://localhost:8000/api/v1"

# Load test keys
with open('test_keys.json', 'r') as f:
    test_keys = json.load(f)

print("Testing User Registration and Key-to-User Binding\n")
print("=" * 60)

# Test 1: Check if users are already registered
print("\n1. Checking existing users...")
response = requests.get(f"{API_URL}/users/user_demo")
if response.status_code == 200:
    print("✓ user_demo already registered")
    print(f"  Public key: {response.json()['public_key'][:50]}...")
else:
    print("✗ user_demo not found")

response = requests.get(f"{API_URL}/users/merchant_demo_001")
if response.status_code == 200:
    print("✓ merchant_demo_001 already registered")
else:
    print("✗ merchant_demo_001 not found")

# Test 2: Try to register a new user
print("\n2. Registering new test user...")
new_user_data = {
    "user_id": "test_user_new",
    "public_key": test_keys['user']['public_key']  # Using same key for demo
}
response = requests.post(f"{API_URL}/users/register", json=new_user_data)
if response.status_code == 200:
    print("✓ New user registered successfully")
    print(f"  Response: {response.json()}")
elif response.status_code == 409:
    print("✓ User already exists (expected if running multiple times)")
else:
    print(f"✗ Registration failed: {response.json()}")

# Test 3: Try to create mandate with registered user
print("\n3. Testing mandate creation with registered user...")
intent_data = {
    "user_id": "user_demo",
    "intent_text": "Test intent for registered user",
    "conditions": {"max_price": 50},
    "expires_at": "2025-12-31T23:59:59Z",
    "signature": "dummy_signature_for_test"  # Will fail signature check but should pass user lookup
}
response = requests.post(f"{API_URL}/mandates/intent", json=intent_data)
if response.status_code == 400 and "Invalid signature" in response.text:
    print("✓ User lookup successful (signature validation failed as expected)")
elif response.status_code == 404:
    print("✗ User not found - registration not working")
else:
    print(f"  Response: {response.status_code} - {response.text[:100]}")

# Test 4: Try to create mandate with unregistered user
print("\n4. Testing mandate creation with unregistered user...")
intent_data = {
    "user_id": "unregistered_user_xyz",
    "intent_text": "Test intent",
    "conditions": {"max_price": 50},
    "expires_at": "2025-12-31T23:59:59Z",
    "signature": "dummy_signature"
}
response = requests.post(f"{API_URL}/mandates/intent", json=intent_data)
if response.status_code == 404 and "not registered" in response.text:
    print("✓ Correctly rejected unregistered user")
    print(f"  Error: {response.json()['detail']}")
else:
    print(f"✗ Should have rejected unregistered user")
    print(f"  Response: {response.status_code}")

print("\n" + "=" * 60)
print("Test completed!")
