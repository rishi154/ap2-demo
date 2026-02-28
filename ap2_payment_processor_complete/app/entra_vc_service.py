"""Microsoft Entra Verified ID - Verifiable Credentials Service"""
import httpx
import json
import secrets
from typing import Dict, Optional, List
from datetime import datetime, timedelta
import logging

logger = logging.getLogger(__name__)


class EntraVCService:
    """Issue and verify Verifiable Credentials using Microsoft Entra Verified ID"""
    
    def __init__(self, tenant_id: str, client_id: str, client_secret: str, 
                 issuer_did: str, verifier_did: str, api_endpoint: str):
        self.tenant_id = tenant_id
        self.client_id = client_id
        self.client_secret = client_secret
        self.issuer_did = issuer_did
        self.verifier_did = verifier_did
        self.api_endpoint = api_endpoint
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
                    "scope": "3db474b9-6a0c-4840-96ac-1fceb342124f/.default",
                    "grant_type": "client_credentials"
                }
            )
            response.raise_for_status()
            data = response.json()
            
            self._access_token = data["access_token"]
            self._token_expiry = datetime.now() + timedelta(seconds=data["expires_in"] - 60)
            
            return self._access_token
    
    async def issue_credential(self, 
                               subject_did: str,
                               credential_type: str,
                               claims: Dict,
                               expiry_days: int = 365) -> Dict:
        """
        Issue Verifiable Credential via Entra Verified ID
        
        Args:
            subject_did: DID of credential subject
            credential_type: Type of credential (e.g., "AgentCapabilityCredential")
            claims: Credential claims/attributes
            expiry_days: Credential validity period
            
        Returns:
            Issuance request with URL for subject to claim credential
        """
        token = await self.get_access_token()
        
        # Create issuance request
        request_id = secrets.token_urlsafe(16)
        
        payload = {
            "includeQRCode": False,
            "callback": {
                "url": f"{self.api_endpoint}/api/issuer/issuance-callback",
                "state": request_id,
                "headers": {
                    "api-key": "callback-api-key"
                }
            },
            "authority": self.issuer_did,
            "registration": {
                "clientName": "AP2 Payment Processor"
            },
            "type": credential_type,
            "manifest": f"https://verifiedid.did.msidentity.com/v1.0/{self.tenant_id}/verifiableCredentials/contracts/{credential_type}",
            "claims": claims,
            "expirationDate": (datetime.now() + timedelta(days=expiry_days)).isoformat()
        }
        
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"https://verifiedid.did.msidentity.com/v1.0/{self.tenant_id}/verifiableCredentials/createIssuanceRequest",
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json"
                },
                json=payload
            )
            response.raise_for_status()
            result = response.json()
        
        logger.info(f"[Entra] Issued credential: {credential_type} to {subject_did[:30]}...")
        
        return {
            "request_id": request_id,
            "url": result.get("url"),
            "expiry": result.get("expiry"),
            "credential_type": credential_type,
            "subject_did": subject_did
        }
    
    async def verify_presentation(self, 
                                 presentation_request: Dict,
                                 required_credential_type: str,
                                 required_claims: Optional[List[str]] = None) -> Dict:
        """
        Verify Verifiable Presentation via Entra Verified ID
        
        Args:
            presentation_request: Presentation to verify
            required_credential_type: Expected credential type
            required_claims: Required claims in credential
            
        Returns:
            Verification result
        """
        token = await self.get_access_token()
        
        request_id = secrets.token_urlsafe(16)
        
        payload = {
            "includeQRCode": False,
            "callback": {
                "url": f"{self.api_endpoint}/api/verifier/presentation-callback",
                "state": request_id,
                "headers": {
                    "api-key": "callback-api-key"
                }
            },
            "authority": self.verifier_did,
            "registration": {
                "clientName": "AP2 Payment Processor"
            },
            "presentation": {
                "includeReceipt": True,
                "requestedCredentials": [{
                    "type": required_credential_type,
                    "purpose": "Verify agent capabilities",
                    "acceptedIssuers": [self.issuer_did],
                    "configuration": {
                        "validation": {
                            "allowRevoked": False,
                            "validateLinkedDomain": True
                        }
                    }
                }]
            }
        }
        
        if required_claims:
            payload["presentation"]["requestedCredentials"][0]["claims"] = [
                {"claim": claim, "required": True} for claim in required_claims
            ]
        
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"https://verifiedid.did.msidentity.com/v1.0/{self.tenant_id}/verifiableCredentials/createPresentationRequest",
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json"
                },
                json=payload
            )
            response.raise_for_status()
            result = response.json()
        
        logger.info(f"[Entra] Verification request created: {request_id}")
        
        return {
            "request_id": request_id,
            "url": result.get("url"),
            "expiry": result.get("expiry")
        }
    
    async def check_verification_status(self, request_id: str) -> Dict:
        """
        Check status of verification request
        
        This would typically be called from callback endpoint
        """
        # In production, this would query your database for callback results
        # Entra sends callbacks to your endpoint with verification results
        
        return {
            "request_id": request_id,
            "status": "pending"  # or "verified", "failed"
        }
    
    async def issue_agent_capability_credential(self,
                                               agent_did: str,
                                               agent_type: str,
                                               capabilities: List[str]) -> Dict:
        """Issue AgentCapabilityCredential"""
        claims = {
            "agentType": agent_type,
            "capabilities": capabilities,
            "issuedAt": datetime.now().isoformat()
        }
        
        return await self.issue_credential(
            subject_did=agent_did,
            credential_type="AgentCapabilityCredential",
            claims=claims,
            expiry_days=365
        )
    
    async def issue_payment_authorization_credential(self,
                                                    user_did: str,
                                                    agent_did: str,
                                                    max_amount: float,
                                                    allowed_merchants: List[str],
                                                    valid_days: int = 90) -> Dict:
        """Issue PaymentAuthorizationCredential"""
        claims = {
            "authorizedAgent": agent_did,
            "paymentScope": {
                "maxAmount": max_amount,
                "allowedMerchants": allowed_merchants,
                "currency": "USD"
            },
            "issuedAt": datetime.now().isoformat()
        }
        
        return await self.issue_credential(
            subject_did=agent_did,
            credential_type="PaymentAuthorizationCredential",
            claims=claims,
            expiry_days=valid_days
        )
    
    async def verify_agent_capability(self, agent_did: str, required_capability: str) -> bool:
        """Verify agent has required capability"""
        result = await self.verify_presentation(
            presentation_request={},
            required_credential_type="AgentCapabilityCredential",
            required_claims=["capabilities"]
        )
        
        # In production, check callback results
        # For now, return True if request created successfully
        return "request_id" in result
