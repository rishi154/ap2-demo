from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import serialization, hashes
from cryptography.exceptions import InvalidSignature
import json, hashlib


class KeyManager:
    @staticmethod
    def generate_key_pair():
        """Generate ECDSA key pair"""
        private_key = ec.generate_private_key(
            ec.SECP256R1(),  # Same as Bitcoin
            default_backend()
        )
        return private_key, private_key.public_key()

    @staticmethod
    def serialize_private_key(private_key):
        return private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption()
        ).decode('utf-8')

    @staticmethod
    def serialize_public_key(public_key):
        return public_key.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo
        ).decode('utf-8')

    @staticmethod
    def load_public_key(pem_data):
        return serialization.load_pem_public_key(
            pem_data.encode('utf-8'),
            backend=default_backend()
        )

    @staticmethod
    def load_private_key(pem_data):
        return serialization.load_pem_private_key(
            pem_data.encode('utf-8'),
            password=None,
            backend=default_backend()
        )


class Signer:
    @staticmethod
    def sign_data(data, private_key):
        """Sign with ECDSA + SHA-256"""
        json_string = json.dumps(data, sort_keys=True)
        data_hash = hashlib.sha256(json_string.encode()).digest()
        signature = private_key.sign(
            data_hash,
            ec.ECDSA(hashes.SHA256())
        )
        return signature.hex()

    @staticmethod
    def verify_signature(data, signature_hex, public_key):
        """Verify ECDSA signature"""
        json_string = json.dumps(data, sort_keys=True)
        data_hash = hashlib.sha256(json_string.encode()).digest()
        try:
            public_key.verify(
                bytes.fromhex(signature_hex),
                data_hash,
                ec.ECDSA(hashes.SHA256())
            )
            return True
        except InvalidSignature:
            return False
