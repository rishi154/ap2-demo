"""Seed initial users with their public keys"""
import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import json
from app.database import get_db_session, init_db
from app.models import User

def seed_users():
    """Register test users with their public keys"""
    
    # Initialize database
    init_db()
    
    # Load test keys
    with open('test_keys.json', 'r') as f:
        test_keys = json.load(f)
    
    session = get_db_session()
    try:
        # Check if users already exist
        existing_user = session.query(User).filter_by(user_id='user_demo').first()
        if existing_user:
            print("Users already seeded")
            return
        
        # Register user
        user = User(
            user_id='user_demo',
            public_key=test_keys['user']['public_key']
        )
        session.add(user)
        
        # Register merchant
        merchant = User(
            user_id='merchant_demo_001',
            public_key=test_keys['merchant']['public_key']
        )
        session.add(merchant)
        
        session.commit()
        print("✓ Successfully seeded users:")
        print("  - user_demo")
        print("  - merchant_demo_001")
        
    except Exception as e:
        print(f"Error seeding users: {str(e)}")
        session.rollback()
    finally:
        session.close()

if __name__ == "__main__":
    seed_users()
