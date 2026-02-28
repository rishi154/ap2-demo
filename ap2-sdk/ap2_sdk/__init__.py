"""AP2 SDK - Agent Payments Protocol"""

__version__ = "0.1.0"

# Identity
from .identity.did_manager import DIDManager
from .identity.credential_service import CredentialService

# Messaging
from .messaging.didcomm import DIDCommMessaging, MessageTypes
from .messaging.a2a_client import A2AClient

# Mandates
from .mandates.service import MandateService

# Security
from .security.scope_enforcement import ScopeEnforcement
from .security.trust_registry import TrustRegistry
from .security.crypto_utils import CryptoUtils

__all__ = [
    # Identity
    "DIDManager",
    "CredentialService",
    
    # Messaging
    "DIDCommMessaging",
    "MessageTypes",
    "A2AClient",
    
    # Mandates
    "MandateService",
    
    # Security
    "ScopeEnforcement",
    "TrustRegistry",
    "CryptoUtils",
]
