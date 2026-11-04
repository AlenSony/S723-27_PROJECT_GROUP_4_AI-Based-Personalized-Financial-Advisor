"""
FastAPI application entry point.

Mounts:
  - /auth                 → app.api.routes.auth
  - /transactions         → app.api.routes.transactions
  - /statements           → app.api.routes.statements
  - /loan-recommendation  → app.api.routes.loan_recommendation
  - /chat                 → app.api.routes.chat

Lifecycle:
  - MongoDB connection is established at startup and closed at shutdown
    via the ``lifespan`` context manager.
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import auth, transactions, statements, chat, risk_profile, analytics, dashboard
from app.agents.loan_based_recommendation_agent import loan_recommendation
from app.db.mongo import connect_to_mongo, close_mongo_connection
from app.db.chat_repository import setup_chat_indexes


# ── Lifespan ──────────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup / shutdown lifecycle hook.

    - **Startup**: establishes the Motor MongoDB connection, creates indexes.
    - **Shutdown**: closes the MongoDB connection cleanly.
    """
    from app.services.llm_gateway import validate_models_on_startup
    await connect_to_mongo()
    await setup_chat_indexes()
    
    # Run in background or synchronous since it's an async context manager but the function is sync
    import asyncio
    loop = asyncio.get_event_loop()
    loop.run_in_executor(None, validate_models_on_startup)

    yield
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
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost",
        "http://localhost:3000",
        "http://localhost:5500",
        "http://localhost:8080",
        "http://localhost:50634",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:5500",
        "http://127.0.0.1:8080",
    ],
    allow_origin_regex=r"http://localhost:\d+",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routers ───────────────────────────────────────────────────────────────────
app.include_router(auth.router)
app.include_router(transactions.router)
app.include_router(statements.router)
app.include_router(loan_recommendation.router)
app.include_router(chat.router)
app.include_router(risk_profile.router)
app.include_router(analytics.router)
app.include_router(dashboard.router)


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
