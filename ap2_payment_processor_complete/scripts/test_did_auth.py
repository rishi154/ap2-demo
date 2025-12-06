"""Test DID-based Authentication"""
import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.crypto_utils import KeyManager, Signer
from app.did_utils import generate_did_from_public_key
from app.auth import DIDAuth
import json

print("=" * 60)
print("DID-BASED AUTHENTICATION TEST")
print("=" * 60)

# 1. Generate user identity
print("\n1. Generating User Identity...")
private_key, public_key = KeyManager.generate_key_pair()
private_key_pem = KeyManager.serialize_private_key(private_key)
public_key_pem = KeyManager.serialize_public_key(public_key)
user_did = generate_did_from_public_key(public_key_pem)

print(f"   DID: {user_did[:50]}...")
print(f"   Public Key: {public_key_pem[:60]}...")

# 2. Create payment request
print("\n2. Creating Payment Request...")
request_data = {
    "user_did": user_did,
    "intent": "buy laptop",
    "max_price": 1000.0
}
print(f"   Request: {json.dumps(request_data, indent=2)}")

# 3. Sign request with private key
print("\n3. Signing Request...")
signature = Signer.sign_data(request_data, private_key)
print(f"   Signature: {signature[:60]}...")

# 4. Verify signature
print("\n4. Verifying Signature...")
is_valid = Signer.verify_signature(request_data, signature, public_key)
print(f"   ✅ Valid: {is_valid}")

# 5. Test with tampered data
print("\n5. Testing Tampered Data...")
tampered_data = request_data.copy()
tampered_data["max_price"] = 5000.0  # Changed!
is_valid_tampered = Signer.verify_signature(tampered_data, signature, public_key)
print(f"   ❌ Valid: {is_valid_tampered} (should be False)")

# 6. Test with wrong signature
print("\n6. Testing Wrong Signature...")
wrong_signature = "0" * len(signature)
try:
    is_valid_wrong = Signer.verify_signature(request_data, wrong_signature, public_key)
    print(f"   ❌ Valid: {is_valid_wrong} (should be False)")
except:
    print(f"   ❌ Invalid signature format (expected)")

print("\n" + "=" * 60)
print("AUTHENTICATION FLOW:")
print("=" * 60)
print("""
1. User generates DID from their public key
2. User signs payment request with private key
3. Backend receives: {request_data, signature, user_did}
4. Backend resolves DID → public key
5. Backend verifies signature matches request_data
6. If valid → process payment
7. If invalid → reject (401 Unauthorized)
""")

print("=" * 60)
print("✅ DID AUTHENTICATION TEST COMPLETE")
print("=" * 60)
