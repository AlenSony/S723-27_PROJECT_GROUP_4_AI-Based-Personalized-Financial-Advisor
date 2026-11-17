"""Run from backend: python -m scripts.migrate_transaction_ids [--apply]."""

import argparse
import asyncio
import json
import os

from dotenv import load_dotenv
from motor.motor_asyncio import AsyncIOMotorClient

from app.db.transaction_identity_migration import migrate_transaction_ids


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Write migration; stop API/workers and back up the database first")
    args = parser.parse_args()
    load_dotenv()
    client = AsyncIOMotorClient(os.getenv("MONGODB_URI", "mongodb://localhost:27017"))
    try:
        db = client[os.getenv("MONGODB_DB_NAME", "financial_advisor")]
        print(json.dumps(await migrate_transaction_ids(db, apply=args.apply)))
    finally:
        client.close()


if __name__ == "__main__":
    asyncio.run(main())
