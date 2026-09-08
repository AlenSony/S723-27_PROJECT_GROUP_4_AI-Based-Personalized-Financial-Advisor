"""
FastAPI application entry point.

Mounts:
  - /auth            → app.api.routes.auth
  - /transactions    → app.api.routes.transactions
  - /statements      → app.api.routes.statements
  - /loan            → app.api.routes.loan
  - /recommendations → app.api.routes.recommendations
  - /chat            → app.api.routes.chat

Lifecycle:
  - MongoDB connection is established at startup and closed at shutdown
    via the ``lifespan`` context manager.
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import auth, transactions, statements, loan, recommendations, chat
from app.db.mongo import connect_to_mongo, close_mongo_connection


# ── Lifespan ──────────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup / shutdown lifecycle hook.

    - **Startup**: establishes the Motor MongoDB connection, creates indexes,
      and prints all registered routes.
    - **Shutdown**: closes the MongoDB connection cleanly.
    """
    await connect_to_mongo()

    print("\n--- Registered FastAPI Routes ---")
    for route in app.routes:
        methods = getattr(route, "methods", None)
        methods_str = f" [{', '.join(methods)}]" if methods else ""
        print(f"Path: {route.path}{methods_str}")
    print("---------------------------------\n")

    yield
    await close_mongo_connection()


app = FastAPI(
    title="Financial Advisor API",
    description=(
        "Backend API for the Financial Advisor app. Exposes user authentication, "
        "statement upload, job-status polling, transaction categorization, loan recommendations, "
        "and RAG chatbot endpoints."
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
app.include_router(loan.router)
app.include_router(recommendations.router)
app.include_router(chat.router)


@app.get("/", tags=["health"])
def health_check():
    """Simple liveness probe."""
    return {"status": "ok"}
