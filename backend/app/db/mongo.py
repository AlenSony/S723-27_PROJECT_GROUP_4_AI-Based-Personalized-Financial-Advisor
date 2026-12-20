"""
Async MongoDB connection management for FastAPI.

Uses Motor (``motor.motor_asyncio``) so every database call is non-blocking,
matching FastAPI's async route handlers.

Lifecycle
---------
``connect_to_mongo()`` / ``close_mongo_connection()`` are wired into
FastAPI's lifespan context manager in ``app/main.py``.  The client is
created **once** at startup and reused for the lifetime of the process.

Environment
-----------
- ``MONGODB_URI``       – connection string (default ``mongodb://localhost:27017``)
- ``MONGODB_DB_NAME``   – database name     (default ``financial_advisor``)
"""

import logging
import os

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase

logger = logging.getLogger(__name__)

# ── Module-level singletons ────────────────────────────────────────────────────

_client: AsyncIOMotorClient | None = None
_database: AsyncIOMotorDatabase | None = None


# ── Public accessors ──────────────────────────────────────────────────────────


def get_database() -> AsyncIOMotorDatabase:
    """Return the Motor database handle.

    Must be called **after** ``connect_to_mongo()`` has run (i.e. after
    the FastAPI ``lifespan`` startup phase).  Raises ``RuntimeError`` if
    the connection has not been established yet.
    """
    if _database is None:
        raise RuntimeError(
            "MongoDB connection not initialised. "
            "Ensure connect_to_mongo() is called during application startup."
        )
    return _database


# ── Lifecycle functions ───────────────────────────────────────────────────────


async def connect_to_mongo() -> None:
    """Create the Motor client, select the database, and build indexes.

    Intended to be called once from FastAPI's startup/lifespan hook.
    """
    global _client, _database  # noqa: PLW0603

    uri = os.getenv("MONGODB_URI") or os.getenv("MONGO_URI") or "mongodb://localhost:27017"
    db_name = os.getenv("MONGODB_DB_NAME") or os.getenv("MONGO_DB_NAME") or "financial_advisor"

    logger.info("Connecting to MongoDB at %s (db=%s)…", uri, db_name)
    try:
        motor_client = AsyncIOMotorClient(uri, serverSelectionTimeoutMS=2000)
        await motor_client.admin.command("ping")
        _client = motor_client
        _database = _client[db_name]
        logger.info("Connected to MongoDB server successfully.")
    except Exception as exc:
        if os.getenv("APP_ENV", "development").strip().lower() in {"production", "prod"}:
            motor_client.close()
            raise RuntimeError("MongoDB is unavailable in production; refusing to start without persistence.") from exc
        logger.warning(
            "Could not connect to MongoDB server at %s (%s). "
            "Falling back to in-memory database (mongomock_motor) for local development.",
            uri,
            exc,
        )
        from mongomock_motor import AsyncMongoMockClient

        mock_client = AsyncMongoMockClient()
        _client = mock_client
        _database = _client[db_name]

    # ── Indexes ────────────────────────────────────────────────────────────
    # Unique index on users.email — prevents duplicate registrations and
    # speeds up login lookups.
    await _database.users.create_index("email", unique=True)

    # Compound index on statements for efficient per-user, reverse-chrono
    # queries (used by the /statements/history endpoint).
    await _database.statements.create_index(
        [("user_id", 1), ("created_at", -1)],
    )

    # ── Transactions Indexes ──
    # _id is automatically unique and indexed (transaction_id).
    await _database.transactions.create_index([("user_id", 1), ("date", 1)])
    await _database.transactions.create_index([("user_id", 1), ("category", 1)])
    await _database.transactions.create_index([("user_id", 1), ("payee_id", 1)])
    await _database.payee_category_preferences.create_index(
        [("user_id", 1), ("kind", 1), ("payee", 1)], unique=True
    )

    # ── Profiles & Summaries Indexes ──
    await _database.user_payee_profiles.create_index(
        [("user_id", 1), ("payee_id", 1)], unique=True
    )
    await _database.monthly_summaries.create_index(
        [("user_id", 1), ("month", 1)], unique=True
    )
    await _database.user_risk_profiles.create_index(
        "user_id", unique=True
    )
    await _database.user_risk_profile_history.create_index(
        [("user_id", 1), ("computed_at", -1)]
    )

    # ── Spending Analysis Indexes ──
    await _database.spending_analysis.create_index(
        [("user_id", 1), ("month", 1)], unique=True
    )
    await _database.user_budget_caps.create_index(
        [("user_id", 1), ("category", 1)], unique=True
    )

    # ── Loan Schemes Indexes ──
    await _database.loan_schemes.create_index([("loan_type", 1)])
    await _database.loan_schemes.create_index([("min_credit_score", 1)])
    await _database.loan_schemes.create_index([("min_income_monthly", 1)])

    await _database.user_loans.create_index([("user_id", 1), ("loan_id", 1)])
    await _database.loan_matches.create_index([("user_id", 1), ("status", 1)])
    await _database.loan_payments.create_index(
        [("user_id", 1), ("loan_id", 1), ("month_number", 1)]
    )
    # A debit can fund only one instalment, even across concurrent requests.
    await _database.loan_payments.create_index(
        [("user_id", 1), ("active_transaction_ids", 1)], unique=True,
        partialFilterExpression={"active_transaction_ids": {"$exists": True}},
    )

    logger.info("MongoDB connected; indexes ensured on collections.")


async def close_mongo_connection() -> None:
    """Close the Motor client.  Called from FastAPI's shutdown/lifespan hook."""
    global _client, _database  # noqa: PLW0603

    if _client is not None:
        _client.close()
        logger.info("MongoDB connection closed.")

    _client = None
    _database = None
