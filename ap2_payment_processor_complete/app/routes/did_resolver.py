"""DID Resolution Service - Universal DID Resolver"""
from fastapi import APIRouter, HTTPException
from app.did_utils import resolve_did_key
from app.database import get_db_session
from app.models import User, Agent, Merchant
import logging

router = APIRouter()
logger = logging.getLogger(__name__)

@router.get("/identifiers/{did:path}")
async def resolve_did(did: str):
    """
    Universal DID Resolver
    
    Resolves DIDs to their DID Documents according to W3C DID specification.
    
    Supports:
    - did:key method (resolved directly from DID, no database lookup needed)
    - Registered DIDs (users, agents, merchants) from database
    
    Args:
        did: The DID to resolve (e.g., did:key:z2oAt...)
        
    Returns:
        DID Document in W3C format
        
    Example:
        GET /api/v1/identifiers/did:key:z2oAtaRWQ5GEoFRUKNQPwC4g5VisYGtpD6txTEpNCotTV2PNK
        
        Returns:
        {
            "@context": ["https://www.w3.org/ns/did/v1"],
            "id": "did:key:z2oAt...",
            "verificationMethod": [{...}],
            "authentication": [...]
        }
    """
    logger.info(f"[DID RESOLVER] Resolving DID: {did}")
    
    # Validate DID format
    if not did.startswith("did:"):
        raise HTTPException(400, f"Invalid DID format: {did}")
    
    # For did:key method, resolve directly from the DID itself
    # No database lookup needed - public key is embedded in the DID
    if did.startswith("did:key:"):
        try:
            did_document = resolve_did_key(did)
            logger.info(f"[DID RESOLVER] Resolved did:key from DID itself")
            return did_document
        except Exception as e:
            logger.error(f"[DID RESOLVER] Failed to resolve did:key: {e}")
            raise HTTPException(400, f"Invalid did:key format: {str(e)}")
    
    # For other DIDs, look up in database
    session = get_db_session()
    try:
        # Check users table
        user = session.query(User).filter_by(did=did).first()
        if user and user.did_document:
            logger.info(f"[DID RESOLVER] Found DID in users table: {user.user_id}")
            return user.did_document
        
        # Check agents table
        agent = session.query(Agent).filter_by(did=did).first()
        if agent and agent.did_document:
            logger.info(f"[DID RESOLVER] Found DID in agents table: {agent.agent_id}")
            return agent.did_document
        
        # Check merchants table
        merchant = session.query(Merchant).filter_by(did=did).first()
        if merchant and merchant.did_document:
            logger.info(f"[DID RESOLVER] Found DID in merchants table: {merchant.merchant_id}")
            return merchant.did_document
        
        # DID not found in any table
        logger.warning(f"[DID RESOLVER] DID not found: {did}")
        raise HTTPException(404, f"DID not found: {did}")
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[DID RESOLVER] Database error: {e}")
        raise HTTPException(500, f"Error resolving DID: {str(e)}")
    finally:
        session.close()
