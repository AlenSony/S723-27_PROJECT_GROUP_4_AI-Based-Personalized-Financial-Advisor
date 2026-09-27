"""
Initialization script for loan products collections in MongoDB.
Creates necessary indexes for `loan_products` and `ingestion_runs`.
"""

import asyncio
import logging
import os
import sys

# Add the backend directory to sys.path to allow importing from app
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from motor.motor_asyncio import AsyncIOMotorClient

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def init_loan_products_indexes() -> None:
    uri = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
    db_name = os.getenv("MONGODB_DB_NAME", "financial_advisor")

    logger.info(f"Connecting to MongoDB at {uri} (db={db_name})...")
    client = AsyncIOMotorClient(uri)
    db = client[db_name]

    try:
        # ── loan_products Indexes ──
        # Compound unique index on (bank_code, product_id) to make upserts idempotent
        await db.loan_products.create_index(
            [("bank_code", 1), ("product_id", 1)],
            unique=True,
            name="idx_loan_products_unique_upsert"
        )
        
        # Index on loan_type + is_stale for fast deterministic pre-filtering before vector search
        await db.loan_products.create_index(
            [("loan_type", 1), ("is_stale", 1)],
            name="idx_loan_products_filtering"
        )
        
        logger.info("Indexes created successfully for `loan_products` collection.")

        # ── ingestion_runs Indexes ──
        # Simple index for queries auditing runs by bank
        await db.ingestion_runs.create_index(
            [("bank_code", 1), ("started_at", -1)],
            name="idx_ingestion_runs_bank_time"
        )
        
        logger.info("Indexes created successfully for `ingestion_runs` collection.")

    except Exception as e:
        logger.error(f"Error creating indexes: {e}")
    finally:
        client.close()
        logger.info("MongoDB connection closed.")

if __name__ == "__main__":
    asyncio.run(init_loan_products_indexes())
