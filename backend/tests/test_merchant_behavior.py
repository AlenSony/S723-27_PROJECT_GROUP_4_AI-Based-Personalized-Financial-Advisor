"""Directory, private merchant names and behavioral classification on synthetic records."""

from unittest.mock import AsyncMock

import pytest
from bson import ObjectId

from app.db.transactions_repository import get_user_transactions, upsert_transactions
from app.ml.behavioral import enrich_context
from app.ml.category_suggestions import payee_rules
from app.ml.payment_context import payment_context
from app.ml.transfer_review import apply_review_fields
from app.services.transaction_review_service import reconcile_transfers


def payment(i, address="unseen@upi", amount=100, memo="Paid", debit=True, **extra):
    direction = "UPIOUT" if debit else "UPI_IN"
    return {"_id": str(i), "is_expense": debit, "date": f"2026-02-{i % 27 + 1:02}",
            "amount": amount, "category": "Transfer",
            "description": f"{direction}/{i:012}/{address}/{memo}", **extra}


def classify(rows, preferences=(), pairs=None):
    pairs = pairs or {}
    rules = payee_rules(rows, preferences)
    context = payment_context(rows, rules, pairs)
    enrich_context(rows, rules, pairs, context)
    return context


@pytest.mark.parametrize("address,label", [
    ("reliancefresh@upi", "Groceries"),
    ("rzp.pvr-cinemas@bank", "Entertainment"),
    ("redbus.payu@bank", "Travel"),
    ("ACT.fiber net@upi", "Utilities"),
    ("payu@bank", None), ("redbus123@upi", None), ("name-redbus@upi", None),
    ("redbus@", None), ("q123@upi", None), ("redbus@u", None),
])
def test_exact_merchant_field_only(address, label):
    row = payment(1, address, memo="redbus@upi")
    assert classify([row]).get("1", {}).get("category") == label


def test_directory_guardrails():
    rows = [
        payment(1, "redbus@upi", debit=False), payment(2, "redbus@upi", memo="Rent"),
        payment(3, "redbus@upi", memo="Reversal"), payment(4, "redbus@upi", manual_category="Utilities"),
        payment(5, "redbus@upi", category="Shopping"), payment(6, "redbus@upi"),
        payment(7, "meesho@upi"), payment(8, "pvrinox@upi"),
        payment(9, description="POS/Decathlon/Card 1234"),
        payment(10, description="UPI_IN/1234/decathlon@upi/Paid"),
    ]
    context = classify(rows, [{"kind": "upi", "payee": "meesho@upi", "category": None}], {"8": "other"})
    assert {i for i, evidence in context.items() if evidence.get("category")} == {"9"}
    assert context["9"]["merchant_name"] == "Decathlon"


@pytest.mark.anyio
async def test_merchant_name_scoped_to_user_address_and_direction(
    client, auth_headers, registered_user, mongo_db, monkeypatch
):
    monkeypatch.setattr("app.api.routes.risk_profile.recompute_profile_from_statements", AsyncMock())
    uid = ObjectId(registered_user[0]["id"])
    other = ObjectId()
    rows = [payment(1), payment(2, debit=False), payment(3, "unseen@other"),
            payment(4, "redbus@upi")]
    await mongo_db.transactions.insert_many([{**r, "user_id": uid} for r in rows])
    await mongo_db.transactions.insert_one({**payment(5), "user_id": other})
    await reconcile_transfers(uid)
    path = "/transactions/review/automation"

    def set_rule(i, category, name=None):
        return client.post(path, headers=auth_headers, json={
            "transaction_id": str(i), "category": category, "merchant_name": name})

    assert set_rule(5, "Groceries", "My Market").status_code == 404
    assert set_rule(1, "Groceries", "name@upi").status_code == 422
    assert set_rule(2, "Reimbursement", "Store").status_code == 422
    assert set_rule(1, "Groceries", "My   Market").status_code == 200
    await upsert_transactions(uid, "future", [payment(6)])
    listing = client.get(path, headers=auth_headers).json()["rules"]
    assert {(r["merchant_name"], r["assigned_count"]) for r in listing} == {
        ("My Market", 2), ("redBus", 1)}
    ledger = {r["transaction_id"]: r for r in await get_user_transactions(uid)}
    assert ledger["1"]["category"] == "Groceries"
    assert ledger["4"]["source"] == "merchant_directory"
    assert all(ledger[k]["needs_review"] and "merchant_name" not in ledger[k] for k in ("2", "3"))
    assert "merchant_name" not in (await get_user_transactions(other))[0]
    assert set_rule(1, None).status_code == set_rule(4, None).status_code == 200
    assert all(r["needs_review"] and "merchant_name" not in r for r in await get_user_transactions(uid))


def examples(debit=True):
    labels = ("Education", "Groceries") if debit else ("Family Support", "Reimbursement")
    return [payment(i, f"merchant{i}@bank", 100 if i % 2 else 8000,
                    debit=debit, manual_category=labels[i % 2])
            for i in range(1, 25)]


def test_trained_model_needs_independent_purpose_for_automation():
    rows = examples() + [payment(25), payment(26, "newgrocers@upi"),
                         payment(27, "other@upi", memo="School_fees"),
                         payment(28, "cashfree@upi"), payment(29, "new@upi", amount=500),
                         payment(30, debit=False), payment(31, "partial@")]
    context = classify(rows)
    assert context["25"]["suggestion"] == "Groceries"
    assert context["25"]["source"] == "behavioral"
    assert apply_review_fields({**rows[24], "payment_context": context["25"]})["needs_review"]
    assert context["26"]["category"] == "Groceries"
    assert context["26"]["source"] == "behavioral"
    assert context["26"]["model_score"] >= 0.95
    assert not any(str(i) in context for i in range(27, 32))
    assert classify(rows[::-1]) == context
    assert not classify(rows[24:])


def test_income_labels_never_inferred_and_bilateral_activity_stays_in_review():
    credits = examples(False) + [payment(25, debit=False)]
    assert classify(credits)["25"]["suggestion"] == "Reimbursement"
    rows = examples() + [payment(0, "newgrocers@upi", debit=False), payment(25, "newgrocers@upi")]
    assert not classify(rows).get("25", {}).get("category")
    assert not classify(rows, pairs={"25": "other"}).get("25")
    assert not classify(rows, [{"kind": "upi", "payee": "newgrocers@upi", "category": None}]).get("25")


def test_predictions_do_not_train_the_model():
    rows = examples()
    for row in rows:
        row["learned_category"] = row.pop("manual_category")
    assert not classify(rows + [payment(25)])


@pytest.mark.anyio
async def test_behavioral_suggestions_refresh_and_do_not_leak_across_users(
    client, auth_headers, registered_user, mongo_db, monkeypatch
):
    monkeypatch.setattr("app.api.routes.risk_profile.recompute_profile_from_statements", AsyncMock())
    uid = ObjectId(registered_user[0]["id"])
    other = ObjectId()
    rows = examples() + [payment(25), payment(26, "newgrocers@upi")]
    await mongo_db.transactions.insert_many([{**r, "user_id": uid} for r in rows])
    await mongo_db.transactions.insert_one({**payment(27), "user_id": other})
    await reconcile_transfers(uid)
    await reconcile_transfers(other)
    assert not (await get_user_transactions(other))[0].get("suggested_category")
    page = client.get("/transactions/review?group_upi=true", headers=auth_headers).json()
    assert page["total"] == 1
    pending = page["transactions"][0]
    assert pending["suggested_category"] == "Groceries"
    assert pending["suggestion_source"] == "behavioral"
    assert pending["category"] == "Transfer" and pending["needs_review"]
    path = "/transactions/review/automation"
    match = client.get(path, headers=auth_headers).json()["rules"][0]
    assert match["mode"] == "behavioral"
    assert client.post(path, headers=auth_headers, json={
        "transaction_id": match["transaction_id"], "category": None
    }).status_code == 200
    assert (await get_user_transactions(uid))[-1]["needs_review"]
    await mongo_db.transactions.update_many({"user_id": uid}, {"$unset": {"manual_category": ""}})
    await reconcile_transfers(uid)
    assert not any(r.get("suggested_category") for r in await get_user_transactions(uid))
