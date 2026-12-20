"""Direction, recurrence, and ledger protections for financial events."""
from unittest.mock import patch

import pandas as pd
import pytest
from bson import ObjectId

from app.api.routes.statements import _build_result, _categorize
from app.db.transactions_repository import get_user_transactions, upsert_transactions
from app.ml.category_suggestions import payee_rules
from app.ml.financial_events import ADVERTISING, CARD_REPAYMENT, DIVIDEND, SETTLEMENT, financial_event
from app.ml.financial_planning import compute_monthly_summary
from app.ml.income_detection import build_monthly_report
from app.ml.payment_context import payment_context
from app.ml.spending_analyzer import aggregate_monthly
from app.ml.transfer_review import apply_review_fields, detect_own_transfers
from app.services.dashboard_service import transaction_amounts, transaction_debit


@pytest.mark.parametrize("text, debit, expected", [
    ("ACHCR/EXAMPLE_DIV_2026/ABC", False, DIVIDEND),
    ("ACHCR/EXAMPLEBANKDIV26/FIO", False, DIVIDEND),
    ("IFN/FEDONE/123/BANK_DIV_2026/CREDIT", False, DIVIDEND),
    ("NEFT/123/ABC DIVIDEND", False, DIVIDEND),
    ("ACHCR/EXAMPLE_DIV_2026", True, "Transfer"),
    ("ACHCR/EXAMPLE_DIV_2026/REVERSAL", False, "Transfer"),
    ("ACHCR/INDIV/TRANSFER", False, None),
    ("UPIOUT/123456789012/facebook.adsmanager.payu/12", True, ADVERTISING),
    ("UPI_IN/123456789012/facebook.adsmanager.payu@bank/12", False, "Transfer"),
    ("UPIOUT/123456789012/gpay-creditcard@bank/Paid", True, CARD_REPAYMENT),
    ("UPIOUT/123456789012/gpay-creditcard@bank/FAILED", True, "Transfer"),
    ("ACHDR/Indian_Clearing_Corp/FDRL123/SIP_REVERSAL", True, "Transfer"),
    ("UPIOUT/123456789012/cred.club@bank/Payment", True, "Transfer"),
    ("UPIOUT/123456789012/shop@bank/gpay-creditcard", True, None),
    ("BBPS Credit Card Bill Payment 5432", True, CARD_REPAYMENT),
    ("CREDIT CARD BILL PAYMENT REVERSAL", False, "Transfer"),
    ("CREDIT CARD PURCHASE AT SHOP", True, None),
    ("ACHDR/Indian_Clearing_Corp/FDRL123/SIP", True, SETTLEMENT),
    ("ACHDR/Indian_Clearing_Corp/FDRL123/S", True, "Transfer"),
    ("ACHCR/Example Bank/123/Payment", False, None),
])
def test_event_markers(text, debit, expected):
    assert financial_event(text, debit) == expected


def test_equal_descriptions_do_not_share_directions():
    frame = pd.DataFrame([
        dict(description="ACHCR/EXAMPLE_DIV_26", debit_amount=d, credit_amount=c)
        for d, c in [(0, 500), (500, 0)]
    ])
    with patch("app.api.routes.statements.get_llm_fallback_provider", return_value=None):
        result = _categorize(frame, "test")
    assert result.category.tolist() == [DIVIDEND, "Transfer"]


def payment(month, **updates):
    return dict({
        "_id": str(month), "is_expense": True, "category": "Transfer",
        "description": "UPIOUT/123456789012/example@bank/Paid", "amount": 6000,
        "date": f"2026-{month:02}-04", "account_id": "daily",
    }, **updates)


def test_exact_payee_amount_and_date_guard_for_learned_rules():
    rows = [payment(m, manual_category="Rent") for m in range(1, 4)]
    rows += [payment(4), payment(5, amount=200), payment(6, date="2026-06-20"),
             payment(7, is_expense=False)]
    context = payment_context(rows, payee_rules(rows), {})
    assert context["4"] == {"pattern": "monthly_recurring"}
    assert "Amount" in context["5"]["note"]
    assert "dates" in context["6"]["note"]
    assert "7" not in context
    explicit = [{"kind": "upi", "payee": "example@bank", "category": "Rent"}]
    assert not payment_context(rows, payee_rules(rows, explicit), {})


def test_recurring_memo_needs_purpose_and_direction_not_just_similarity():
    rows = [payment(m) for m in range(1, 4)]
    assert payment_context(rows, {}, {}) == {}
    for row in rows:
        row["description"] = "UPIOUT/123456789012/example@bank/School_fees"
    assert payment_context(rows, {}, {})["3"]["category"] == "Education"
    for change in ({"is_expense": False}, {"account_id": "other"}, {"amount": 50},
                   {"description": "UPIOUT/123456789012/example@bank/Rent"}):
        assert payment_context(rows[:2] + [{**rows[2], **change}], {}, {}) == {}
    assert payment_context(rows, {}, {"2": "other"}) == {}
    late = payment(8, description=rows[0]["description"])
    assert set(payment_context(rows + [late], {}, {})) == {"1", "2", "3"}


def test_failed_clearing_debit_cannot_complete_a_monthly_pattern():
    rows = [payment(m, description="ACHDR/ICCL/FDRL123/S") for m in range(1, 4)]
    rows[1]["description"] += "/FAILED"
    context = payment_context(rows, {}, {})
    assert "failed" in context["2"]["note"]
    assert all("category" not in item for item in context.values())


@pytest.mark.anyio
async def test_amount_outlier_stays_in_review_when_payee_would_auto_apply(mongo_db):
    uid = ObjectId()
    await mongo_db.transactions.insert_many([
        payment(m, user_id=uid, manual_category="Rent") for m in range(1, 4)
    ])
    await upsert_transactions(uid, "new", [payment(4), payment(5, amount=200)])
    rows = await get_user_transactions(uid)
    assert rows[-2]["category"] == "Rent"
    assert rows[-2]["expense_pattern"] == "monthly_recurring"
    assert rows[-1]["needs_review"] and "Amount" in rows[-1]["context_note"]


@pytest.mark.anyio
async def test_cross_statement_clearing_context_rebuilds_without_duplicate_votes(mongo_db):
    uid = ObjectId()
    desc = "ACHDR/Indian_Clearing_Corp/FDRL123/S"
    for month in [1, 2, 2]:
        await upsert_transactions(uid, str(month), [payment(month, description=desc)])
    before = await get_user_transactions(uid)
    assert len(before) == 2 and all(t["needs_review"] for t in before)
    await upsert_transactions(ObjectId(), "foreign", [payment(3, description=desc)])
    await upsert_transactions(uid, "next", [payment(3, description=desc), payment(4, description=desc, amount=800)])
    rows = await get_user_transactions(uid)
    assert all(t["category"] == SETTLEMENT and t["source"] == "payment_context" for t in rows[:3])
    assert rows[3]["needs_review"] and "Clearing" in rows[3]["context_note"]
    assert payee_rules(rows) == {}
    assert compute_monthly_summary(rows)[0]["total_savings"] == 6000


def test_internal_branch_movements_require_two_unique_legs_on_one_statement():
    left = payment(1, description="AC_XFR_FROM_SOL_123_TO_456", source_statement_ids=["a"], account_id="")
    right = {**left, "_id": "2", "is_expense": False}
    assert detect_own_transfers([left, right]) == {"1": "2", "2": "1"}
    assert not detect_own_transfers([left, right, {**right, "_id": "3"}])
    for change in ({"source_statement_ids": ["b"]}, {"date": "2026-01-05"},
                   {"description": "AC_XFR_FROM_SOL_789_TO_456"}, {"amount": 10}):
        assert not detect_own_transfers([left, {**right, **change}])
    debit = payment(1)
    credit = {**payment(1), "_id": "2", "description": "UPI_IN/123456789012/shop@upi/Paid",
              "is_expense": False, "account_id": "savings"}
    assert detect_own_transfers([debit, credit]) == {"1": "2", "2": "1"}


def test_repayment_is_separate_and_dividends_never_become_salary():
    rows = [
        apply_review_fields(payment(1, amount=600, category=CARD_REPAYMENT)),
        apply_review_fields(payment(1, amount=600, category=ADVERTISING)),
        *[apply_review_fields(payment(m, is_expense=False, category=DIVIDEND, amount=200,
                                      payee_id="company")) for m in range(1, 5)],
    ]
    summary = compute_monthly_summary(rows)[0]
    assert summary["loan_reliable_income"] == 0
    assert summary["total_income"] == 200
    assert summary["net_expense"] == summary["card_repayments"] == 600
    assert transaction_amounts(rows[0]) == (600, 0)
    assert transaction_debit(rows[0]) == 0
    assert set(aggregate_monthly(rows, "2026-01")["categories"]) == {ADVERTISING}
    assert _build_result(rows)["total_spend"] == 600
    report = build_monthly_report(rows)
    assert report["recurring_income_sources"] == {}
    assert report["monthly"][0]["salary_income"] == 0
    assert report["monthly"][0]["total_expenditure"] == 600
    assert report["monthly"][0]["card_repayments"] == 600
    assert report["monthly"][0]["net"] == -1000
