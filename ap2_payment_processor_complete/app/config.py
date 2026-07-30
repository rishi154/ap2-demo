"""Application configuration"""
import os
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    APP_NAME: str = "AP2 Payment Processor"
    DEBUG: bool = os.getenv("DEBUG", "true").lower() == "true"
    HOST: str = os.getenv("HOST", "0.0.0.0")
    PORT: int = int(os.getenv("PORT", 8000))

    # Database - with SQLite as default for local dev
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        "sqlite:///./ap2_processor.db"  # SQLite for easy local testing
    )

    # Payment Network Endpoints
    VISA_ENDPOINT: str = os.getenv("VISA_ENDPOINT", "https://api.visa.com/authorize")
    MASTERCARD_ENDPOINT: str = os.getenv("MASTERCARD_ENDPOINT", "https://api.mastercard.com/authorize")
    AMEX_ENDPOINT: str = os.getenv("AMEX_ENDPOINT", "https://api.amex.com/authorize")

    # Security
    SIGNATURE_ALGORITHM: str = "ECDSA"
    FRAUD_THRESHOLD: float = float(os.getenv("FRAUD_THRESHOLD", "0.7"))

    # Mandate crypto enforcement.
    # When True (production): the full SD-JWT mandate chain must be present and
    # cryptographically verified — no demo_sig_ skips, no optional L3a, and a
    # mandate's is_valid flag is derived from crypto, never assumed.
    # When False (demo/dev, default): legacy permissive behavior is preserved.
    STRICT_MANDATE_VERIFICATION: bool = os.getenv(
        "STRICT_MANDATE_VERIFICATION", "false"
    ).lower() == "true"

    # Wallet key custody (P0.1). When False, the server refuses to generate/hold user
    # private keys: /users/generate-keys is disabled and the server will not sign a
    # user's IntentMandate on their behalf — keys live in the client wallet and the user
    # signs in-browser. Defaults True during the wallet migration so the demo keeps
    # working; set to False for wallet-custody (the target).
    ALLOW_SERVER_KEYGEN: bool = os.getenv("ALLOW_SERVER_KEYGEN", "true").lower() == "true"

    # Google Vertex AI
    GOOGLE_PROJECT_ID: str = os.getenv("GOOGLE_PROJECT_ID", "")
    GOOGLE_LOCATION: str = os.getenv("GOOGLE_LOCATION", "us-central1")
    MODEL: str = os.getenv("MODEL", "gemini-pro")
    
    # Global Payments Transnox Gateway
    GLOBAL_PAYMENTS_GATEWAY_URL: str = os.getenv("GLOBAL_PAYMENTS_GATEWAY_URL", "https://stagegw.transnox.com/servlets/Transnox_API_server")
    GLOBAL_PAYMENTS_TERMINAL_ID: str = os.getenv("GLOBAL_PAYMENTS_TERMINAL_ID", "18684561000001")
    GLOBAL_PAYMENTS_API_KEY: str = os.getenv("GLOBAL_PAYMENTS_API_KEY", "ND38ZA6J1M6IW3YMWZPLSWG8FWEJ72F1")
    DEFAULT_TAX_RATE: float = float(os.getenv("DEFAULT_TAX_RATE", "0.0825"))
    
    # Identity Provider: "local" or "entra"
    DID_PROVIDER: str = os.getenv("DID_PROVIDER", "local")
    VC_PROVIDER: str = os.getenv("VC_PROVIDER", "local")
    
    # Microsoft Entra Verified ID
    ENTRA_TENANT_ID: str = os.getenv("ENTRA_TENANT_ID", "")
    ENTRA_CLIENT_ID: str = os.getenv("ENTRA_CLIENT_ID", "")
    ENTRA_CLIENT_SECRET: str = os.getenv("ENTRA_CLIENT_SECRET", "")
    ENTRA_ISSUER_DID: str = os.getenv("ENTRA_ISSUER_DID", "")
    ENTRA_VERIFIER_DID: str = os.getenv("ENTRA_VERIFIER_DID", "")
    ENTRA_API_ENDPOINT: str = os.getenv("ENTRA_API_ENDPOINT", "")

    class Config:
        env_file = ".env"
        case_sensitive = True

settings = Settings()
