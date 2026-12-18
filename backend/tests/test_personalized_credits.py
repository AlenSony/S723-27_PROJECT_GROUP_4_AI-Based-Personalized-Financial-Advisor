"""Historical learning and incoming payment safeguards."""
from unittest.mock import AsyncMock

import pytest
from bson import ObjectId

from app.db.transactions_repository import get_user_transactions, upsert_transactions
from app.ml.category_suggestions import payee_rules
from app.ml.financial_planning import compute_monthly_summary
from app.ml.income_detection import build_monthly_report
from app.ml.rules import CREDIT_CATEGORIES, VARIABLE_INCOME
from app.ml.spending_analyzer import aggregate_monthly
from app.ml.upi_review import credit_memo_category
from app.services.transaction_review_service import reconcile_transfers


def payment(day, amount=500, debit=False, **fields):
    rail = "UPIOUT" if debit else "UPI_IN"
    return dict({"_id": str(day), "date": f"2026-05-{day:02}", "amount": amount,
                 "description": f"{rail}/{day:012}/sample@upi/Paid",
                 "category": "Transfer", "is_expense": debit}, **fields)


@pytest.mark.parametrize("text,expected", [
    ("UPI_IN/1234/shop@upi/Refund", "Refund"),
    ("UPI/CR/12345/A/SBIN/sample@bank/Expense_Reimbursement", "Reimbursement"),
    ("UPI_IN/1234/example@bank/Split_bill", "Shared Expense Settlement"),
    ("UPI_IN/1234/refund@upi/Paid", None),
    ("UPI_IN/1234/shop@upi/Refund_failed", None),
    ("UPI_IN/1234/shop@upi/Refund/FAILED", None),
    ("UPI_IN/1234/shop@upi/Freelance", None),
    ("UPIOUT/1234/shop@upi/Refund", None),
])
def test_only_explicit_credit_memos(text, expected):
    assert credit_memo_category(text) == expected


@pytest.mark.anyio
async def test_credit_learning_is_retroactive_separate_and_reversible(
    client, auth_headers, registered_user, mongo_db, monkeypatch
):
    monkeypatch.setattr("app.api.routes.risk_profile.recompute_profile_from_statements", AsyncMock())
    uid = ObjectId(registered_user[0]["id"])
    rows = [payment(i) for i in range(1, 5)] + [
        payment(5, debit=True), payment(6, 9000), payment(7, category="Investment Income"),
        payment(8, description="UPI_IN/1234/sample@upi/Refund"),
        payment(9, description="UPI_IN/1234/sample@/Paid"),
        payment(10, description="UPI_IN/1234/sample@upi/FAILED"),
    ]
    await mongo_db.transactions.insert_many([{**r, "user_id": uid} for r in rows])
    await mongo_db.transactions.insert_one({**payment(11), "user_id": ObjectId()})

    def post(path, data):
        return client.post("/transactions/" + path, headers=auth_headers, json=data)

    def change(i, category="Family Support"):
        return {"transaction_id": str(i), "corrected_category": category}

    def review():
        return client.get("/transactions/review?group_upi=true", headers=auth_headers).json()

    def automate(i, label):
        return post("review/automation", {"transaction_id": str(i), "category": label})

    assert post("categorize/correct", change(5)).status_code == 422
    assert post("categorize/correct-batch", {"changes": [change(1), change(5)]}).status_code == 422
    assert not (await mongo_db.transactions.find_one({"_id": "1"})).get("manual_category")
    assert post("categorize/correct", change(2)).status_code == 200
    page = review()
    assert set(page["credit_categories"]) == CREDIT_CATEGORIES
    by_id = {r["transaction_id"]: r for r in page["transactions"]}
    assert by_id["1"]["suggested_category"] == "Family Support"
    assert all("suggested_category" not in by_id[k] for k in ("5", "9", "10"))
    assert post("categorize/correct-batch", {"changes": [change(3), change(4)]}).status_code == 200
    assert automate(1, "Salary/Income").status_code == 422
    assert automate(1, "Rent").status_code == 422
    assert automate(5, "Family Support").status_code == 422
    assert automate(5, "Groceries").status_code == 200
    await upsert_transactions(uid, "future", [payment(12)])
    await upsert_transactions(uid, "duplicate", [payment(12)])
    ledger = {r["transaction_id"]: r for r in await get_user_transactions(uid)}
    assert ledger["1"]["category"] == "Family Support"
    assert ledger["1"]["source"] == "payee_rule"
    assert ledger["5"]["category"] == "Groceries"
    assert ledger["6"]["needs_review"] and ledger["6"]["context_note"]
    assert ledger["7"]["category"] == "Investment Income"
    assert ledger["8"]["category"] == "Refund"
    assert ledger["9"]["needs_review"] and ledger["10"]["needs_review"]
    assert not (await mongo_db.transactions.find_one({"_id": "11"})).get("learned_category")
    rules = client.get("/transactions/review/automation", headers=auth_headers).json()["rules"]
    assert len(rules) == 2
    credit = next(r for r in rules if not r["is_expense"])
    assert (credit["confirmation_count"], credit["assigned_count"]) == (3, 2)
    assert automate(1, None).status_code == 200
    assert {r["transaction_id"] for r in review()["transactions"]} >= {"1", "6"}
    assert post("review/automation", {"transaction_id": "1", "category": None, "resume": True}).status_code == 200
    assert (await mongo_db.transactions.find_one({"_id": "1"}))["learned_category"] == "Family Support"
    assert not (await mongo_db.transactions.find_one({"_id": "6"})).get("learned_category")
    assert automate(1, "Family Support").status_code == 200
    assert (await mongo_db.transactions.find_one({"_id": "6"}))["learned_category"] == "Family Support"
    assert post("categorize/correct", change(2, "Reimbursement")).status_code == 200
    ledger = {r["transaction_id"]: r for r in await get_user_transactions(uid)}
    assert ledger["1"]["needs_review"] and ledger["6"]["needs_review"]
    assert ledger["5"]["category"] == "Groceries"
    assert ledger["2"]["category"] == "Reimbursement"


@pytest.mark.anyio
async def test_two_supported_amount_ranges_and_conflict(mongo_db):
    uid = ObjectId()
    rows = [payment(i, 100, True, manual_category="Groceries") for i in (1, 2, 3)]
    rows += [payment(i, 8000, True, manual_category="Rent") for i in (4, 5, 6)]
    rows += [payment(7, 95, True), payment(8, 8100, True), payment(9, 1000, True),
             payment(10, 100, True, description="UPIOUT/123/sample@upi/School_fees")]
    await mongo_db.transactions.insert_many([{**r, "user_id": uid} for r in rows])
    await reconcile_transfers(uid)
    result = await get_user_transactions(uid)
    assert [r["category"] for r in result[-4:]] == ["Groceries", "Rent", "Transfer", "Transfer"]
    assert payee_rules(result)[("upi", "sample@upi")].mode == "mixed"
    await mongo_db.transactions.update_one({"_id": "9"}, {"$set": {"manual_category": "Rent"}})
    await reconcile_transfers(uid)
    result = await get_user_transactions(uid)
    assert payee_rules(result)[("upi", "sample@upi")].mode == "conflict"
    assert all(r["needs_review"] for r in result[6:8])


@pytest.mark.parametrize("category", sorted(CREDIT_CATEGORIES))
def test_credit_totals_never_create_salary_or_loan_income(category):
    rows = [payment(i, category=category, date=f"2026-0{i}-02", payee_id="sample") for i in (1, 2, 3)]
    report = build_monthly_report(rows)
    assert report["recurring_income_sources"] == {}
    expected = 500 if category in VARIABLE_INCOME else 0
    for month in report["monthly"]:
        assert month["salary_income"] == 0
        assert month["total_income"] == month["other_income"] == expected
    for month in compute_monthly_summary(rows):
        assert month["total_income"] == expected
        assert month["loan_reliable_income"] == month["net_expense"] == 0
        assert month.get("variable_income", 0) == expected
    assert not aggregate_monthly(rows, "2026-01")["categories"]


def test_variable_income_is_excluded_from_planning(recent_complete_months):
    from app.api.routes.risk_profile import _extract_financial_inputs
    summaries = [{"month": month, "total_income": 55000, "variable_income": 5000,
                  "total_essential": 10000, "total_recurring_obligation": 0,
                  "is_partial_month": False} for month in recent_complete_months]
    assert _extract_financial_inputs(summaries)["monthly_reliable_income"] == 50000


def test_variable_amounts_need_nearby_confirmation():
    from app.ml.payment_context import payment_context
    rows = [payment(day, amount, manual_category="Reimbursement")
            for day, amount in enumerate((90, 100, 2000), start=1)]
    rows += [payment(4, 105), payment(5, 1100)]
    evidence = payment_context(rows, payee_rules(rows), {})
    assert "note" not in evidence.get("4", {})
    assert "Amount" in evidence["5"]["note"]
