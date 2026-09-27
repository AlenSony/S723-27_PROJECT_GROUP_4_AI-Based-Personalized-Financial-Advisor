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

from app.api.routes import auth, transactions, statements, chat, risk_profile, analytics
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
    await connect_to_mongo()
    await setup_chat_indexes()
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


@app.get("/", tags=["health"])
def health_check():
    """Simple liveness probe."""
    return {"status": "ok"}
