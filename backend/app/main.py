"""
FastAPI application entry point.

Mounts:
  - /auth          → app.api.routes.auth
  - /transactions  → app.api.routes.transactions
  - /statements    → app.api.routes.statements

Lifecycle:
  - MongoDB connection is established at startup and closed at shutdown
    via the ``lifespan`` context manager.
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import auth, transactions, statements
from app.db.mongo import connect_to_mongo, close_mongo_connection


# ── Lifespan ──────────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup / shutdown lifecycle hook.

    - **Startup**: establishes the Motor MongoDB connection and creates indexes.
    - **Shutdown**: closes the MongoDB connection cleanly.
    """
    await connect_to_mongo()
    yield
    await close_mongo_connection()


app = FastAPI(
    title="Financial Advisor API",
    description=(
        "Backend API for the Financial Advisor app. Exposes user authentication, "
        "statement upload, job-status polling, and transaction categorization endpoints."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

# ── CORS ──────────────────────────────────────────────────────────────────────
# Allows the Flutter web dev server (typical ports 8080 / 5500 / 3000) and any
# localhost origin to call these endpoints during local development.
#
# allow_headers=["*"] includes the Authorization header needed for JWT auth.
#
# TODO: Before any real deployment, replace the wildcard localhost pattern with
#       the exact origin(s) of your production Flutter web build or app server
#       to avoid opening these APIs to every page running on localhost.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost",
        "http://localhost:3000",
        "http://localhost:5500",
        "http://localhost:8080",
        "http://localhost:50634",  # Flutter web default debug port
        "http://127.0.0.1:3000",
        "http://127.0.0.1:5500",
        "http://127.0.0.1:8080",
    ],
    allow_origin_regex=r"http://localhost:\d+",  # catches any localhost:<port>
    allow_credentials=True,
    allow_methods=["*"],
    # Explicitly includes Authorization header (required for JWT Bearer tokens).
    allow_headers=["*"],
)

# ── Routers ───────────────────────────────────────────────────────────────────
app.include_router(auth.router)
app.include_router(transactions.router)
app.include_router(statements.router)


@app.get("/", tags=["health"])
def health_check():
    """Simple liveness probe."""
    return {"status": "ok"}
