"""AP2 Payment Processor Backend - Global Payments Implementation"""
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import uvicorn
import logging
import os
from contextlib import contextmanager

from app.config import settings
from app.database import init_db, get_db
from app.routes import mandates_working as mandates, transactions, users, agent, multi_agent

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="AP2 Payment Processor",
    description="Global Payments Agent Payments Protocol Implementation",
    version="0.1.0",
    docs_url="/docs",
    openapi_url="/openapi.json"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(users.router, prefix="/api/v1/users", tags=["users"])
app.include_router(agent.router, prefix="/api/v1/agent", tags=["agent"])
app.include_router(multi_agent.router, prefix="/api/v1/multi-agent", tags=["multi-agent"])
app.include_router(mandates.router, prefix="/api/v1/mandates", tags=["mandates"])
app.include_router(transactions.router, prefix="/api/v1/transactions", tags=["transactions"])

@app.on_event("startup")
async def startup_event():
    logger.info("Starting AP2 Payment Processor Backend")
    try:
        init_db()
        logger.info("✓ Database initialized successfully")
        
        # Seed initial users
        from app.models import User
        import json
        session = get_db().__next__()
        try:
            existing_user = session.query(User).filter_by(user_id='user_demo').first()
            if not existing_user:
                with open('test_keys.json', 'r') as f:
                    test_keys = json.load(f)
                
                user = User(user_id='user_demo', public_key=test_keys['user']['public_key'])
                merchant = User(user_id='merchant_demo_001', public_key=test_keys['merchant']['public_key'])
                session.add(user)
                session.add(merchant)
                session.commit()
                logger.info("✓ Test users seeded successfully")
        finally:
            session.close()
            
    except Exception as e:
        logger.error(f"Startup warning: {str(e)}")

@app.on_event("shutdown")
async def shutdown_event():
    logger.info("Shutting down AP2 Payment Processor Backend")

@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "service": "AP2 Payment Processor",
        "version": "0.1.0"
    }

# Root route removed to allow static file serving

@app.get("/public_keys.json")
async def get_public_keys():
    """Serve public keys only for frontend"""
    import json
    try:
        with open('public_keys.json', 'r') as f:
            return json.load(f)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Public keys not found")

# Mount static files for frontend (after all API routes)
if os.path.exists("../ap2_frontend_updated"):
    app.mount("/", StaticFiles(directory="../ap2_frontend_updated", html=True), name="static")

if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG
    )