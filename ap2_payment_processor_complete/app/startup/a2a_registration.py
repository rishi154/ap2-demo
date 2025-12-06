"""Register agents with A2A server on startup"""
import logging
import os
from app.database import get_db_session
from app.models import Agent

logger = logging.getLogger(__name__)

async def register_with_a2a():
    """Register all agents with A2A server"""
    from app.a2a_client import A2AClient
    
    # Check if A2A server is running
    if not await A2AClient.check_a2a_server():
        logger.warning("⚠️ A2A server not running - agents will use direct communication")
        return
    
    logger.info("📡 Registering agents with A2A server...")
    
    session = get_db_session()
    try:
        base_url = os.getenv("BASE_URL", "http://localhost:8000")
        
        agents = session.query(Agent).all()
        for agent in agents:
            endpoint = f"{base_url}/api/v1/agents/{agent.agent_type}/receive"
            
            success = await A2AClient.register_agent(
                agent_id=agent.agent_id,
                agent_type=agent.agent_type,
                endpoint=endpoint,
                did=agent.did,
                public_key=agent.public_key,
                capabilities=[agent.agent_type]
            )
            
            if success:
                logger.info(f"  ✓ {agent.agent_id} registered")
        
        logger.info("✓ A2A registration complete")
        
    except Exception as e:
        logger.error(f"A2A registration failed: {e}")
    finally:
        session.close()
