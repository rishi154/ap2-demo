"""Script to register merchants and agents with DIDs"""
import requests
import json

API_URL = "http://localhost:8000/api/v1"

def register_merchant(merchant_id, business_name):
    """Register a merchant with DID"""
    print(f"\n📦 Registering merchant: {merchant_id}")
    
    response = requests.post(
        f"{API_URL}/merchants/generate-keys",
        params={"merchant_id": merchant_id, "business_name": business_name}
    )
    
    if response.status_code == 200:
        result = response.json()
        print(f"✅ Merchant registered!")
        print(f"   DID: {result['did']}")
        print(f"   Business: {result['business_name']}")
        
        # Save keys to file
        with open(f"keys_{merchant_id}.json", "w") as f:
            json.dump({
                "did": result['did'],
                "merchant_id": result['merchant_id'],
                "private_key": result['private_key'],
                "public_key": result['public_key']
            }, f, indent=2)
        print(f"   Keys saved to: keys_{merchant_id}.json")
        return result
    else:
        print(f"❌ Failed: {response.json()}")
        return None

def register_agent(agent_id, agent_type):
    """Register an AI agent with DID"""
    print(f"\n🤖 Registering agent: {agent_id} ({agent_type})")
    
    response = requests.post(
        f"{API_URL}/agents/generate-keys",
        params={"agent_id": agent_id, "agent_type": agent_type, "store_private_key": True}
    )
    
    if response.status_code == 200:
        result = response.json()
        print(f"✅ Agent registered!")
        print(f"   DID: {result['did']}")
        print(f"   Type: {result['agent_type']}")
        
        # Save keys to file
        with open(f"keys_{agent_id}.json", "w") as f:
            json.dump({
                "did": result['did'],
                "agent_id": result['agent_id'],
                "agent_type": result['agent_type'],
                "private_key": result['private_key'],
                "public_key": result['public_key']
            }, f, indent=2)
        print(f"   Keys saved to: keys_{agent_id}.json")
        return result
    else:
        print(f"❌ Failed: {response.json()}")
        return None

def main():
    print("=" * 60)
    print("AP2 Entity Registration - DIDs for Merchants & Agents")
    print("=" * 60)
    
    # Register default merchant
    register_merchant("merchant_demo_001", "Demo Store Inc.")
    
    # Register AI agents
    register_agent("shopping_agent", "shopping")
    register_agent("merchant_agent", "merchant")
    register_agent("fraud_agent", "fraud")
    register_agent("payment_network_agent", "payment_network")
    
    print("\n" + "=" * 60)
    print("✅ All entities registered with DIDs!")
    print("=" * 60)
    print("\nNext steps:")
    print("1. Keys saved to keys_*.json files")
    print("2. Update test_keys.json with new DIDs")
    print("3. Update agents to use their DIDs")

if __name__ == "__main__":
    try:
        main()
    except requests.exceptions.ConnectionError:
        print("\n❌ Error: Backend not running!")
        print("Start backend with: python main.py")
    except Exception as e:
        print(f"\n❌ Error: {str(e)}")
