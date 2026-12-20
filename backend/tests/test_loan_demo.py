import httpx
import pytest

from app.main import app
from scripts.loan_demo import seed


@pytest.mark.anyio
async def test_september_repayment_demo():
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                 base_url="http://localhost") as client:
        car, repairs = await seed(client)
        loans = (await client.get("/loans?include_progress=true")).json()
        by_id = {loan["loan_id"]: loan for loan in loans}
        assert by_id[car]["nickname"] == "Car loan"
        assert by_id[car]["progress"]["remaining_principal"] == 10500
        assert by_id[repairs]["progress"]["months_paid"] == 0
        reviews = (await client.get("/loans/matches")).json()
        assert len(reviews) == 2
        debit = next(m for m in reviews if m["transaction"]["is_expense"])
        assert debit["transaction"]["raw_narration"] == "NACH DEBIT"
        credit = next(m for m in reviews if not m["transaction"]["is_expense"])
        original = credit["candidates"][0]["debit_transaction_id"]
        response = await client.post("/loans/matches/" + credit["transaction_id"], json={
            "action": "confirm_reversal", "debit_transaction_id": original,
        })
        assert response.status_code == 200, response.text
        history = (await client.get(f"/loans/{car}/payments")).json()
        assert [entry["kind"] for entry in history] == ["payment", "reversal"]
        assert history[1]["debit_transaction_id"] == history[0]["transaction_id"] == original
        schedule = (await client.get(f"/loans/{car}/schedule")).json()
        assert schedule[0]["payment_status"] == "unpaid"
        assert schedule[0]["remaining_amount"] == 5250
        assert schedule[0]["statement_coverage_end"] == "2026-09-07"
        assert (await client.get(f"/loans/{car}")).json()["progress"]["remaining_principal"] == 15750
