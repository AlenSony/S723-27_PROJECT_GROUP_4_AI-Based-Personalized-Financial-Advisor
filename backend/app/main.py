"""
FastAPI application entry point.

Mounts:
  - /loans                → app.api.routes.loan_tracking
  - /auth                 → app.api.routes.auth
  - /transactions         → app.api.routes.transactions
  - /statements           → app.api.routes.statements
  - /loan-recommendation  → app.api.routes.loan_recommendation
  - /chat                 → app.api.routes.chat
  - /market-analysis      → app.api.routes.market_analysis

Lifecycle:
  - MongoDB connection is established at startup and closed at shutdown
    via the ``lifespan`` context manager.
"""
from contextlib import asynccontextmanager
import asyncio
import os
from dotenv import load_dotenv

load_dotenv()

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import auth, transactions, statements, chat, risk_profile, analytics, dashboard, market_analysis, investment_plan
from app.api.routes import mutual_funds
from app.services.fund_data import refresh_loop
from app.api.routes import financial_snapshot, loan_tracking
from app.agents.loan_based_recommendation_agent import loan_recommendation
from app.db.mongo import connect_to_mongo, close_mongo_connection
from app.db.chat_repository import setup_chat_indexes


# ── Lifespan ──────────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup / shutdown lifecycle hook.

    - **Startup**: establishes the Motor MongoDB connection, creates indexes,
      loads persisted market scan snapshot, and starts background scan loop.
    - **Shutdown**: stops background scan loop and closes the MongoDB connection.
    """
    from app.services.llm_gateway import validate_models_on_startup
    from app.services.investment_analysis_service import (
        load_persisted_scan_on_startup,
        start_background_scan_loop,
        stop_background_scan_loop,
    )
    await connect_to_mongo()
    await setup_chat_indexes()
    await load_persisted_scan_on_startup()
    start_background_scan_loop()

    asyncio.get_running_loop().run_in_executor(None, validate_models_on_startup)
    funds_task = asyncio.create_task(refresh_loop(), name="daily-mutual-funds")
    try:
        yield
    finally:
        funds_task.cancel()
        await asyncio.gather(funds_task, return_exceptions=True)
        await stop_background_scan_loop()
        await close_mongo_connection()


app = FastAPI(
    title="Financial Advisor API",
    description=(
        "Backend API for the Financial Advisor app. Exposes user authentication, "
        "statement upload, job-status polling, transaction categorization, "
        "loan affordability assessment, and chat endpoints."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

# ── CORS ──────────────────────────────────────────────────────────────────────
_default_cors_origins = [
    "http://localhost",
    "http://localhost:3000",
    "http://localhost:5500",
    "http://localhost:8080",
    "http://localhost:50634",
    "http://127.0.0.1:3000",
    "http://127.0.0.1:5500",
    "http://127.0.0.1:8080",
]
_cors_origins = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", ",".join(_default_cors_origins)).split(",")
    if origin.strip()
]
_allow_localhost_ports = os.getenv("APP_ENV", "development").strip().lower() not in {"production", "prod"}

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_origin_regex=r"http://localhost:\d+" if _allow_localhost_ports else None,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routers ───────────────────────────────────────────────────────────────────
app.include_router(auth.router)
app.include_router(transactions.router)
app.include_router(statements.router)
app.include_router(loan_recommendation.router)
app.include_router(loan_tracking.router)
app.include_router(chat.router)
app.include_router(risk_profile.router)
app.include_router(analytics.router)
app.include_router(market_analysis.router)
app.include_router(investment_plan.router)
app.include_router(mutual_funds.router)
app.include_router(dashboard.router)
app.include_router(financial_snapshot.router)


@app.get("/", tags=["health"])
def health_check():
    """Simple liveness probe."""
    return {"status": "ok"}


@app.get("/debug/llm-health", tags=["debug"])
def llm_health_status():
    """Internal debug endpoint showing current model health status.

    Shows which models are in cooldown, cached rate-limit header snapshots,
    and last success timestamps.  Not authenticated — intended for local
    development only.
    """
    from app.services.llm_gateway import get_health_tracker
    from app.config.model_fallback import get_fallback_chain

    tracker = get_health_tracker()
    return {
        "fallback_chain": get_fallback_chain(),
        "model_status": tracker.get_status(),
    }
