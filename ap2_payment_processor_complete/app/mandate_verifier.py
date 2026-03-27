"""
Verifiable Intent Mandate Verifier — Payment Processor

Verifies the three-layer KB-SD-JWT delegation chain:
  L2  (IntentMandate)  — signed by user key resolved from their did:key DID
  L3a (PaymentMandate) — signed by agent key taken from L2's cnf.jwk claim

Cross-reference check: sha256(L3a.transaction_id) == L3b.checkout_hash
The checkout_hash is already extracted and verified by the Merchant Server
(via L3b verification against the session) before reaching the processor.
"""
import base64
import hashlib
import json
import logging
import time
from typing import Tuple

import base58
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Crypto helpers
# ---------------------------------------------------------------------------

def _b64url_decode(s: str) -> bytes:
    s += "=" * (4 - len(s) % 4)
    return base64.urlsafe_b64decode(s)


def _p1363_to_der(sig_bytes: bytes) -> bytes:
    """Convert IEEE P1363 (raw 64-byte r||s) to DER."""
    if len(sig_bytes) != 64:
        raise ValueError(f"Expected 64-byte P1363 signature, got {len(sig_bytes)}")
    r = int.from_bytes(sig_bytes[:32], "big")
    s = int.from_bytes(sig_bytes[32:], "big")
    return encode_dss_signature(r, s)


def _resolve_did_key(did: str) -> ec.EllipticCurvePublicKey:
    """Decode EC P-256 public key directly from a did:key DID. No external call needed."""
    if not did.startswith("did:key:z"):
        raise ValueError(f"Unsupported DID method: {did[:30]}")
    encoded = did[9:]                        # strip "did:key:z"
    decoded = base58.b58decode(encoded)
    public_key_bytes = decoded[2:]           # strip 2-byte multicodec prefix
    return ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), public_key_bytes)


def _jwk_to_public_key(jwk: dict) -> ec.EllipticCurvePublicKey:
    """Load EC P-256 public key from a JWK dict."""
    from cryptography.hazmat.primitives.asymmetric.ec import EllipticCurvePublicNumbers, SECP256R1
    x = int.from_bytes(_b64url_decode(jwk["x"]), "big")
    y = int.from_bytes(_b64url_decode(jwk["y"]), "big")
    return EllipticCurvePublicNumbers(x, y, SECP256R1()).public_key()


def _verify_jwt_signature(
    header_b64: str,
    payload_b64: str,
    sig_b64: str,
    public_key: ec.EllipticCurvePublicKey,
) -> bool:
    """Return True if the ES256 JWT signature is valid."""
    try:
        signing_input = f"{header_b64}.{payload_b64}".encode()
        sig_bytes = _b64url_decode(sig_b64)
        der_sig   = _p1363_to_der(sig_bytes)
        public_key.verify(der_sig, signing_input, ec.ECDSA(hashes.SHA256()))
        return True
    except InvalidSignature:
        return False


def _decode_sd_jwt(sd_jwt: str):
    """Split and decode an SD-JWT. Returns (header, payload, h_b64, p_b64, sig_b64, disclosures)."""
    parts      = sd_jwt.rstrip("~").split("~")
    jwt_token  = parts[0]
    disclosures = [p for p in parts[1:] if p]
    jwt_parts = jwt_token.split(".")
    if len(jwt_parts) != 3:
        raise ValueError("Invalid JWT structure")
    h_b64, p_b64, sig_b64 = jwt_parts
    header  = json.loads(_b64url_decode(h_b64))
    payload = json.loads(_b64url_decode(p_b64))
    return header, payload, h_b64, p_b64, sig_b64, disclosures


# ---------------------------------------------------------------------------
# Generic mandate verifier
# ---------------------------------------------------------------------------

def _verify_mandate(
    sd_jwt: str,
    expected_vct: str,
    signer_key: ec.EllipticCurvePublicKey,
) -> Tuple[bool, dict]:
    """
    Verify any SD-JWT mandate.

    Checks:
      1. ES256 signature against signer_key
      2. vct matches expected_vct
      3. Not expired
      4. Each disclosure hash is in _sd

    Returns (True, {all_claims}) or (False, {"error": "..."}).
    """
    try:
        header, payload, h_b64, p_b64, sig_b64, disclosures = _decode_sd_jwt(sd_jwt)

        if not _verify_jwt_signature(h_b64, p_b64, sig_b64, signer_key):
            return False, {"error": f"Invalid signature on {expected_vct}"}

        if payload.get("vct") != expected_vct:
            return False, {"error": f"Expected vct={expected_vct}, got {payload.get('vct')}"}

        if payload.get("exp", 0) < int(time.time()):
            return False, {"error": f"{expected_vct} has expired"}

        sd_hashes = set(payload.get("_sd", []))
        disclosed: dict = {}
        for d_b64 in disclosures:
            hash_b64 = base64.urlsafe_b64encode(
                hashlib.sha256(d_b64.encode()).digest()
            ).decode().rstrip("=")
            if hash_b64 not in sd_hashes:
                return False, {"error": "Disclosure hash not in _sd array"}
            d_data = json.loads(_b64url_decode(d_b64))
            if len(d_data) != 3:
                return False, {"error": "Malformed disclosure"}
            _, name, value = d_data
            disclosed[name] = value

        # Merge fixed (non-private) claims with selectively-disclosed ones
        claims = {k: v for k, v in payload.items()
                  if not k.startswith("_") and k not in ("iss", "iat", "exp", "vct", "cnf")}
        claims.update(disclosed)
        claims["_iss"] = payload.get("iss")
        claims["_cnf"] = payload.get("cnf")   # key confirmation (agent key delegation)
        return True, claims

    except Exception as e:
        logger.error(f"[MANDATE-VERIFIER] {expected_vct} error: {e}")
        return False, {"error": str(e)}


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def verify_l2_mandate(sd_jwt: str, user_did: str) -> Tuple[bool, dict]:
    """
    Verify an L2 IntentMandate SD-JWT.

    The L2 must be signed by the user key embedded in their did:key DID.
    Returns (True, claims) where claims includes _cnf (the agent key delegation).
    """
    try:
        user_key = _resolve_did_key(user_did)
    except Exception as e:
        return False, {"error": f"Cannot resolve user DID '{user_did[:40]}': {e}"}

    ok, claims = _verify_mandate(sd_jwt, "IntentMandate", user_key)
    if ok:
        logger.info(f"[MANDATE-VERIFIER] ✓ L2 IntentMandate  user={user_did[:40]}...")
    else:
        logger.warning(f"[MANDATE-VERIFIER] ✗ L2 IntentMandate  {claims.get('error')}")
    return ok, claims


def verify_l3a_mandate(sd_jwt: str, agent_jwk: dict) -> Tuple[bool, dict]:
    """
    Verify an L3a PaymentMandate SD-JWT.

    The L3a must be signed by the agent key from L2's cnf.jwk claim.
    Returns (True, claims) where claims includes transaction_id.
    """
    try:
        agent_key = _jwk_to_public_key(agent_jwk)
    except Exception as e:
        return False, {"error": f"Cannot load agent JWK: {e}"}

    ok, claims = _verify_mandate(sd_jwt, "PaymentMandate", agent_key)
    if ok:
        logger.info(f"[MANDATE-VERIFIER] ✓ L3a PaymentMandate  txn={claims.get('transaction_id', '')[:16]}...")
    else:
        logger.warning(f"[MANDATE-VERIFIER] ✗ L3a PaymentMandate  {claims.get('error')}")
    return ok, claims


def verify_cross_reference(transaction_id: str, checkout_hash: str) -> bool:
    """
    Verify the cross-reference binding L3a to L3b.

    L3b.checkout_hash must equal sha256(L3a.transaction_id) encoded as base64url.
    This proves that the payment mandate and checkout mandate are for the same act.
    """
    computed = base64.urlsafe_b64encode(
        hashlib.sha256(transaction_id.encode()).digest()
    ).decode().rstrip("=")
    match = (computed == checkout_hash)
    if match:
        logger.info(f"[MANDATE-VERIFIER] ✓ Cross-reference OK  txn={transaction_id[:16]}...")
    else:
        logger.warning(
            f"[MANDATE-VERIFIER] ✗ Cross-reference FAIL  "
            f"computed={computed[:16]}...  got={checkout_hash[:16]}..."
        )
    return match
