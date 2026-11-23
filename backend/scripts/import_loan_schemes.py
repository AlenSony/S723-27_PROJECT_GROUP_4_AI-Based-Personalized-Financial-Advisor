import asyncio
import json
import os
from pathlib import Path
from motor.motor_asyncio import AsyncIOMotorClient

def parse_val(val):
    if val == "not specified":
        return None
    return val

async def main():
    uri = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
    db_name = os.getenv("MONGODB_DB_NAME", "financial_advisor")
    client = AsyncIOMotorClient(uri)
    db = client[db_name]

    file_path = Path(__file__).parent.parent / "data" / "loan_scheme.json"
    if not file_path.exists():
        print(f"Error: {file_path} not found.")
        return

    with open(file_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    
    cleaned_data = []
    for item in data:
        cleaned_item = {k: parse_val(v) for k, v in item.items()}
        # For arrays containing "not specified" (unlikely, but just in case)
        if isinstance(cleaned_item.get("employment_types_accepted"), list):
            cleaned_item["employment_types_accepted"] = [parse_val(x) for x in cleaned_item["employment_types_accepted"] if parse_val(x) is not None]
        
        # In case we need some specific conversions, we can do them here.
        # Ensure numeric fields are actually numeric where they exist.
        for num_field in [
            "interest_rate_min", "interest_rate_max",
            "processing_fee_value", "processing_fee_min_amount", "processing_fee_max_amount",
            "tenure_min_months", "tenure_max_months",
            "loan_amount_min", "loan_amount_max",
            "min_credit_score", "min_income_monthly",
            "min_age", "max_age"
        ]:
            if cleaned_item.get(num_field) is not None:
                try:
                    cleaned_item[num_field] = float(cleaned_item[num_field])
                except ValueError:
                    cleaned_item[num_field] = None
                    
        cleaned_data.append(cleaned_item)

    print(f"Read {len(cleaned_data)} loan schemes.")

    # Idempotency: clear the existing collection or use upsert
    # For a full refresh script, dropping or deleting all is usually simplest
    await db.loan_schemes.delete_many({})
    
    if cleaned_data:
        res = await db.loan_schemes.insert_many(cleaned_data)
        print(f"Inserted {len(res.inserted_ids)} records into 'loan_schemes' collection.")
    else:
        print("No data to insert.")

if __name__ == "__main__":
    asyncio.run(main())
