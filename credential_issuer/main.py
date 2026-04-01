"""
Mock Bank Credential Issuer — port 8082

Issues SD-JWT PaymentCredentials to buyer agents.
In a real deployment this would be a bank or card network.

The SD-JWT contains selectively-disclosable payment claims:
  payment_token  — opaque token reference (audit trail)
  card_number    — test PAN (in production: a network token, never raw PAN)
  exp_month / exp_year / cvv — card details
  card_network   — VISA / MASTERCARD
  currency       — ISO 4217
  max_amount     — spending limit in minor units

The buyer agent presents a subset of these claims to the merchant at checkout.
The merchant verifies the issuer's ECDSA signature before trusting any claim.
"""
import base64
import hashlib
import json
import logging
import os
import secrets
import time
import uvicorn
from typing import Optional

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Mock Bank Credential Issuer",
    description="Issues SD-JWT PaymentCredentials — simulates a bank or card network",
    version="1.0.0",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
    allow_credentials=True,
)

# Generated once on startup — survives for the lifetime of this process
_issuer_private_key: ec.EllipticCurvePrivateKey = None
_issuer_public_key: ec.EllipticCurvePublicKey = None
ISSUER_DID: str = None


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def _sign_jwt(header: dict, payload: dict) -> str:
    """Sign a compact JWT with the issuer's ECDSA P-256 key (ES256)."""
    h = _b64url(json.dumps(header, separators=(",", ":")).encode())
    p = _b64url(json.dumps(payload, separators=(",", ":")).encode())
    signing_input = f"{h}.{p}".encode()
    der_sig = _issuer_private_key.sign(signing_input, ec.ECDSA(hashes.SHA256()))
    # JWT requires P1363 format (raw r||s), not DER
    r, s = decode_dss_signature(der_sig)
    sig_bytes = r.to_bytes(32, "big") + s.to_bytes(32, "big")
    return f"{h}.{p}.{_b64url(sig_bytes)}"


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

class IssueRequest(BaseModel):
    user_did: str
    max_amount: int = 500000          # minor units, default $5000
    public_key_jwk: Optional[dict] = None   # user's EC P-256 public key in JWK format


@app.post("/credentials/issue")
async def issue_credential(req: IssueRequest):
    """
    Issue an SD-JWT PaymentCredential for a buyer agent.

    In production, the bank would:
      - Look up the user's account linked to this DID
      - Request a network token from Visa/Mastercard (never return raw PAN)
      - Sign the SD-JWT with the bank's private key

    Here we use Visa test card details so the Global Payments test gateway
    accepts them. The selectively-disclosed structure is production-accurate.
    """
    claims = [
        ("payment_token", f"tok_visa_{abs(hash(req.user_did)) % 10**10:010d}"),
        ("card_number",   "4111111111111111"),   # Visa test PAN
        ("exp_month",     "12"),
        ("exp_year",      "25"),
        ("cvv",           "123"),
        ("card_network",  "VISA"),
        ("currency",      "USD"),
        ("max_amount",    req.max_amount),
    ]

    disclosures: list[str] = []
    sd_hashes:   list[str] = []

    for claim_name, claim_value in claims:
        salt = secrets.token_urlsafe(16)
        disclosure_json = json.dumps([salt, claim_name, claim_value], separators=(",", ":"))
        disclosure_b64  = _b64url(disclosure_json.encode())
        disclosures.append(disclosure_b64)
        sd_hashes.append(_b64url(hashlib.sha256(disclosure_b64.encode()).digest()))

    now = int(time.time())
    payload = {
        "iss":     ISSUER_DID,
        "sub":     req.user_did,
        "iat":     now,
        "exp":     now + 86400 * 365,          # 1 year
        "vct":     "PaymentCredential",
        "_sd":     sd_hashes,
        "_sd_alg": "sha-256",
    }
    # cnf.jwk — key confirmation: proves the holder controls this public key.
    # Enables the credential chain: L1 confirms user key → user signs L2 → L2 confirms agent key → agent signs L3.
    if req.public_key_jwk:
        payload["cnf"] = {"jwk": req.public_key_jwk}
    header = {"alg": "ES256", "typ": "sd+jwt"}

    jwt_token = _sign_jwt(header, payload)
    # SD-JWT wire format: <JWT>~<disclosure1>~<disclosure2>~...~
    sd_jwt = jwt_token + "~" + "~".join(disclosures) + "~"

    logger.info(f"✓ Issued PaymentCredential  sub={req.user_did[:40]}...")
    return {
        "sd_jwt":            sd_jwt,
        "issuer_did":        ISSUER_DID,
        "credential_type":   "PaymentCredential",
        "user_did":          req.user_did,
        "disclosable_claims": [c[0] for c in claims],
    }


@app.get("/issuer/public-key")
async def get_public_key():
    """Return the issuer's PEM public key — verifiers fetch this to check credential signatures."""
    pem = _issuer_public_key.public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode()
    return {"issuer_did": ISSUER_DID, "public_key_pem": pem, "algorithm": "ES256"}


@app.get("/health")
async def health():
    return {"status": "healthy", "issuer_did": ISSUER_DID}


# ---------------------------------------------------------------------------
# Startup
# ---------------------------------------------------------------------------

KEY_FILE = "issuer_key.pem"


def _load_or_generate_key() -> ec.EllipticCurvePrivateKey:
    """Load the issuer key from disk, or generate and persist a new one."""
    if os.path.exists(KEY_FILE):
        with open(KEY_FILE, "rb") as f:
            key = serialization.load_pem_private_key(f.read(), password=None)
        logger.info(f"🏦 Loaded existing issuer key from {KEY_FILE}")
        return key
    key = ec.generate_private_key(ec.SECP256R1())
    with open(KEY_FILE, "wb") as f:
        f.write(key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        ))
    logger.info(f"🏦 Generated new issuer key — saved to {KEY_FILE}")
    return key


@app.on_event("startup")
async def startup():
    global _issuer_private_key, _issuer_public_key, ISSUER_DID

    _issuer_private_key = _load_or_generate_key()
    _issuer_public_key  = _issuer_private_key.public_key()

    # Derive did:key from public key (same approach as user DIDs)
    pub_bytes = _issuer_public_key.public_bytes(
        serialization.Encoding.X962,
        serialization.PublicFormat.UncompressedPoint,
    )
    import base58
    prefixed = bytes([0x12, 0x00]) + pub_bytes   # P-256 multicodec prefix
    ISSUER_DID = f"did:key:z{base58.b58encode(prefixed).decode()}"

    logger.info("🏦 Mock Bank Credential Issuer started on port 8082")
    logger.info(f"   Issuer DID : {ISSUER_DID[:55]}...")
    logger.info("   POST /credentials/issue  — issue SD-JWT PaymentCredential")
    logger.info("   GET  /issuer/public-key  — PEM public key for verifiers")


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8082)
