"""User registration and management endpoints"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from app.models import User
from app.database import get_db_session
from app.crypto_utils import KeyManager

router = APIRouter()

class UserRegistration(BaseModel):
    user_id: str
    public_key: str

@router.post("/register")
async def register_user(req: UserRegistration):
    """Register a new user with their public key"""
    
    # Validate public key format
    try:
        KeyManager.load_public_key(req.public_key)
    except Exception as e:
        raise HTTPException(400, f"Invalid public key format: {str(e)}")
    
    session = get_db_session()
    try:
        # Check if user already exists
        existing_user = session.query(User).filter_by(user_id=req.user_id).first()
        if existing_user:
            raise HTTPException(409, "User already registered")
        
        # Create new user
        new_user = User(
            user_id=req.user_id,
            public_key=req.public_key
        )
        session.add(new_user)
        session.commit()
        
        return {
            "user_id": req.user_id,
            "status": "registered",
            "message": "User successfully registered"
        }
    finally:
        session.close()

@router.post("/generate-keys")
async def generate_keys_and_register(user_id: str):
    """Generate ECDSA key pair and register user (DEMO ONLY)"""
    
    session = get_db_session()
    try:
        # Check if user already exists
        existing_user = session.query(User).filter_by(user_id=user_id).first()
        if existing_user:
            raise HTTPException(409, "User already registered")
        
        # Generate key pair
        private_key, public_key = KeyManager.generate_key_pair()
        
        # Serialize keys
        private_key_pem = KeyManager.serialize_private_key(private_key)
        public_key_pem = KeyManager.serialize_public_key(public_key)
        
        # Auto-register user with public key
        new_user = User(
            user_id=user_id,
            public_key=public_key_pem
        )
        session.add(new_user)
        session.commit()
        
        return {
            "user_id": user_id,
            "private_key": private_key_pem,
            "public_key": public_key_pem,
            "status": "registered",
            "warning": "Save private key securely. It will not be stored on server."
        }
    finally:
        session.close()

@router.get("/{user_id}")
async def get_user(user_id: str):
    """Get user information"""
    
    session = get_db_session()
    try:
        user = session.query(User).filter_by(user_id=user_id).first()
        if not user:
            raise HTTPException(404, "User not found")
        
        return {
            "user_id": user.user_id,
            "public_key": user.public_key,
            "created_at": user.created_at.isoformat()
        }
    finally:
        session.close()
