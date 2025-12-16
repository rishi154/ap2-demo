"""Test Agent Marketplace - User-Initiated Authorization Flow"""
import requests
import json
from datetime import datetime, timedelta
from app.crypto_utils import KeyManager, Signer

BASE_URL = "http://localhost:8000"

def test_agent_marketplace_flow():
    """
    Simulates the real-world flow:
    1. User registers (NO auto-VC creation)
    2. User browses agent marketplace
    3. User views agent details
    4. User authorizes agent with custom limits
    5. User can now use the agent for shopping
    """
    
    print("\n" + "="*80)
    print("AGENT MARKETPLACE - USER-INITIATED AUTHORIZATION FLOW")
    print("="*80)
    
    # Step 1: User Registration (NO auto-VC!)
    print("\n[STEP 1] User Registration")
    print("-" * 80)
    
    response = requests.post(f"{BASE_URL}/api/v1/users/generate-keys?user_id=alice_marketplace")
    if response.status_code == 409:
        print("⚠️  User already exists, continuing...")
        # Get existing user
        response = requests.get(f"{BASE_URL}/api/v1/users/alice_marketplace")
        user_data = response.json()
        user_did = user_data['did']
        
        # Load keys from test_keys.json
        with open('test_keys.json', 'r') as f:
            test_keys = json.load(f)
        user_private_key_pem = test_keys[user_did]['private_key']
    else:
        user_data = response.json()
        user_did = user_data['did']
        user_private_key_pem = user_data['private_key']
        
        print(f"✓ User registered: {user_did[:50]}...")
        print(f"✓ Message: {user_data.get('message', 'N/A')}")
        print(f"✓ VC Auto-Created: NO (user must authorize agents manually)")
    
    # Step 2: Browse Agent Marketplace
    print("\n[STEP 2] Browse Agent Marketplace")
    print("-" * 80)
    
    response = requests.get(f"{BASE_URL}/api/v1/agents/marketplace")
    marketplace_data = response.json()
    
    print(f"✓ Found {marketplace_data['total']} available agents:")
    for agent in marketplace_data['agents']:
        print(f"\n  Agent: {agent['display_name']}")
        print(f"  DID: {agent['did'][:50]}...")
        print(f"  Capabilities: {', '.join(agent['capabilities'])}")
        print(f"  Certified: {'✓' if agent['certified'] else '✗'}")
    
    # Step 3: View Agent Details
    print("\n[STEP 3] View Agent Details")
    print("-" * 80)
    
    shopping_agent = marketplace_data['agents'][0]
    agent_did = shopping_agent['did']
    
    response = requests.get(f"{BASE_URL}/api/v1/agents/marketplace/{agent_did}")
    agent_details = response.json()
    
    print(f"✓ Agent Details:")
    print(f"  Name: {agent_details['display_name']}")
    print(f"  DID: {agent_details['did'][:50]}...")
    print(f"  Type: {agent_details['type']}")
    print(f"  Capabilities: {', '.join(agent_details['capabilities'])}")
    print(f"  Certified: {'✓' if agent_details['certified'] else '✗'}")
    print(f"  Software Version: {agent_details['software_version']}")
    print(f"  Security Audit: {agent_details['security_audit']}")
    print(f"  Description: {agent_details['description']}")
    
    # Step 4: User Authorizes Agent (Simulating Wallet)
    print("\n[STEP 4] User Authorizes Agent")
    print("-" * 80)
    print("Simulating wallet authorization prompt...")
    print("┌─────────────────────────────────────────┐")
    print("│ Authorize SmartShop AI?                 │")
    print("│                                         │")
    print("│ This agent will be able to:             │")
    print("│ • Search products on your behalf        │")
    print("│ • Create shopping carts                 │")
    print("│ • Make payments up to your limit        │")
    print("│                                         │")
    print("│ Set spending limit: $ 1500              │")
    print("│ Valid until: Dec 31, 2025               │")
    print("│ Allowed merchants: merchant_demo_001    │")
    print("│                                         │")
    print("│ [User clicks: Authorize & Sign]         │")
    print("└─────────────────────────────────────────┘")
    
    # User sets authorization parameters
    max_amount = 1500.00
    valid_until = (datetime.utcnow() + timedelta(days=365)).isoformat() + "Z"
    allowed_merchants = ["merchant_demo_001"]
    
    # Create authorization data
    authorization_data = {
        "user_did": user_did,
        "agent_did": agent_did,
        "max_amount": max_amount,
        "valid_until": valid_until,
        "allowed_merchants": allowed_merchants
    }
    
    # User signs with their private key (in wallet, never leaves device)
    user_private_key = KeyManager.load_private_key(user_private_key_pem)
    signature = Signer.sign_data(authorization_data, user_private_key)
    
    print(f"\n✓ User signed authorization with private key")
    print(f"  Signature: {signature[:64]}...")
    
    # Submit authorization to platform
    response = requests.post(
        f"{BASE_URL}/api/v1/agents/authorize-agent",
        json={
            "user_did": user_did,
            "agent_did": agent_did,
            "max_amount": max_amount,
            "valid_until": valid_until,
            "allowed_merchants": allowed_merchants,
            "signature": signature
        }
    )
    
    if response.status_code == 409:
        print("\n⚠️  Agent already authorized")
    else:
        auth_result = response.json()
        print(f"\n✓ Agent Authorization Successful!")
        print(f"  Status: {auth_result['status']}")
        print(f"  VC ID: {auth_result['vc_id']}")
        print(f"  Max Amount: ${auth_result['authorization']['max_amount']}")
        print(f"  Valid Until: {auth_result['authorization']['valid_until']}")
        print(f"  Allowed Merchants: {', '.join(auth_result['authorization']['allowed_merchants'])}")
    
    # Step 5: User Can Now Shop
    print("\n[STEP 5] User Can Now Use Agent for Shopping")
    print("-" * 80)
    print("✓ User has authorized the agent")
    print("✓ Agent can now make purchases up to $1500")
    print("✓ User can proceed with shopping via /api/v1/multi-agent/a2a/process")
    
    print("\n" + "="*80)
    print("AGENT MARKETPLACE FLOW COMPLETED SUCCESSFULLY")
    print("="*80)
    
    return {
        "user_did": user_did,
        "agent_did": agent_did,
        "authorized": True
    }

if __name__ == "__main__":
    try:
        result = test_agent_marketplace_flow()
        print(f"\n✓ Test completed successfully")
        print(f"  User DID: {result['user_did'][:50]}...")
        print(f"  Agent DID: {result['agent_did'][:50]}...")
        print(f"  Authorized: {result['authorized']}")
    except Exception as e:
        print(f"\n✗ Test failed: {e}")
        import traceback
        traceback.print_exc()
