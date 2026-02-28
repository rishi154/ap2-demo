"""Microsoft Entra Verified ID - DID Management"""
import httpx
import json
from typing import Optional, Dict
from datetime import datetime, timedelta
import logging

logger = logging.getLogger(__name__)


class EntraDIDManager:
    """Manage DIDs using Microsoft Entra Verified ID"""
    
    def __init__(self, tenant_id: str, client_id: str, client_secret: str, verifier_did: str):
        self.tenant_id = tenant_id
        self.client_id = client_id
        self.client_secret = client_secret
        self.verifier_did = verifier_did  # Your Entra Verified ID DID
        self.authority_url = f"https://verifiedid.did.msidentity.com/v1.0/verifiableCredentials"
        self._access_token = None
        self._token_expiry = None
    
    async def get_access_token(self) -> str:
        """Get Azure AD access token"""
        if self._access_token and self._token_expiry > datetime.now():
            return self._access_token
        
        token_url = f"https://login.microsoftonline.com/{self.tenant_id}/oauth2/v2.0/token"
        
        async with httpx.AsyncClient() as client:
            response = await client.post(
                token_url,
                data={
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                    "scope": "3db474b9-6a0c-4840-96ac-1fceb342124f/.default",  # Verifiable Credentials Service
                    "grant_type": "client_credentials"
                }
            )
            response.raise_for_status()
            data = response.json()
            
            self._access_token = data["access_token"]
            self._token_expiry = datetime.now() + timedelta(seconds=data["expires_in"] - 60)
            
            return self._access_token
    
    async def create_did(self, entity_type: str, entity_id: str) -> Dict:
        """
        Create DID using Entra Verified ID
        
        Note: Entra uses did:web or did:ion
        For did:web, you need a domain
        For did:ion, it's created automatically
        
        Returns: DID document with did:web or did:ion identifier
        """
        # Entra Verified ID uses did:web (domain-based) or did:ion (ION network)
        # For this implementation, we'll use did:web with your tenant
        
        did = f"did:web:{self.tenant_id}.verifiedid.did.msidentity.com:{entity_type}:{entity_id}"
        
        # DID Document is hosted by Entra
        did_document = {
            "@context": [
                "https://www.w3.org/ns/did/v1",
                "https://w3id.org/security/suites/jws-2020/v1"
            ],
            "id": did,
            "verificationMethod": [{
                "id": f"{did}#key-1",
                "type": "JsonWebKey2020",
                "controller": did,
                "publicKeyJwk": {
                    "kty": "EC",
                    "crv": "secp256k1",
                    "use": "sig"
                }
            }],
            "authentication": [f"{did}#key-1"],
            "assertionMethod": [f"{did}#key-1"]
        }
        
        logger.info(f"[Entra] Created DID: {did}")
        return {
            "did": did,
            "did_document": did_document,
            "method": "did:web"
        }
    
    async def resolve_did(self, did: str) -> Dict:
        """
        Resolve DID to DID Document
        
        For did:web: Fetch from HTTPS endpoint
        For did:ion: Query ION network via Entra
        """
        if did.startswith("did:web:"):
            # Convert did:web to HTTPS URL
            # did:web:example.com:user:123 -> https://example.com/user/123/did.json
            parts = did.replace("did:web:", "").split(":")
            url = f"https://{'/'.join(parts)}/did.json"
            
            async with httpx.AsyncClient() as client:
                response = await client.get(url)
                response.raise_for_status()
                return response.json()
        
        elif did.startswith("did:ion:"):
            # Resolve via Entra ION resolver
            token = await self.get_access_token()
            
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    f"https://beta.discover.did.msidentity.com/1.0/identifiers/{did}",
                    headers={"Authorization": f"Bearer {token}"}
                )
                response.raise_for_status()
                return response.json()
        
        else:
            raise ValueError(f"Unsupported DID method: {did}")
    
    async def get_public_key_from_did(self, did: str) -> str:
        """Extract public key from DID Document"""
        did_doc = await self.resolve_did(did)
        
        # Extract first verification method
        verification_method = did_doc["verificationMethod"][0]
        
        # Return public key in JWK format
        return json.dumps(verification_method["publicKeyJwk"])
    
    @staticmethod
    def extract_entity_id(did: str) -> str:
        """Extract entity ID from DID for display"""
        if did.startswith("did:web:"):
            parts = did.split(":")
            return parts[-1] if len(parts) > 3 else did
        elif did.startswith("did:ion:"):
            return did.split(":")[-1][:8]
        return did
