import os
import asyncio
import logging
from motor.motor_asyncio import AsyncIOMotorClient

from app.ml.bank_loan_kb import BANK_LOAN_PRODUCTS_SEED

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def seed_bank_loan_products():
    """
    Idempotent script to load the bank loan knowledge base seed data 
    into the 'bank_loan_products' MongoDB collection.
    """
    mongo_uri = os.environ.get("MONGODB_URI", "mongodb://localhost:27017")
    db_name = os.environ.get("MONGODB_DB_NAME", "financial_advisor")
    
    client = AsyncIOMotorClient(mongo_uri)
    db = client[db_name]
    collection = db["bank_loan_products"]
    
    logger.info(f"Connected to MongoDB at {mongo_uri}, database: {db_name}")
    logger.info(f"Seeding {len(BANK_LOAN_PRODUCTS_SEED)} bank loan products...")
    
    upserted_count = 0
    for bank_data in BANK_LOAN_PRODUCTS_SEED:
        # Use bank_id as the unique identifier for upsert
        result = await collection.update_one(
            {"bank_id": bank_data["bank_id"]},
            {"$set": bank_data},
            upsert=True
        )
        upserted_count += 1
        
    logger.info(f"Successfully processed {upserted_count} bank records.")
    
if __name__ == "__main__":
    asyncio.run(seed_bank_loan_products())
