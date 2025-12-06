"""Load agent keys from database"""
from app.database import SessionLocal
from app.models import Agent
from app.crypto_utils import KeyManager
from app.key_manager import decrypt_private_key
import logging

logger = logging.getLogger(__name__)

def load_agent_keys(agent_id: str):
    """Load agent's own keys from database"""
    db = SessionLocal()
    try:
        agent = db.query(Agent).filter(Agent.agent_id == agent_id).first()
        
        if not agent:
            raise ValueError(f"Agent {agent_id} not found in database")
        
        if not agent.private_key_encrypted:
            raise ValueError(f"Agent {agent_id} has no private key stored")
        
        # Decrypt private key
        try:
            private_key_pem = decrypt_private_key(agent.private_key_encrypted)
            private_key = KeyManager.load_private_key(private_key_pem)
            public_key = KeyManager.load_public_key(agent.public_key)
        except Exception as decrypt_error:
            logger.error(f"Failed to decrypt private key for {agent_id}: {decrypt_error}")
            raise ValueError(f"Encryption key mismatch for {agent_id}. Delete ap2_processor.db and restart backend to recreate agents.")
        
        logger.info(f"Loaded keys for agent: {agent_id} (DID: {agent.did[:30]}...)")
        
        return {
            "agent_id": agent.agent_id,
            "agent_did": agent.did,
            "agent_type": agent.agent_type,
            "private_key": private_key,
            "public_key": public_key,
            "private_key_pem": private_key_pem,
            "public_key_pem": agent.public_key
        }
    finally:
        db.close()
