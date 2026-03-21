"""
Omni-Construction Orchestrator — FastAPI Application Entry Point
Blueprint §4: BIM Data Lake API — the central nervous system of the system.
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
import os
from pathlib import Path

from .api.routes import router
from .core.auth import seed_demo_users

app = FastAPI(
    title="Omni-Construction Orchestrator API",
    description=(
        "AI-Powered Construction Orchestrator for Uganda. "
        "Ground-First geotechnical logic | Professional-verified | "
        "n8n Automation Flywheel | UNBC2019 Compliance | 50% Time Reduction Target."
    ),
    version="1.0.0",
    contact={
        "name": "Construction Orchestrator Team",
        "url": "https://github.com/Rainbow-Musoke/-CodeDeployGitHubDemo",
    },
    license_info={
        "name": "Proprietary",
    },
)

# CORS for n8n and frontend dashboard
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("ALLOWED_ORIGINS", "*").split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router, prefix="/api")

# Serve frontend static files
_frontend_dir = Path(__file__).parent.parent / "frontend"
if _frontend_dir.exists():
    app.mount("/app", StaticFiles(directory=str(_frontend_dir), html=True), name="frontend")


@app.on_event("startup")
async def startup_event():
    seed_demo_users()


@app.get("/", tags=["Health"])
async def root():
    return {
        "system": "Omni-Construction Orchestrator",
        "version": "1.0.0",
        "status": "operational",
        "blueprint": {
            "five_nodes": [
                "Generative Intent Agent (Architect)",
                "Validation Agent (Structural/Civil Engineer)",
                "Live-BoQ Agent (Quantity Surveyor)",
                "Temporal Engine (Foreman)",
                "Insight Dashboard (Owner/Contractor)",
            ],
            "ground_first": "Active — Soil classification locks foundation before design begins",
            "n8n_flywheel": "Active — Trigger → Validate → Cost → Schedule → Notify",
            "time_reduction_target": "50%",
            "compliance": "Uganda National Building Code 2019 (UNBC2019)",
        },
        "docs": "/docs",
        "redoc": "/redoc",
    }


@app.get("/health", tags=["Health"])
async def health():
    return {"status": "healthy", "service": "construction-orchestrator"}


@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    return JSONResponse(
        status_code=500,
        content={"error": str(exc), "type": type(exc).__name__},
    )
