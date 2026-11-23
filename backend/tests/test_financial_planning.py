"""
Tests for app.ml.financial_planning — monthly bucket classification layer.

Covers:
  - classify_transfer_payees: recurring income, obligation, social default,
    custom thresholds, missing payee_id handling
  - compute_monthly_summary: correct bucket totals, zero-income savings_rate,
    partial month flagging
  - build_financial_summary: structure matches Pydantic models
  - Regression tests using synthetic data modeled on real validated findings
"""

import pytest

from app.ml.financial_planning import (
    bucket_for_transaction,
    build_financial_summary,
    classify_transfer_payees,
    compute_monthly_summary,
)


# ── Helpers ──────────────────────────────────────────────────────────────────

def _make_transfer_txn(payee_id: str, amount: float, is_expense: bool, date: str = "2026-05-15"):
    """Convenience: build a Transfer-category transaction dict."""
    return {
        "date": date,
        "category": "Transfer",
        "amount": amount,
        "is_expense": is_expense,
        "payee_id": payee_id,
    }


def _make_txn(category: str, amount: float, is_expense: bool, date: str, payee_id: str = ""):
    """Convenience: build a generic transaction dict."""
    return {
        "date": date,
        "category": category,
        "amount": amount,
        "is_expense": is_expense,
        "payee_id": payee_id,
    }


# ═══════════════════════════════════════════════════════════════════════════════
# classify_transfer_payees
# ═══════════════════════════════════════════════════════════════════════════════


class TestClassifyTransferPayees:
    """Tests for the per-payee Transfer sub-bucket classification."""

    def test_recurring_income_payee(self):
        """A payee with high occurrence, high avg amount, and >=70% credits
        should be labeled Recurring Income (Transfer)."""
        # 16 occurrences, 15 credits + 1 debit = 93.75% credit ratio,
        # avg ~3550.
        txns = []
        for _ in range(15):
            txns.append(_make_transfer_txn("employer_upi", 3550.0, is_expense=False))
        txns.append(_make_transfer_txn("employer_upi", 3550.0, is_expense=True))

        labels = classify_transfer_payees(txns)
        assert labels["employer_upi"] == "Recurring Income (Transfer)"

    def test_recurring_obligation_payee(self):
        """A payee with high occurrence, high avg amount, and <=30% credits
        (100% debits) should be labeled Recurring Obligation (Transfer)."""
        # 6 occurrences, all debits, avg ~7133.
        txns = [
            _make_transfer_txn("landlord_upi", 7000.0, is_expense=True),
            _make_transfer_txn("landlord_upi", 7000.0, is_expense=True),
            _make_transfer_txn("landlord_upi", 7000.0, is_expense=True),
            _make_transfer_txn("landlord_upi", 7400.0, is_expense=True),
            _make_transfer_txn("landlord_upi", 7400.0, is_expense=True),
            _make_transfer_txn("landlord_upi", 7000.0, is_expense=True),
        ]

        labels = classify_transfer_payees(txns)
        assert labels["landlord_upi"] == "Recurring Obligation (Transfer)"

    def test_social_default_low_occurrences(self):
        """A payee with fewer than min_occurrences defaults to
        Social/Discretionary (Transfer)."""
        txns = [
            _make_transfer_txn("friend1", 200.0, is_expense=True),
            _make_transfer_txn("friend1", 250.0, is_expense=True),
        ]

        labels = classify_transfer_payees(txns, min_occurrences=3)
        assert labels["friend1"] == "Social/Discretionary (Transfer)"

    def test_social_default_low_amount(self):
        """A payee with many occurrences but low average amount defaults to
        Social/Discretionary (Transfer)."""
        txns = [
            _make_transfer_txn("coffeebuddy", 150.0, is_expense=True),
            _make_transfer_txn("coffeebuddy", 200.0, is_expense=False),
            _make_transfer_txn("coffeebuddy", 100.0, is_expense=True),
            _make_transfer_txn("coffeebuddy", 250.0, is_expense=False),
        ]

        labels = classify_transfer_payees(txns)
        assert labels["coffeebuddy"] == "Social/Discretionary (Transfer)"

    def test_custom_thresholds(self):
        """Non-default parameters should be respected."""
        # With lower min_avg_amount=500 and lower credit_ratio_income=0.5,
        # this payee (avg 600, 60% credits) should now qualify as Recurring Income.
        txns = []
        for _ in range(5):
            txns.append(_make_transfer_txn("sideproject", 600.0, is_expense=False))
        for _ in range(3):
            txns.append(_make_transfer_txn("sideproject", 600.0, is_expense=True))

        # With defaults (min_avg=1000, credit_ratio_income=0.7): Social
        labels_default = classify_transfer_payees(txns)
        assert labels_default["sideproject"] == "Social/Discretionary (Transfer)"

        # With loosened thresholds: Recurring Income
        labels_custom = classify_transfer_payees(
            txns,
            min_avg_amount=500.0,
            credit_ratio_income=0.5,
        )
        assert labels_custom["sideproject"] == "Recurring Income (Transfer)"

    def test_no_payee_id_excluded(self):
        """Rows with empty/missing payee_id should be excluded from grouping
        (not crash, not appear in labels)."""
        txns = [
            _make_transfer_txn("", 500.0, is_expense=True),
            _make_transfer_txn("", 300.0, is_expense=False),
            {"date": "2026-05-15", "category": "Transfer", "amount": 100, "is_expense": True},
        ]

        labels = classify_transfer_payees(txns)
        assert "" not in labels
        assert len(labels) == 0

    def test_empty_input(self):
        """Empty transaction list should return empty labels."""
        assert classify_transfer_payees([]) == {}


# ═══════════════════════════════════════════════════════════════════════════════
# bucket_for_transaction
# ═══════════════════════════════════════════════════════════════════════════════


class TestBucketForTransaction:
    """Tests for per-transaction bucket resolution."""

    def test_standard_category_mapping(self):
        """Each category in _CATEGORY_TO_ROLE should resolve correctly."""
        from app.ml.rules import _CATEGORY_TO_ROLE
        for category, expected_bucket in _CATEGORY_TO_ROLE.items():
            if category == "Transfer": continue
            txn = {"category": category, "amount": 100, "is_expense": True}
            assert bucket_for_transaction(txn, {}) == expected_bucket

    def test_transfer_with_known_payee(self):
        """Transfer transactions with a known payee should use the label."""
        labels = {"rent_payee": "Recurring Obligation (Transfer)"}
        txn = {"category": "Transfer", "payee_id": "rent_payee", "amount": 7000}
        assert bucket_for_transaction(txn, labels) == "Recurring Obligation (Transfer)"

    def test_transfer_with_unknown_payee(self):
        """Transfer transactions with an unknown payee default to
        Social/Discretionary (Transfer)."""
        txn = {"category": "Transfer", "payee_id": "nobody", "amount": 100}
        assert bucket_for_transaction(txn, {}) == "Social/Discretionary (Transfer)"

    def test_transfer_without_payee_id(self):
        """Transfer transactions with missing payee_id default to
        Social/Discretionary (Transfer)."""
        txn = {"category": "Transfer", "amount": 100}
        assert bucket_for_transaction(txn, {"x": "y"}) == "Social/Discretionary (Transfer)"

    def test_unmapped_category_returns_unclassified(self):
        """An unknown category should return Unclassified (not crash)."""
        txn = {"category": "SomeFutureCategory", "amount": 50}
        assert bucket_for_transaction(txn, {}) == "Unclassified"


# ═══════════════════════════════════════════════════════════════════════════════
# compute_monthly_summary
# ═══════════════════════════════════════════════════════════════════════════════


class TestComputeMonthlySummary:
    """Tests for per-month financial summary computation."""

    def test_correct_bucket_totals(self):
        """A multi-month synthetic dataset should produce correct totals."""
        txns = [
            # May 2026 — full month
            _make_txn("Salary/Income", 50000, is_expense=False, date="2026-05-01"),
            _make_txn("Groceries", 3000, is_expense=True, date="2026-05-05"),
            _make_txn("Food & Delivery", 1500, is_expense=True, date="2026-05-10"),
            _make_txn("Investments", 5000, is_expense=True, date="2026-05-15"),
            _make_txn("ATM & Cash Withdrawal", 2000, is_expense=True, date="2026-05-20"),
            # June 2026 — full month
            _make_txn("Salary/Income", 50000, is_expense=False, date="2026-06-01"),
            _make_txn("Rent", 15000, is_expense=True, date="2026-06-05"),
            _make_txn("Shopping", 4000, is_expense=True, date="2026-06-15"),
            # July 2026 — full month
            _make_txn("Salary/Income", 50000, is_expense=False, date="2026-07-01"),
        ]

        result = compute_monthly_summary(txns)

        assert len(result) == 3

        may = result[0]
        assert may["month"] == "2026-05"
        assert may["total_income"] == 50000.0
        assert may["total_savings"] == 5000.0
        assert may["total_essential"] == 3000.0
        assert may["total_discretionary"] == 1500.0
        assert may["total_unclassified_cash"] == 2000.0
        assert may["savings_rate"] == 10.0  # 5000/50000 * 100

        june = result[1]
        assert june["total_essential"] == 15000.0
        assert june["total_discretionary"] == 4000.0

    def test_savings_rate_none_when_zero_income(self):
        """savings_rate should be None (not crash or absurd value) when
        a month has zero income."""
        txns = [
            _make_txn("Groceries", 500, is_expense=True, date="2026-05-15"),
            _make_txn("Investments", 1000, is_expense=True, date="2026-05-20"),
        ]

        result = compute_monthly_summary(txns)
        assert len(result) == 1
        assert result[0]["savings_rate"] is None

    def test_partial_month_flagging(self):
        """First and last months should be flagged partial; middle months not."""
        txns = [
            _make_txn("Salary/Income", 50000, is_expense=False, date="2026-04-25"),
            _make_txn("Salary/Income", 50000, is_expense=False, date="2026-05-01"),
            _make_txn("Salary/Income", 50000, is_expense=False, date="2026-06-01"),
            _make_txn("Salary/Income", 50000, is_expense=False, date="2026-07-01"),
            _make_txn("Groceries", 200, is_expense=True, date="2026-08-03"),
        ]

        result = compute_monthly_summary(txns)
        months = {r["month"]: r["is_partial_month"] for r in result}

        assert months["2026-04"] is True   # first month — partial
        assert months["2026-05"] is False  # middle
        assert months["2026-06"] is False  # middle
        assert months["2026-07"] is False  # middle
        assert months["2026-08"] is True   # last month — partial

    def test_single_month_is_partial(self):
        """If only one month of data, it should be flagged partial."""
        txns = [
            _make_txn("Salary/Income", 50000, is_expense=False, date="2026-05-15"),
        ]
        result = compute_monthly_summary(txns)
        assert len(result) == 1
        assert result[0]["is_partial_month"] is True

    def test_net_expense_calculation(self):
        """net_expense should sum everything except Income and Savings."""
        txns = [
            _make_txn("Salary/Income", 50000, is_expense=False, date="2026-05-01"),
            _make_txn("Investments", 5000, is_expense=True, date="2026-05-05"),
            _make_txn("Groceries", 3000, is_expense=True, date="2026-05-10"),
            _make_txn("Food & Delivery", 2000, is_expense=True, date="2026-05-15"),
            _make_txn("ATM & Cash Withdrawal", 1000, is_expense=True, date="2026-05-20"),
        ]

        result = compute_monthly_summary(txns)
        may = result[0]
        # net = essential(3000) + discretionary(2000) + unclassified_cash(1000) = 6000
        assert may["net_expense"] == 6000.0


# ═══════════════════════════════════════════════════════════════════════════════
# build_financial_summary (integration)
# ═══════════════════════════════════════════════════════════════════════════════


class TestBuildFinancialSummary:
    """Integration test for the top-level orchestrator."""

    def test_output_structure(self):
        """Output should have 'monthly' (list) and 'transfer_payee_labels' (dict)."""
        txns = [
            _make_txn("Salary/Income", 50000, is_expense=False, date="2026-05-01"),
            _make_txn("Groceries", 3000, is_expense=True, date="2026-05-05"),
            _make_transfer_txn("friend1", 200, is_expense=True, date="2026-05-10"),
        ]

        result = build_financial_summary(txns)

        assert "monthly" in result
        assert "transfer_payee_labels" in result
        assert isinstance(result["monthly"], list)
        assert isinstance(result["transfer_payee_labels"], dict)

    def test_monthly_summary_fields(self):
        """Each monthly entry should have all required fields."""
        txns = [
            _make_txn("Salary/Income", 50000, is_expense=False, date="2026-05-01"),
        ]

        result = build_financial_summary(txns)
        month_entry = result["monthly"][0]

        expected_keys = {
            "month", "is_partial_month", "total_income", "total_savings",
            "total_essential", "total_discretionary", "total_recurring_obligation",
            "total_social_transfer", "total_unclassified_cash", "total_unclassified",
            "net_expense", "savings_rate",
        }
        assert set(month_entry.keys()) == expected_keys

    def test_structure_matches_pydantic_models(self):
        """The output should be deserializable by the Pydantic models
        defined in statements.py."""
        from app.api.routes.statements import FinancialSummaryResponse

        txns = [
            _make_txn("Salary/Income", 50000, is_expense=False, date="2026-05-01"),
            _make_txn("Groceries", 3000, is_expense=True, date="2026-05-05"),
            _make_txn("Investments", 2000, is_expense=True, date="2026-05-10"),
            _make_transfer_txn("employer", 3000, is_expense=False, date="2026-05-15"),
            _make_transfer_txn("employer", 3000, is_expense=False, date="2026-05-16"),
            _make_transfer_txn("employer", 3000, is_expense=False, date="2026-05-17"),
        ]

        result = build_financial_summary(txns)

        # This will raise ValidationError if the structure doesn't match.
        parsed = FinancialSummaryResponse(**result)
        assert len(parsed.monthly) > 0
        assert isinstance(parsed.transfer_payee_labels, dict)


# ═══════════════════════════════════════════════════════════════════════════════
# Regression / validation tests (modeled on real data findings)
# ═══════════════════════════════════════════════════════════════════════════════


class TestRealDataRegression:
    """Synthetic datasets modeled on real validated findings to ensure the
    classification logic matches observed patterns."""

    def test_validated_recurring_income_pattern(self):
        """A payee appearing 16 times, 94% credits, ~Rs 3,550 average
        should classify as Recurring Income (Transfer).

        Modeled on real-data finding from validated statement analysis.
        """
        txns = []
        # 15 credits (~3,550 each)
        for _ in range(15):
            txns.append(_make_transfer_txn("thundiyilj", 3550.0, is_expense=False))
        # 1 debit (makes it 15/16 = 93.75% credit ratio)
        txns.append(_make_transfer_txn("thundiyilj", 3500.0, is_expense=True))

        labels = classify_transfer_payees(txns)
        assert labels["thundiyilj"] == "Recurring Income (Transfer)"

    def test_validated_recurring_obligation_pattern(self):
        """A payee appearing 6 times, 100% debits, ~Rs 7,133 average
        with several exact-amount repeats should classify as
        Recurring Obligation (Transfer).

        Modeled on real-data finding from validated statement analysis.
        """
        txns = [
            _make_transfer_txn("fixedpayee", 7000.0, is_expense=True),
            _make_transfer_txn("fixedpayee", 7000.0, is_expense=True),
            _make_transfer_txn("fixedpayee", 7000.0, is_expense=True),
            _make_transfer_txn("fixedpayee", 7400.0, is_expense=True),
            _make_transfer_txn("fixedpayee", 7400.0, is_expense=True),
            _make_transfer_txn("fixedpayee", 7000.0, is_expense=True),
        ]

        labels = classify_transfer_payees(txns)
        assert labels["fixedpayee"] == "Recurring Obligation (Transfer)"

    def test_validated_social_p2p_pattern(self):
        """Small, frequent P2P activity (under Rs 300 average, 3+ times)
        should classify as Social/Discretionary (Transfer).

        Modeled on the most common Transfer payee pattern in real data.
        """
        txns = [
            _make_transfer_txn("peerfriend", 150.0, is_expense=True),
            _make_transfer_txn("peerfriend", 250.0, is_expense=True),
            _make_transfer_txn("peerfriend", 300.0, is_expense=False),
            _make_transfer_txn("peerfriend", 200.0, is_expense=True),
        ]

        labels = classify_transfer_payees(txns)
        assert labels["peerfriend"] == "Social/Discretionary (Transfer)"

    def test_partial_month_prevents_misleading_savings_rate(self):
        """Ensure partial-month flagging prevents a nonsensical savings rate
        from being silently consumed as a real figure.

        Modeled on a real test case that produced 430% 'savings rate'
        in a partial month with minimal income data.

        With direction-aware savings computation, total_savings counts
        only debit-side investments (is_expense=True).  The value is
        still extreme for a partial month, but correctly flagged.
        """
        txns = [
            # April: partial month (statement starts late April)
            _make_txn("Salary/Income", 5000, is_expense=False, date="2026-04-28"),
            _make_txn("Investments", 21500, is_expense=True, date="2026-04-29"),
            # May: full month
            _make_txn("Salary/Income", 50000, is_expense=False, date="2026-05-01"),
            _make_txn("Investments", 5000, is_expense=True, date="2026-05-15"),
            # August: partial month (statement ends early August)
            _make_txn("Groceries", 500, is_expense=True, date="2026-08-03"),
        ]

        result = compute_monthly_summary(txns)
        months = {r["month"]: r for r in result}

        # April is partial — 21500/5000 = 430%, still flagged as partial.
        assert months["2026-04"]["is_partial_month"] is True
        assert months["2026-04"]["savings_rate"] == 430.0  # Real value, but FLAGGED

        # May is a middle month — not partial.
        assert months["2026-05"]["is_partial_month"] is False
        assert months["2026-05"]["savings_rate"] == 10.0  # Reasonable

        # August is partial.
        assert months["2026-08"]["is_partial_month"] is True


# ═══════════════════════════════════════════════════════════════════════════════
# Direction-aware bucket accumulation
# ═══════════════════════════════════════════════════════════════════════════════


class TestDirectionAwareBuckets:
    """Verify that credits subtract from (not add to) expense buckets,
    and that savings rate uses net savings (debits minus credits)."""

    def test_essential_credit_subtracts(self):
        """A credit (refund) in an Essential category should subtract from
        the essential total, not add to it."""
        txns = [
            _make_txn("Salary/Income", 50000, is_expense=False, date="2026-05-01"),
            _make_txn("Groceries", 5000, is_expense=True, date="2026-05-05"),
            _make_txn("Groceries", 1000, is_expense=False, date="2026-05-10"),  # refund
        ]
        result = compute_monthly_summary(txns)
        may = result[0]
        assert may["total_essential"] == 4000.0  # 5000 - 1000

    def test_discretionary_credit_subtracts(self):
        """A credit (refund) in a Discretionary category should subtract."""
        txns = [
            _make_txn("Salary/Income", 50000, is_expense=False, date="2026-05-01"),
            _make_txn("Shopping", 3000, is_expense=True, date="2026-05-05"),
            _make_txn("Shopping", 500, is_expense=False, date="2026-05-15"),  # refund
        ]
        result = compute_monthly_summary(txns)
        may = result[0]
        assert may["total_discretionary"] == 2500.0  # 3000 - 500

    def test_savings_investment_redemption_subtracts(self):
        """Investment redemptions (credits in Savings bucket) should reduce
        total_savings, not inflate it."""
        txns = [
            _make_txn("Salary/Income", 60000, is_expense=False, date="2026-07-01"),
            _make_txn("Investments", 10000, is_expense=True, date="2026-07-05"),   # invest
            _make_txn("Investments", 50000, is_expense=False, date="2026-07-10"),  # redemption
        ]
        result = compute_monthly_summary(txns)
        july = result[0]
        # Net savings = 10000 - 50000 = -40000, floored at 0.
        assert july["total_savings"] == 0.0
        assert july["savings_rate"] == 0.0

    def test_savings_rate_net_positive(self):
        """When investment debits exceed redemption credits, savings rate
        should reflect the net positive investment."""
        txns = [
            _make_txn("Salary/Income", 50000, is_expense=False, date="2026-05-01"),
            _make_txn("Investments", 8000, is_expense=True, date="2026-05-05"),    # invest
            _make_txn("Investments", 3000, is_expense=False, date="2026-05-15"),   # partial redemption
        ]
        result = compute_monthly_summary(txns)
        may = result[0]
        # Net savings = 8000 - 3000 = 5000
        assert may["total_savings"] == 5000.0
        assert may["savings_rate"] == 10.0  # 5000/50000 * 100

    def test_recurring_obligation_credit_subtracts(self):
        """Credits from a Recurring Obligation payee (refunds, overpayment
        returns) should subtract from the obligation total."""
        # Build a payee that qualifies as Recurring Obligation:
        # ≥3 occurrences, ≥1000 avg, ≤30% credit ratio
        txns = [
            _make_transfer_txn("landlord", 15000, is_expense=True, date="2026-05-01"),
            _make_transfer_txn("landlord", 15000, is_expense=True, date="2026-05-05"),
            _make_transfer_txn("landlord", 15000, is_expense=True, date="2026-05-10"),
            _make_transfer_txn("landlord", 15000, is_expense=True, date="2026-05-15"),
            _make_transfer_txn("landlord", 15000, is_expense=True, date="2026-05-20"),
            _make_transfer_txn("landlord", 5000, is_expense=False, date="2026-05-25"),  # refund
            # Income to avoid None savings_rate
            _make_txn("Salary/Income", 80000, is_expense=False, date="2026-05-01"),
        ]
        result = compute_monthly_summary(txns)
        may = result[0]
        # 5 debits of 15000 = 75000, minus 1 credit of 5000 = 70000
        assert may["total_recurring_obligation"] == 70000.0

    def test_bucket_floors_at_zero(self):
        """When credits exceed debits in a bucket, the total should floor
        at 0 rather than go negative."""
        txns = [
            _make_txn("Salary/Income", 50000, is_expense=False, date="2026-05-01"),
            _make_txn("Shopping", 1000, is_expense=True, date="2026-05-05"),
            _make_txn("Shopping", 3000, is_expense=False, date="2026-05-10"),  # bigger refund
        ]
        result = compute_monthly_summary(txns)
        may = result[0]
        # 1000 - 3000 = -2000, floored at 0
        assert may["total_discretionary"] == 0.0

    def test_net_expense_uses_direction_aware_totals(self):
        """net_expense should reflect direction-corrected bucket totals."""
        txns = [
            _make_txn("Salary/Income", 50000, is_expense=False, date="2026-05-01"),
            _make_txn("Groceries", 5000, is_expense=True, date="2026-05-05"),
            _make_txn("Groceries", 1000, is_expense=False, date="2026-05-10"),   # refund
            _make_txn("Shopping", 3000, is_expense=True, date="2026-05-15"),
            _make_txn("Shopping", 500, is_expense=False, date="2026-05-20"),     # refund
            _make_txn("ATM & Cash Withdrawal", 2000, is_expense=True, date="2026-05-25"),
        ]
        result = compute_monthly_summary(txns)
        may = result[0]
        # Essential: 5000-1000=4000, Discretionary: 3000-500=2500, Cash: 2000
        assert may["net_expense"] == 8500.0

