# ECDSA Signature Flow - Step by Step

## Overview
This document explains how ECDSA (Elliptic Curve Digital Signature Algorithm) signatures work in the AP2 Payment Processor, from frontend signature generation to backend verification.

---

## FRONTEND (Browser)

### Step 1: User Action
```
User enters: "Find white running shoes under 100"
Max price: 100
Clicks "Start Transaction"
```

### Step 2: Prepare Data
```javascript
const intentData = {
    user_id: 'user_demo',
    intent_text: 'Find white running shoes under 100',
    conditions: { max_price: 100 }
};
```

### Step 3: Sort Keys & Create JSON
```javascript
// Sort keys alphabetically
sortedData = {
    conditions: { max_price: 100 },
    intent_text: 'Find white running shoes under 100',
    user_id: 'user_demo'
}

// Convert to JSON string
jsonString = '{"conditions":{"max_price":100},"intent_text":"Find white running shoes under 100","user_id":"user_demo"}'
```

### Step 4: Load Private Key
```javascript
// Parse PEM format
privateKeyPem = "-----BEGIN PRIVATE KEY-----\nMIGHAgEA..."

// Import into Web Crypto
privateKey = await crypto.subtle.importKey(
    'pkcs8',
    keyBuffer,
    { name: 'ECDSA', namedCurve: 'P-256' },
    false,
    ['sign']
);
```

### Step 5: Sign Data
```javascript
// Web Crypto signs the JSON string
signature = await crypto.subtle.sign(
    { name: 'ECDSA', hash: 'SHA-256' },
    privateKey,
    encoder.encode(jsonString)
);

// Internal process:
// 1. Hash JSON with SHA-256 → 32 bytes
// 2. Sign hash with ECDSA → produces (r, s) values
// 3. Output: 64 bytes (32 bytes r + 32 bytes s)
```

### Step 6: Convert to Hex
```javascript
signatureHex = "04e60ab4e3a4e407e94eeeabdbcf296f8dc60fa5e8f3237ea63922e0fd76eddbd37fb3ab739f47d0f132792d9330c9e534ae0d47b4c6d20a1b1c1a69ee9ca11d"
// 128 hex characters = 64 bytes
```

### Step 7: Send to Backend
```javascript
POST /api/v1/mandates/intent
{
    user_id: 'user_demo',
    intent_text: 'Find white running shoes under 100',
    conditions: { max_price: 100 },
    expires_at: '2025-02-15T...',
    signature: '04e60ab4e3a4e407...'
}
```

---

## BACKEND (Python)

### Step 8: Receive Request
```python
mandate = {
    'user_id': 'user_demo',
    'intent_text': 'Find white running shoes under 100',
    'conditions': {'max_price': 100},
    'signature': '04e60ab4e3a4e407...'
}
```

### Step 9: Extract Data to Verify
```python
data_to_verify = {
    'user_id': 'user_demo',
    'intent_text': 'Find white running shoes under 100',
    'conditions': {'max_price': 100}
}
# Excludes signature and expires_at
```

### Step 10: Create Same JSON String
```python
json_string = json.dumps(data_to_verify, sort_keys=True, separators=(',', ':'))
# Result: '{"conditions":{"max_price":100},"intent_text":"Find white running shoes under 100","user_id":"user_demo"}'
# MUST match frontend exactly
```

### Step 11: Convert Signature Format
```python
# Frontend sends IEEE P1363 format (raw r,s)
sig_bytes = bytes.fromhex('04e60ab4e3a4e407...')  # 64 bytes

# Split into r and s (32 bytes each)
r = int.from_bytes(sig_bytes[:32], 'big')  # First 32 bytes
s = int.from_bytes(sig_bytes[32:], 'big')  # Last 32 bytes

# Convert to DER format (Python expects this)
der_sig = encode_dss_signature(r, s)
# DER wraps r,s in ASN.1 structure
```

### Step 12: Load Public Key
```python
# Already loaded at startup
user_public_key = KeyManager.load_public_key(test_keys['user']['public_key'])
# Public key from PEM: "-----BEGIN PUBLIC KEY-----\nMFkwEwYH..."
```

### Step 13: Verify Signature
```python
user_public_key.verify(
    der_sig,                      # DER-encoded signature
    json_string.encode('utf-8'),  # Same JSON string as frontend
    ec.ECDSA(hashes.SHA256())     # ECDSA with SHA-256
)

# Internal process:
# 1. Hash JSON with SHA-256 → 32 bytes
# 2. Extract (r, s) from DER signature
# 3. Use public key + hash + (r,s) to verify mathematically
# 4. If valid: continue, if invalid: raise InvalidSignature
```

### Step 14: Verification Success
```python
print("✓ ECDSA signature verified for user_demo")
# Signature is cryptographically valid
# Data has NOT been tampered with
# Signed by holder of private key
```

### Step 15: Store in Database
```python
mandate_id = "intent_a1b2c3d4-..."
db_mandate = IntentMandate(
    id=mandate_id,
    user_id='user_demo',
    intent_text='Find white running shoes under 100',
    conditions={'max_price': 100},
    signature='04e60ab4e3a4e407...',
    expires_at=datetime.utcnow() + timedelta(days=30)
)
session.add(db_mandate)
session.commit()
```

### Step 16: Return Response
```python
return {
    "mandate_id": "intent_a1b2c3d4-...",
    "status": "verified"
}
```

---

## Key Cryptographic Concepts

### Asymmetric Cryptography
- **Private Key**: Used by frontend to sign (kept secret)
- **Public Key**: Used by backend to verify (can be shared)
- **Security**: Cannot derive private key from public key

### ECDSA Algorithm
- **Curve**: NIST P-256 (secp256r1)
- **Hash**: SHA-256
- **Signature**: (r, s) pair of 32-byte integers
- **Security**: Based on elliptic curve discrete logarithm problem

### Signature Formats
- **IEEE P1363**: Raw r,s concatenated (64 bytes) - Web Crypto output
- **DER**: ASN.1 encoded structure - Python cryptography input
- **Conversion**: Required for compatibility between systems

### Data Integrity
1. **Deterministic JSON**: Same data always produces same string
2. **Sorted Keys**: Ensures consistent ordering
3. **No Spaces**: `separators=(',', ':')` removes whitespace
4. **UTF-8 Encoding**: Standard text encoding

---

## Security Properties

### ✅ Authentication
Signature proves the data was signed by the holder of the private key.

### ✅ Integrity
Any modification to the data invalidates the signature.

### ✅ Non-repudiation
Signer cannot deny having signed the data.

### ✅ Asymmetric
Backend can verify without access to private key.

---

## Why This is Secure

1. **Mathematical Proof**: ECDSA uses elliptic curve mathematics that is computationally infeasible to break
2. **Private Key Protection**: Only the signer has the private key
3. **Public Key Distribution**: Public keys can be freely shared
4. **Tamper Detection**: Any change to data produces different hash, invalidating signature
5. **Industry Standard**: Same algorithms used in TLS, Bitcoin, JWT ES256

---

## Common Issues & Solutions

### Issue: "Invalid signature" error
**Cause**: JSON strings don't match between frontend and backend
**Solution**: Ensure identical key sorting and separators

### Issue: Signature format mismatch
**Cause**: Web Crypto uses IEEE P1363, Python uses DER
**Solution**: Convert using `encode_dss_signature(r, s)`

### Issue: Key import fails
**Cause**: Invalid PEM format or wrong curve
**Solution**: Use PKCS#8 format with P-256 curve

---

## References

- **ECDSA**: FIPS 186-4 Digital Signature Standard
- **P-256 Curve**: NIST secp256r1 / prime256v1
- **Web Crypto API**: W3C Recommendation
- **Python cryptography**: https://cryptography.io/
- **IEEE P1363**: Standard for Public-Key Cryptography
- **DER Encoding**: ITU-T X.690 ASN.1 encoding rules
