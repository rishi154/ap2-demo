"""A2A Server Client - Communicate with standalone A2A server"""
import httpx
import logging
from typing import Dict, Optional
import os

logger = logging.getLogger(__name__)

A2A_SERVER_URL = os.getenv("A2A_SERVER_URL", "http://localhost:9000")

class A2AClient:
    """Client for communicating with A2A server"""
    
    @staticmethod
    async def register_agent(agent_id: str, agent_type: str, endpoint: str, 
                            did: str, public_key: str, capabilities: list = None) -> bool:
        """Register agent with A2A server"""
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.post(
                    f"{A2A_SERVER_URL}/agents/register",
                    json={
                        "agent_id": agent_id,
                        "agent_type": agent_type,
                        "endpoint": endpoint,
                        "did": did,
                        "public_key": public_key,
                        "capabilities": capabilities or []
                    }
                )
                
                if response.status_code == 200:
                    logger.info(f"[A2A CLIENT] ✓ Registered {agent_id} with A2A server")
                    return True
                else:
                    logger.warning(f"[A2A CLIENT] Failed to register {agent_id}: {response.text}")
                    return False
                    
        except Exception as e:
            logger.error(f"[A2A CLIENT] Error registering {agent_id}: {e}")
            return False
    
    @staticmethod
    async def send_message(signed_message: Dict) -> Optional[Dict]:
        """Send pre-signed DIDComm message via A2A server
        
        Args:
            signed_message: Pre-signed DIDComm message (agent signs locally before calling)
        
        Returns:
            Response from recipient agent, or None if failed
        """
        try:
            message_id = signed_message.get('id', 'unknown')
            message_type = signed_message.get('type', 'unknown')
            
            logger.info(f"[A2A CLIENT] Sending pre-signed DIDComm message: {message_id}")
            
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    f"{A2A_SERVER_URL}/messages/send",
                    json=signed_message
                )
                
                if response.status_code == 200:
                    result = response.json()
                    logger.info(f"[A2A CLIENT] ✓ DIDComm message delivered: {message_type}")
                    return result.get("response")
                else:
                    logger.error(f"[A2A CLIENT] Message failed: {response.text}")
                    return None
                    
        except Exception as e:
            logger.error(f"[A2A CLIENT] Error sending DIDComm message: {e}")
            return None
    
    @staticmethod
    async def discover_agents(agent_type: Optional[str] = None, 
                             capability: Optional[str] = None) -> list:
        """Discover agents by type or capability"""
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                params = {}
                if agent_type:
                    params["agent_type"] = agent_type
                if capability:
                    params["capability"] = capability
                
                response = await client.post(
                    f"{A2A_SERVER_URL}/agents/discover",
                    params=params
                )
                
                if response.status_code == 200:
                    result = response.json()
                    return result.get("agents", [])
                else:
                    return []
                    
        except Exception as e:
            logger.error(f"[A2A CLIENT] Error discovering agents: {e}")
            return []
    
    @staticmethod
    async def check_a2a_server() -> bool:
        """Check if A2A server is running"""
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(f"{A2A_SERVER_URL}/health")
                return response.status_code == 200
        except:
            return False
