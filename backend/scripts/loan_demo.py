"""Run an isolated local repayment demo with python -m scripts.loan_demo."""
import os
import secrets
from contextlib import asynccontextmanager
from unittest.mock import patch

import httpx
from mongomock_motor import AsyncMongoMockClient

from app.db import mongo
from app.main import app

LOGIN = {"email": "loans@example.com", "password": "September5250!"}


async def seed(client):
    """Use the same auth, loan creation and statement routes as a signed-in user."""
    (await client.post("/auth/register", json={**LOGIN, "name": "Loan demo"})).raise_for_status()
    token = (await client.post("/auth/login", json=LOGIN)).raise_for_status().json()["access_token"]
    client.headers["Authorization"] = "Bearer " + token
    ids = []
    for nickname, suffix in (("Car loan", "8842"), ("Home repairs", "3317")):
        response = await client.post("/loans", json={
            "nickname": nickname, "loan_reference": "****" + suffix, "bank_name": "Example Bank",
            "loan_type": "personal", "principal_amount": 15750, "interest_rate": 0,
            "tenure_months": 3, "emi_amount": 5250, "start_date": "2026-08-05",
            "repayment_account_id": "salary",
        })
        ids.append(response.raise_for_status().json()["loan"]["loan_id"])

    async def upload(rows):
        csv = "transaction_date,description,debit_amount,credit_amount,bank_transaction_id\n" + rows
        response = await client.post("/statements/upload", data={"account_id": "salary"},
                                     files={"file": ("september.csv", csv, "text/csv")})
        job = response.raise_for_status().json()["job_id"]
        status = (await client.get("/statements/status/" + job)).json()
        assert status["status"] == "done", status
        return status["loan_matching"]

    async def totals():
        amounts = []
        for key in ids:
            schedule = (await client.get(f"/loans/{key}/schedule")).raise_for_status().json()
            assert schedule[0]["due_date"].startswith("2026-09-05")
            amounts.append(sum(row["paid_amount"] for row in schedule))
        return amounts

    first = "2026-09-06,NACH DEBIT LN8842,5250,0,D8842\n"
    second = "2026-09-06,NACH DEBIT,5250,0,D0002\n"
    first_result = await upload(first)
    assert first_result["auto_matched"] == 1
    assert await totals() == [5250, 0]
    second_result = await upload(second)
    assert second_result["needs_manual_review"] == 1
    assert await totals() == [5250, 0]
    await upload(second)
    await upload(first + second)
    assert await totals() == [5250, 0]
    # An unidentified return requires confirmation, leaving the UI ready to review.
    await upload("2026-09-07,NACH RETURN,0,5250,C0001\n")
    assert await totals() == [5250, 0]
    return ids


@asynccontextmanager
async def demo_lifespan(application):
    with patch.object(mongo, "AsyncIOMotorClient", AsyncMongoMockClient):
        await mongo.connect_to_mongo()
        try:
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=application),
                                         base_url="http://localhost") as client:
                await seed(client)
            yield
        finally:
            await mongo.close_mongo_connection()


if __name__ == "__main__":
    import uvicorn

    os.environ["JWT_SECRET"] = secrets.token_hex(32)
    os.environ["MARKET_SCAN_DISABLE_BG"] = "true"
    app.router.lifespan_context = demo_lifespan
    uvicorn.run(app, host="127.0.0.1", port=8010)
