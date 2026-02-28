"""A2A Client - Agent-to-Agent Communication"""
import httpx
from typing import Dict, Optional, List


class A2AClient:
    """Client for agent-to-agent communication via A2A server"""
    
    def __init__(self, server_url: str = "http://localhost:9000"):
        """
        Initialize A2A client
        
        Args:
            server_url: URL of A2A server
        """
        self.server_url = server_url
    
    async def register_agent(
        self,
        agent_id: str,
        agent_type: str,
        endpoint: str,
        did: str,
        public_key: str,
        capabilities: Optional[List[str]] = None
    ) -> bool:
        """
        Register agent with A2A server
        
        Args:
            agent_id: Unique agent identifier
            agent_type: Type of agent (e.g., "procurement", "supplier")
            endpoint: Agent's HTTP endpoint
            did: Agent's DID
            public_key: Agent's public key (PEM format)
            capabilities: List of capabilities
            
        Returns:
            True if registered successfully
        """
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.post(
                    f"{self.server_url}/agents/register",
                    json={
                        "agent_id": agent_id,
                        "agent_type": agent_type,
                        "endpoint": endpoint,
                        "did": did,
                        "public_key": public_key,
                        "capabilities": capabilities or []
                    }
                )
                return response.status_code == 200
        except Exception:
            return False
    
    async def send_message(self, signed_message: Dict) -> Optional[Dict]:
        """
        Send signed DIDComm message via A2A server
        
        Args:
            signed_message: Pre-signed DIDComm message
            
        Returns:
            Response from recipient, or None if failed
        """
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    f"{self.server_url}/messages/send",
                    json=signed_message
                )
                
                if response.status_code == 200:
                    result = response.json()
                    return result.get("response")
                return None
        except Exception:
            return None
    
    async def discover_agents(
        self,
        agent_type: Optional[str] = None,
        capability: Optional[str] = None
    ) -> List[Dict]:
        """
        Discover agents by type or capability
        
        Args:
            agent_type: Filter by agent type
            capability: Filter by capability
            
        Returns:
            List of matching agents
        """
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                params = {}
                if agent_type:
                    params["agent_type"] = agent_type
                if capability:
                    params["capability"] = capability
                
                response = await client.post(
                    f"{self.server_url}/agents/discover",
                    params=params
                )
                
                if response.status_code == 200:
                    result = response.json()
                    return result.get("agents", [])
                return []
        except Exception:
            return []
    
    async def check_server(self) -> bool:
        """Check if A2A server is running"""
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(f"{self.server_url}/health")
                return response.status_code == 200
        except:
            return False
