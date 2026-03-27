"""Demo Merchant Server — UCP-compliant seller endpoint (port 8081)

Owns: product catalog, checkout session lifecycle.
Delegates: payment authorization to the Payment Processor (port 8080).

This is the separation the standard UCP flow requires:
  Browser (buyer) → Merchant Server (what to buy, at what price)
                         ↓  calls at completion
                    Payment Processor (fraud scoring, payment network)
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
import logging

from app.routes import profile, catalog, sessions

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Demo Merchant Server",
    description="UCP-compliant merchant — catalog and checkout sessions",
    version="1.0.0",
    docs_url="/docs",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(profile.router, tags=["ucp-discovery"])
app.include_router(catalog.router, prefix="/api/v1/ucp", tags=["catalog"])
app.include_router(sessions.router, prefix="/api/v1/ucp", tags=["sessions"])


@app.get("/health")
async def health():
    return {"status": "healthy", "service": "Demo Merchant Server", "port": 8081}


if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8081, reload=True)
