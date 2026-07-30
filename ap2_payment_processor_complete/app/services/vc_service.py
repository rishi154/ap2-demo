"""Verifiable Credentials Service"""
import json
import uuid
import base64
from datetime import datetime, timedelta
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import hashes
import logging

logger = logging.getLogger(__name__)

class VCService:
    @staticmethod
    def issue_credential(issuer_did: str, issuer_private_key, subject_did: str, 
                        credential_type: str, claims: dict, expiration_days: int = 365):
        """Issue a Verifiable Credential"""
        
        credential_id = f"urn:uuid:{uuid.uuid4()}"
        issued_at = datetime.utcnow()
        expires_at = issued_at + timedelta(days=expiration_days)
        
        # Build credential (without proof)
        credential = {
            "@context": [
                "https://www.w3.org/2018/credentials/v1"
            ],
            "id": credential_id,
            "type": ["VerifiableCredential", credential_type],
            "issuer": issuer_did,
            "issuanceDate": issued_at.isoformat() + "Z",
            "expirationDate": expires_at.isoformat() + "Z",
            "credentialSubject": {
                "id": subject_did,
                **claims
            }
        }
        
        # Create proof (signature)
        canonical = json.dumps(credential, sort_keys=True)
        signature = issuer_private_key.sign(
            canonical.encode('utf-8'),
            ec.ECDSA(hashes.SHA256())
        )
        
        credential["proof"] = {
            "type": "EcdsaSecp256r1Signature2019",
            "created": issued_at.isoformat() + "Z",
            "proofPurpose": "assertionMethod",
            "verificationMethod": f"{issuer_did}#key-1",
            "jws": base64.urlsafe_b64encode(signature).decode('utf-8')
        }
        
        logger.info(f"[VC] Issued {credential_type} for {subject_did[:30]}...")
        return credential
    
    @staticmethod
    def issue_intent_mandate(issuer_did: str, issuer_private_key, agent_did: str,
                             natural_language_description: str, max_amount: float,
                             merchants: list = None, skus: list = None,
                             requires_refundability: bool = False,
                             user_cart_confirmation_required: bool = False,
                             expiry_days: int = 1):
        """Issue an AP2 IntentMandate as the user->agent delegation credential.

        Replaces the bespoke AgentAuthorizationCredential+paymentScope with the
        standard AP2 IntentMandate shape (github.com/google-agentic-commerce/AP2).
        `max_amount` is a machine-enforceable extension consumed by ScopeEnforcement.
        """
        intent_expiry = (datetime.utcnow() + timedelta(days=expiry_days)).isoformat() + "Z"
        claims = {
            "natural_language_description": natural_language_description,
            "merchants": merchants,
            "skus": skus,
            "requires_refundability": requires_refundability,
            "intent_expiry": intent_expiry,
            "user_cart_confirmation_required": user_cart_confirmation_required,
            "max_amount": max_amount,
        }
        return VCService.issue_credential(
            issuer_did, issuer_private_key, agent_did, "IntentMandate", claims,
            expiration_days=expiry_days,
        )

    @staticmethod
    def verify_credential(credential: dict, issuer_public_key, check_revocation: bool = True, check_trust: bool = True) -> bool:
        """Verify a Verifiable Credential"""
        try:
            # Check trust registry first (if enabled)
            if check_trust:
                from app.services.trust_registry import TrustRegistry
                
                # Extract credential type
                cred_types = credential.get("type", [])
                credential_type = None
                for ct in cred_types:
                    if ct != "VerifiableCredential":
                        credential_type = ct
                        break
                
                if credential_type:
                    issuer_did = credential.get("issuer")
                    if not TrustRegistry.is_trusted_issuer(credential_type, issuer_did):
                        logger.warning(f"[VC] Untrusted issuer for {credential_type}: {issuer_did[:40]}...")
                        return False
            
            # Extract proof
            proof = credential.get("proof")
            if not proof:
                logger.warning("[VC] No proof found in credential")
                return False
            
            # Remove proof for verification
            credential_without_proof = {k: v for k, v in credential.items() if k != "proof"}
            
            # Create canonical JSON
            canonical = json.dumps(credential_without_proof, sort_keys=True)
            
            # Decode signature
            signature = base64.urlsafe_b64decode(proof["jws"])
            
            # Verify signature
            issuer_public_key.verify(
                signature,
                canonical.encode('utf-8'),
                ec.ECDSA(hashes.SHA256())
            )
            
            # Check expiration
            expiration = datetime.fromisoformat(credential["expirationDate"].replace("Z", ""))
            if datetime.utcnow() > expiration:
                logger.warning(f"[VC] Credential expired: {credential['id']}")
                return False
            
            # Check revocation status
            if check_revocation:
                from app.database import get_db_session
                from app.models import VerifiableCredential
                
                session = get_db_session()
                try:
                    vc_record = session.query(VerifiableCredential).filter_by(
                        credential_id=credential['id']
                    ).first()
                    
                    if vc_record and vc_record.revoked:
                        logger.warning(f"[VC] Credential revoked: {credential['id']}")
                        return False
                finally:
                    session.close()
            
            logger.info(f"[VC] ✓ Verified credential: {credential['id']}")
            return True
            
        except Exception as e:
            logger.error(f"[VC] Verification failed: {e}")
            return False
