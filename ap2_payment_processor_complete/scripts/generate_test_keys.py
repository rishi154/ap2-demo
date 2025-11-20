#!/usr/bin/env python3
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.crypto_utils import KeyManager
import json

# Generate test keys
user_private, user_public = KeyManager.generate_key_pair()
merchant_private, merchant_public = KeyManager.generate_key_pair()

# Save as JSON
test_keys = {
    "user": {
        "private_key": KeyManager.serialize_private_key(user_private),
        "public_key": KeyManager.serialize_public_key(user_public)
    },
    "merchant": {
        "private_key": KeyManager.serialize_private_key(merchant_private),
        "public_key": KeyManager.serialize_public_key(merchant_public)
    }
}

with open('test_keys.json', 'w') as f:
    json.dump(test_keys, f, indent=2)

print("✓ Real keys generated!")
