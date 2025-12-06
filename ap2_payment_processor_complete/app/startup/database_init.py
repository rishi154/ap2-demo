"""Database initialization"""
import logging
from app.database import init_db
from app.services.trust_registry import TrustRegistry

logger = logging.getLogger(__name__)

def initialize_database():
    """Initialize database and create tables"""
    try:
        init_db()
        logger.info("✓ Database initialized successfully")
        
        # Initialize trust registry with authorities
        TrustRegistry.initialize_authorities()
        logger.info("✓ Trust registry initialized")
    except Exception as e:
        logger.error(f"Database initialization failed: {e}")
        raise
