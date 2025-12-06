"""SQLAlchemy database models"""
from sqlalchemy import Column, String, Float, DateTime, JSON, Boolean, Text, create_engine
from sqlalchemy.ext.declarative import declarative_base
from datetime import datetime

Base = declarative_base()

class IntentMandate(Base):
    __tablename__ = "intent_mandates"

    id = Column(String, primary_key=True)
    user_id = Column(String, index=True, nullable=False)
    intent_text = Column(Text, nullable=False)
    conditions = Column(JSON, nullable=True)
    signature = Column(String, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    expires_at = Column(DateTime, nullable=False)
    is_valid = Column(Boolean, default=True)

class CartMandate(Base):
    __tablename__ = "cart_mandates"

    id = Column(String, primary_key=True)
    intent_mandate_id = Column(String, nullable=True)
    merchant_id = Column(String, index=True, nullable=False)
    user_id = Column(String, index=True, nullable=False)
    items = Column(JSON, nullable=False)
    total_price = Column(Float, nullable=False)
    merchant_signature = Column(String, nullable=False)
    user_signature = Column(String, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    is_valid = Column(Boolean, default=True)

class PaymentMandate(Base):
    __tablename__ = "payment_mandates"

    id = Column(String, primary_key=True)
    cart_mandate_id = Column(String, nullable=False)
    modality = Column(String, nullable=False)
    amount = Column(Float, nullable=False)
    credential_ref = Column(String, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    is_valid = Column(Boolean, default=True)

class Transaction(Base):
    __tablename__ = "transactions"

    id = Column(String, primary_key=True, index=True)
    payment_mandate_id = Column(String, index=True, nullable=False)
    merchant_id = Column(String, index=True, nullable=False)
    user_id = Column(String, index=True, nullable=False)
    amount = Column(Float, nullable=False)
    status = Column(String, default="pending")
    network = Column(String, nullable=False)
    fraud_score = Column(Float, nullable=True)
    fraud_reason = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

class User(Base):
    __tablename__ = "users"

    did = Column(String, primary_key=True, index=True)  # DID:key identifier
    user_id = Column(String, index=True, nullable=True)  # Legacy/display name
    public_key = Column(Text, nullable=False)
    did_document = Column(JSON, nullable=True)  # W3C DID Document
    created_at = Column(DateTime, default=datetime.utcnow)

class Merchant(Base):
    __tablename__ = "merchants"

    did = Column(String, primary_key=True, index=True)  # DID:key identifier
    merchant_id = Column(String, index=True, nullable=True)  # Legacy/display name
    business_name = Column(String, nullable=True)
    public_key = Column(Text, nullable=False)
    did_document = Column(JSON, nullable=True)  # W3C DID Document
    created_at = Column(DateTime, default=datetime.utcnow)

class Agent(Base):
    __tablename__ = "agents"

    did = Column(String, primary_key=True, index=True)  # DID:key identifier
    agent_id = Column(String, index=True, nullable=True)  # Legacy/display name
    agent_type = Column(String, nullable=False)  # shopping, merchant, fraud, payment_network
    public_key = Column(Text, nullable=False)
    private_key_encrypted = Column(Text, nullable=True)  # Encrypted private key for agent use
    did_document = Column(JSON, nullable=True)  # W3C DID Document
    created_at = Column(DateTime, default=datetime.utcnow)

class VerifiableCredential(Base):
    __tablename__ = "verifiable_credentials"
    
    credential_id = Column(String, primary_key=True)
    issuer_did = Column(String, index=True, nullable=False)
    subject_did = Column(String, index=True, nullable=False)
    credential_type = Column(String, index=True, nullable=False)
    credential_data = Column(JSON, nullable=False)
    issued_at = Column(DateTime, default=datetime.utcnow)
    expires_at = Column(DateTime, nullable=True)
    revoked = Column(Boolean, default=False)
    revoked_at = Column(DateTime, nullable=True)

class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(String, primary_key=True)
    action = Column(String, nullable=False)
    entity_type = Column(String, nullable=False)
    entity_id = Column(String, nullable=False)
    details = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
