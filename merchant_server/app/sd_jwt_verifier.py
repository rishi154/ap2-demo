"""
SD-JWT PaymentCredential Verifier

Verifies that a credential was issued by a trusted issuer (the bank/card network),
extracts the selectively-disclosed claims, and returns them to the caller.

Wire format:  <JWT>~<disclosure1>~<disclosure2>~...~

Each disclosure is base64url([salt, claim_name, claim_value]).
The JWT payload contains _sd — a list of SHA-256 hashes of each disclosure.
Verification proves:
  1. The issuer signed the JWT (ECDSA ES256 checked against issuer public key)
  2. Each disclosed claim was included in the original credential (hash check)
  3. The credential has not expired
"""
import base64
import hashlib
import json
import logging
import time
from typing import Optional, Tuple

import httpx
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature

logger = logging.getLogger(__name__)

ISSUER_URL = "http://localhost:8082"

# Cache the issuer public key in memory — fetched once, reused
_cached_issuer_public_key: Optional[ec.EllipticCurvePublicKey] = None
_cached_issuer_did: Optional[str] = None


def _b64url_decode(s: str) -> bytes:
    s += "=" * (4 - len(s) % 4)
    return base64.urlsafe_b64decode(s)


def _p1363_to_der(sig_bytes: bytes) -> bytes:
    """Convert IEEE P1363 (raw 64-byte r||s) to DER for Python cryptography library."""
    if len(sig_bytes) != 64:
        raise ValueError(f"Expected 64-byte P1363 signature, got {len(sig_bytes)}")
    r = int.from_bytes(sig_bytes[:32], "big")
    s = int.from_bytes(sig_bytes[32:], "big")
    return encode_dss_signature(r, s)


async def _get_issuer_public_key() -> Tuple[ec.EllipticCurvePublicKey, str]:
    """Fetch and cache the issuer's public key from the credential issuer service."""
    global _cached_issuer_public_key, _cached_issuer_did
    if _cached_issuer_public_key is not None:
        return _cached_issuer_public_key, _cached_issuer_did

    async with httpx.AsyncClient(timeout=5.0) as client:
        resp = await client.get(f"{ISSUER_URL}/issuer/public-key")
        resp.raise_for_status()
        data = resp.json()

    key = serialization.load_pem_public_key(data["public_key_pem"].encode())
    _cached_issuer_public_key = key
    _cached_issuer_did = data["issuer_did"]
    logger.info(f"[SD-JWT] Cached issuer public key  did={data['issuer_did'][:40]}...")
    return key, data["issuer_did"]


def _jwk_to_public_key(jwk: dict) -> ec.EllipticCurvePublicKey:
    """Load an EC P-256 public key from a JWK dict."""
    from cryptography.hazmat.primitives.asymmetric.ec import (
        EllipticCurvePublicNumbers, SECP256R1
    )
    x = int.from_bytes(_b64url_decode(jwk["x"]), "big")
    y = int.from_bytes(_b64url_decode(jwk["y"]), "big")
    return EllipticCurvePublicNumbers(x, y, SECP256R1()).public_key()


def _verify_jwt_signature(
    header_b64: str,
    payload_b64: str,
    sig_b64: str,
    public_key: ec.EllipticCurvePublicKey,
) -> bool:
    """Verify an ES256 JWT signature. Returns True if valid."""
    try:
        signing_input = f"{header_b64}.{payload_b64}".encode()
        sig_bytes = _b64url_decode(sig_b64)
        der_sig   = _p1363_to_der(sig_bytes)
        public_key.verify(der_sig, signing_input, ec.ECDSA(hashes.SHA256()))
        return True
    except InvalidSignature:
        return False


def _decode_sd_jwt(sd_jwt: str) -> tuple[dict, dict, str, str, str, list[str]]:
    """
    Split and decode an SD-JWT.
    Returns (header, payload, header_b64, payload_b64, sig_b64, disclosures).
    """
    parts      = sd_jwt.rstrip("~").split("~")
    jwt_token  = parts[0]
    disclosures = [p for p in parts[1:] if p]

    jwt_parts = jwt_token.split(".")
    if len(jwt_parts) != 3:
        raise ValueError("Invalid JWT structure")

    header_b64, payload_b64, sig_b64 = jwt_parts
    header  = json.loads(_b64url_decode(header_b64))
    payload = json.loads(_b64url_decode(payload_b64))
    return header, payload, header_b64, payload_b64, sig_b64, disclosures


async def verify_mandate(
    sd_jwt: str,
    expected_vct: str,
    signer_public_key: ec.EllipticCurvePublicKey,
) -> Tuple[bool, dict]:
    """
    Verify any Verifiable Intent mandate SD-JWT (L2, L3a, L3b).

    Checks:
      1. ES256 signature against the provided signer public key
      2. Credential type (vct) matches expected_vct
      3. Not expired
      4. Decodes all disclosures and verifies their hashes

    Returns (True, {all_claims}) or (False, {"error": "..."}).
    """
    try:
        header, payload, h_b64, p_b64, sig_b64, disclosures = _decode_sd_jwt(sd_jwt)

        # Verify signature
        if not _verify_jwt_signature(h_b64, p_b64, sig_b64, signer_public_key):
            return False, {"error": f"Invalid signature on {expected_vct}"}

        # Check vct
        if payload.get("vct") != expected_vct:
            return False, {"error": f"Expected vct={expected_vct}, got {payload.get('vct')}"}

        # Check expiry
        if payload.get("exp", 0) < int(time.time()):
            return False, {"error": f"{expected_vct} has expired"}

        # Decode disclosures and verify hashes
        import hashlib, base64 as _b64
        sd_hashes = set(payload.get("_sd", []))
        disclosed: dict = {}

        for d_b64 in disclosures:
            hash_b64 = _b64.urlsafe_b64encode(
                hashlib.sha256(d_b64.encode()).digest()
            ).decode().rstrip("=")
            if hash_b64 not in sd_hashes:
                return False, {"error": "Disclosure hash not in _sd array"}
            d_data = json.loads(_b64url_decode(d_b64))
            if len(d_data) != 3:
                return False, {"error": "Malformed disclosure"}
            _, name, value = d_data
            disclosed[name] = value

        # Merge fixed claims with disclosed
        claims = {k: v for k, v in payload.items() if not k.startswith("_") and k not in ("iss","iat","exp","vct","cnf")}
        claims.update(disclosed)
        claims["_iss"] = payload.get("iss")
        claims["_cnf"] = payload.get("cnf")   # agent key delegation (if present)

        logger.info(f"[SD-JWT] ✓ {expected_vct} verified  iss={payload.get('iss','')[:40]}...")
        return True, claims

    except Exception as e:
        logger.error(f"[SD-JWT] ✗ {expected_vct} verification error: {e}")
        return False, {"error": str(e)}


async def verify_payment_credential(
    sd_jwt_presentation: str,
    required_claims: list[str] = None,
) -> Tuple[bool, dict]:
    """
    Verify an SD-JWT PaymentCredential presentation.

    Args:
        sd_jwt_presentation: The SD-JWT string the buyer agent presented.
        required_claims:     Claims that must be disclosed (default: payment_token).

    Returns:
        (True, {claim: value, ...})  on success
        (False, {"error": "..."})    on failure
    """
    if required_claims is None:
        required_claims = ["payment_token", "card_number", "exp_month", "exp_year",
                           "cvv", "card_network"]

    try:
        # Split: <JWT>~<d1>~<d2>~...~
        parts = sd_jwt_presentation.rstrip("~").split("~")
        jwt_token  = parts[0]
        disclosures = [p for p in parts[1:] if p]

        # Decode JWT structure
        jwt_parts = jwt_token.split(".")
        if len(jwt_parts) != 3:
            return False, {"error": "Invalid JWT structure"}
        header_b64, payload_b64, sig_b64 = jwt_parts

        # Verify issuer signature
        issuer_key, issuer_did = await _get_issuer_public_key()
        signing_input = f"{header_b64}.{payload_b64}".encode()
        sig_bytes = _b64url_decode(sig_b64)
        der_sig   = _p1363_to_der(sig_bytes)
        issuer_key.verify(der_sig, signing_input, ec.ECDSA(hashes.SHA256()))

        # Decode payload
        payload = json.loads(_b64url_decode(payload_b64))

        # Check expiry
        if payload.get("exp", 0) < int(time.time()):
            return False, {"error": "Credential expired"}

        # Check credential type
        if payload.get("vct") != "PaymentCredential":
            return False, {"error": f"Unexpected vct: {payload.get('vct')}"}

        sd_hashes = set(payload.get("_sd", []))

        # Verify and decode each disclosure
        disclosed_claims: dict = {}
        for d_b64 in disclosures:
            # Check hash is in _sd
            hash_b64 = base64.urlsafe_b64encode(
                hashlib.sha256(d_b64.encode()).digest()
            ).decode().rstrip("=")

            if hash_b64 not in sd_hashes:
                return False, {"error": "Disclosure hash not found in credential"}

            # Decode [salt, claim_name, claim_value]
            d_data = json.loads(_b64url_decode(d_b64))
            if len(d_data) != 3:
                return False, {"error": "Malformed disclosure"}
            _, claim_name, claim_value = d_data
            disclosed_claims[claim_name] = claim_value

        # Check all required claims were disclosed
        missing = [c for c in required_claims if c not in disclosed_claims]
        if missing:
            return False, {"error": f"Required claims not disclosed: {missing}"}

        # Attach issuer metadata to the result
        disclosed_claims["_issuer_did"] = issuer_did
        disclosed_claims["_issuer_verified"] = True

        logger.info(
            f"[SD-JWT] ✓ Verified PaymentCredential — "
            f"claims: {[k for k in disclosed_claims if not k.startswith('_')]}"
        )
        return True, disclosed_claims

    except InvalidSignature:
        # Key may be stale (issuer restarted) — bust cache and retry once inline
        global _cached_issuer_public_key, _cached_issuer_did
        if _cached_issuer_public_key is not None:
            logger.warning("[SD-JWT] Signature mismatch — busting issuer key cache and retrying once")
            _cached_issuer_public_key = None
            _cached_issuer_did = None
            try:
                fresh_key, _ = await _get_issuer_public_key()
                signing_input = f"{header_b64}.{payload_b64}".encode()
                sig_bytes2 = _b64url_decode(sig_b64)
                der_sig2   = _p1363_to_der(sig_bytes2)
                fresh_key.verify(der_sig2, signing_input, ec.ECDSA(hashes.SHA256()))
            except InvalidSignature:
                logger.warning("[SD-JWT] ✗ Issuer signature still invalid after key refresh")
                return False, {"error": "Invalid issuer signature — credential not trusted"}
        else:
            logger.warning("[SD-JWT] ✗ Issuer signature verification failed")
            return False, {"error": "Invalid issuer signature — credential not trusted"}
    except httpx.RequestError as e:
        logger.error(f"[SD-JWT] ✗ Cannot reach credential issuer: {e}")
        return False, {"error": "Credential issuer unreachable — cannot verify"}
    except Exception as e:
        logger.error(f"[SD-JWT] ✗ Verification error: {e}")
        return False, {"error": str(e)}
