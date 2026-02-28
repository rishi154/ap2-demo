"""Verifiable Credentials Service"""
import json
import uuid
import base64
from datetime import datetime, timedelta
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import hashes
from typing import Dict, Any, Optional


class CredentialService:
    """Manages W3C Verifiable Credentials"""
    
    @staticmethod
    def issue_credential(
        issuer_did: str,
        issuer_private_key,
        subject_did: str,
        credential_type: str,
        claims: Dict[str, Any],
        expiration_days: int = 365
    ) -> Dict[str, Any]:
        """
        Issue a W3C Verifiable Credential
        
        Args:
            issuer_did: DID of the credential issuer
            issuer_private_key: Private key for signing
            subject_did: DID of the credential subject
            credential_type: Type of credential (e.g., "PaymentAuthorization")
            claims: Claims to include in credentialSubject
            expiration_days: Days until expiration
            
        Returns:
            Verifiable Credential dictionary
        """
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
        
        return credential
    
    @staticmethod
    def verify_credential(
        credential: Dict[str, Any],
        issuer_public_key,
        check_expiration: bool = True
    ) -> bool:
        """
        Verify a Verifiable Credential
        
        Args:
            credential: Credential dictionary
            issuer_public_key: Public key of issuer
            check_expiration: Whether to check expiration
            
        Returns:
            True if valid, False otherwise
        """
        try:
            # Extract proof
            proof = credential.get("proof")
            if not proof:
                return False
            
            # Remove proof for verification
            credential_without_proof = {
                k: v for k, v in credential.items() if k != "proof"
            }
            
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
            if check_expiration:
                expiration = datetime.fromisoformat(
                    credential["expirationDate"].replace("Z", "")
                )
                if datetime.utcnow() > expiration:
                    return False
            
            return True
            
        except Exception:
            return False
    
    @staticmethod
    def extract_claims(credential: Dict[str, Any]) -> Dict[str, Any]:
        """Extract claims from credential"""
        return credential.get("credentialSubject", {})
    
    @staticmethod
    def is_expired(credential: Dict[str, Any]) -> bool:
        """Check if credential is expired"""
        expiration = datetime.fromisoformat(
            credential["expirationDate"].replace("Z", "")
        )
        return datetime.utcnow() > expiration
