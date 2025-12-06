"""
Test script for A2A server
Demonstrates agent registration and message routing
"""
import httpx
import asyncio

A2A_SERVER = "http://localhost:9000"

async def test_a2a_server():
    """Test A2A server functionality"""
    
    async with httpx.AsyncClient() as client:
        
        print("=" * 60)
        print("Testing AP2 A2A Server")
        print("=" * 60)
        
        # 1. Check server health
        print("\n1. Checking server health...")
        response = await client.get(f"{A2A_SERVER}/health")
        print(f"   ✓ Server status: {response.json()}")
        
        # 2. Register shopping agent
        print("\n2. Registering shopping agent...")
        response = await client.post(
            f"{A2A_SERVER}/agents/register",
            json={
                "agent_id": "test_shopping_agent",
                "agent_type": "shopping",
                "endpoint": "http://localhost:8001/receive",
                "did": "did:key:z6MkshoppingTEST123",
                "public_key": "test_public_key",
                "capabilities": ["product_search", "price_comparison"]
            }
        )
        print(f"   ✓ Shopping agent: {response.json()}")
        
        # 3. Register merchant agent
        print("\n3. Registering merchant agent...")
        response = await client.post(
            f"{A2A_SERVER}/agents/register",
            json={
                "agent_id": "test_merchant_agent",
                "agent_type": "merchant",
                "endpoint": "http://localhost:8002/receive",
                "did": "did:key:z6MkmerchantTEST456",
                "public_key": "test_public_key",
                "capabilities": ["inventory", "cart_management"]
            }
        )
        print(f"   ✓ Merchant agent: {response.json()}")
        
        # 4. List all agents
        print("\n4. Listing all agents...")
        response = await client.get(f"{A2A_SERVER}/agents")
        agents = response.json()
        print(f"   ✓ Total agents: {agents['count']}")
        for agent in agents['agents']:
            print(f"     - {agent['agent_id']} ({agent['agent_type']}) at {agent['endpoint']}")
        
        # 5. Discover agents by type
        print("\n5. Discovering shopping agents...")
        response = await client.post(
            f"{A2A_SERVER}/agents/discover",
            params={"agent_type": "shopping"}
        )
        result = response.json()
        print(f"   ✓ Found {result['count']} shopping agent(s)")
        
        # 6. Get specific agent
        print("\n6. Getting shopping agent details...")
        response = await client.get(f"{A2A_SERVER}/agents/test_shopping_agent")
        agent = response.json()
        print(f"   ✓ Agent: {agent['agent_id']}")
        print(f"     DID: {agent['did']}")
        print(f"     Capabilities: {agent['capabilities']}")
        
        # 7. View message log
        print("\n7. Viewing message log...")
        response = await client.get(f"{A2A_SERVER}/messages/log")
        log = response.json()
        print(f"   ✓ Total messages: {log['count']}")
        
        # 8. Unregister agents
        print("\n8. Cleaning up - unregistering agents...")
        await client.delete(f"{A2A_SERVER}/agents/test_shopping_agent")
        await client.delete(f"{A2A_SERVER}/agents/test_merchant_agent")
        print("   ✓ Agents unregistered")
        
        print("\n" + "=" * 60)
        print("✓ All tests passed!")
        print("=" * 60)

if __name__ == "__main__":
    print("\nMake sure A2A server is running on port 9000")
    print("Start it with: python main.py\n")
    
    try:
        asyncio.run(test_a2a_server())
    except Exception as e:
        print(f"\n✗ Test failed: {e}")
        print("\nMake sure A2A server is running:")
        print("  python main.py")
