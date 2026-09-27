"""
Regression test for the Savings Recommender data pipeline bug (Sep 2026).

Reproduces the exact May–July scenario from the live chatbot report:
  1. "Recurring obligations" 2–3× income → caused by credits (refunds,
     overpayment returns) being *added* instead of subtracted from the
     Recurring Obligation bucket.
  2. Savings rate 8% → 29% → 92% across May–July → caused by investment
     redemption credits inflating total_savings instead of subtracting.

These tests ensure the fixed direction-aware aggregation in
``compute_monthly_summary`` produces correct, traceable numbers.
"""

import pytest

from app.ml.financial_planning import (
    classify_transfer_payees,
    compute_monthly_summary,
)


# ── Helpers ──────────────────────────────────────────────────────────────────

def _make_txn(category, amount, is_expense, date, payee_id=""):
    return {
        "date": date,
        "category": category,
        "amount": amount,
        "is_expense": is_expense,
        "payee_id": payee_id,
    }


def _make_transfer(payee_id, amount, is_expense, date):
    return {
        "date": date,
        "category": "Transfer",
        "amount": amount,
        "is_expense": is_expense,
        "payee_id": payee_id,
    }


# ── Synthetic dataset modelled on the bug report ─────────────────────────────

def _build_may_july_transactions():
    """Build a synthetic transaction set that reproduces the reported symptoms.

    Scenario:
      - User earns ~₹50,000/month salary (May, June, July).
      - Has a recurring obligation payee ("landlord_upi") paid ~₹15,000/month.
      - In June, landlord refunds ₹5,000 overpayment (credit from obligation payee).
      - Invests ₹4,000/month in May, ₹15,000 in June (SIP + lump sum).
      - In July, redeems ₹45,000 from mutual fund (large credit in Investments).
      - Has normal essential/discretionary expenses each month.

    Before the fix:
      - Recurring obligation in June = 15000 + 5000 = 20000 (wrong: should be 10000)
      - July savings = ₹4000 (invest) + ₹45000 (redemption) = ₹49000
        → savings_rate = 49000/50000 = 98% (wrong: should be 0%)
    """
    txns = []

    # ── May ──────────────────────────────────────────────────────────────
    txns.append(_make_txn("Salary/Income", 50000, is_expense=False, date="2026-05-01"))
    txns.append(_make_txn("Groceries", 4000, is_expense=True, date="2026-05-03"))
    txns.append(_make_txn("Utilities", 2000, is_expense=True, date="2026-05-05"))
    txns.append(_make_txn("Food & Delivery", 3000, is_expense=True, date="2026-05-08"))
    txns.append(_make_txn("Investments", 4000, is_expense=True, date="2026-05-10"))    # SIP
    txns.append(_make_txn("Transport", 1500, is_expense=True, date="2026-05-12"))
    # Recurring obligation payee — 5 debits across May-Jul to qualify as recurring
    txns.append(_make_transfer("landlord_upi", 15000, is_expense=True, date="2026-05-01"))

    # ── June ─────────────────────────────────────────────────────────────
    txns.append(_make_txn("Salary/Income", 50000, is_expense=False, date="2026-06-01"))
    txns.append(_make_txn("Groceries", 3500, is_expense=True, date="2026-06-03"))
    txns.append(_make_txn("Utilities", 2200, is_expense=True, date="2026-06-05"))
    txns.append(_make_txn("Food & Delivery", 2500, is_expense=True, date="2026-06-08"))
    txns.append(_make_txn("Investments", 10000, is_expense=True, date="2026-06-10"))   # SIP
    txns.append(_make_txn("Investments", 5000, is_expense=True, date="2026-06-15"))    # extra lump sum
    txns.append(_make_txn("Transport", 1000, is_expense=True, date="2026-06-12"))
    txns.append(_make_transfer("landlord_upi", 15000, is_expense=True, date="2026-06-01"))
    # Landlord overpayment refund — this credit was being ADDED as obligation
    txns.append(_make_transfer("landlord_upi", 5000, is_expense=False, date="2026-06-20"))

    # ── July ─────────────────────────────────────────────────────────────
    txns.append(_make_txn("Salary/Income", 50000, is_expense=False, date="2026-07-01"))
    txns.append(_make_txn("Groceries", 4200, is_expense=True, date="2026-07-03"))
    txns.append(_make_txn("Utilities", 1800, is_expense=True, date="2026-07-05"))
    txns.append(_make_txn("Food & Delivery", 2000, is_expense=True, date="2026-07-08"))
    txns.append(_make_txn("Investments", 4000, is_expense=True, date="2026-07-10"))    # SIP
    # Large mutual fund redemption — this credit was being ADDED to savings
    txns.append(_make_txn("Investments", 45000, is_expense=False, date="2026-07-15"))
    txns.append(_make_txn("Transport", 1200, is_expense=True, date="2026-07-12"))
    txns.append(_make_transfer("landlord_upi", 15000, is_expense=True, date="2026-07-01"))
    txns.append(_make_transfer("landlord_upi", 15000, is_expense=True, date="2026-07-15"))

    return txns


# ═══════════════════════════════════════════════════════════════════════════════
# Regression tests
# ═══════════════════════════════════════════════════════════════════════════════


class TestMayJulyRecurringObligationRegression:
    """Verify that recurring obligation totals are correct when the
    obligation payee occasionally sends credits (refunds)."""

    @pytest.fixture
    def monthly(self):
        txns = _build_may_july_transactions()
        result = compute_monthly_summary(txns)
        return {r["month"]: r for r in result}

    def test_may_recurring_obligation(self, monthly):
        """May: 1 debit of ₹15,000 to landlord → obligation = 15000."""
        assert monthly["2026-05"]["total_recurring_obligation"] == 15000.0

    def test_june_recurring_obligation_with_refund(self, monthly):
        """June: 1 debit of ₹15,000, 1 credit of ₹5,000 → obligation = 10000."""
        assert monthly["2026-06"]["total_recurring_obligation"] == 10000.0

    def test_july_recurring_obligation(self, monthly):
        """July: 2 debits of ₹15,000 → obligation = 30000."""
        assert monthly["2026-07"]["total_recurring_obligation"] == 30000.0

    def test_obligation_never_exceeds_income(self, monthly):
        """No month's recurring obligation should exceed income in this
        scenario — the old bug caused 2–3× inflation."""
        for month_key in ("2026-05", "2026-06", "2026-07"):
            m = monthly[month_key]
            assert m["total_recurring_obligation"] <= m["total_income"], (
                f"{month_key}: obligation {m['total_recurring_obligation']} > "
                f"income {m['total_income']}"
            )


class TestMayJulySavingsRateRegression:
    """Verify that savings rate is computed from net savings (investment
    debits minus redemption credits), not the raw sum."""

    @pytest.fixture
    def monthly(self):
        txns = _build_may_july_transactions()
        result = compute_monthly_summary(txns)
        return {r["month"]: r for r in result}

    def test_may_savings_rate(self, monthly):
        """May: ₹4,000 invested, no redemptions → 4000/50000 = 8%."""
        assert monthly["2026-05"]["total_savings"] == 4000.0
        assert monthly["2026-05"]["savings_rate"] == 8.0

    def test_june_savings_rate(self, monthly):
        """June: ₹15,000 invested, no redemptions → 15000/50000 = 30%."""
        assert monthly["2026-06"]["total_savings"] == 15000.0
        assert monthly["2026-06"]["savings_rate"] == 30.0

    def test_july_savings_rate_not_inflated(self, monthly):
        """July: ₹4,000 invested, ₹45,000 redeemed → net = -41000, floored at 0.
        Savings rate = 0%, NOT the 92% from the old bug."""
        assert monthly["2026-07"]["total_savings"] == 0.0
        assert monthly["2026-07"]["savings_rate"] == 0.0

    def test_no_savings_rate_above_100_for_non_partial(self, monthly):
        """No non-partial month should produce a savings rate > 100%."""
        for month_key in ("2026-05", "2026-06", "2026-07"):
            m = monthly[month_key]
            if not m["is_partial_month"] and m["savings_rate"] is not None:
                assert m["savings_rate"] <= 100.0, (
                    f"{month_key}: savings_rate {m['savings_rate']}% > 100%"
                )


class TestMayJulyIncomeStability:
    """Verify income totals are stable and unaffected by the direction fix
    (income was already correctly guarded on is_expense)."""

    @pytest.fixture
    def monthly(self):
        txns = _build_may_july_transactions()
        result = compute_monthly_summary(txns)
        return {r["month"]: r for r in result}

    def test_income_consistent_across_months(self, monthly):
        """Each month has exactly ₹50,000 salary income."""
        for month_key in ("2026-05", "2026-06", "2026-07"):
            assert monthly[month_key]["total_income"] == 50000.0


class TestTransferLabelPreComputation:
    """Verify that pre-computing transfer labels from the full transaction
    set produces correct payee classifications even when single-month
    slices have too few occurrences."""

    def test_cross_month_payee_classified_correctly(self):
        """A payee with 1 occurrence per month × 5 months should be classified
        as Recurring Obligation when labels are pre-computed from full history,
        but would fail (default to Social) per-month."""
        txns = [
            _make_transfer("rent_payee", 12000, is_expense=True, date="2026-03-01"),
            _make_transfer("rent_payee", 12000, is_expense=True, date="2026-04-01"),
            _make_transfer("rent_payee", 12000, is_expense=True, date="2026-05-01"),
            _make_transfer("rent_payee", 12000, is_expense=True, date="2026-06-01"),
            _make_transfer("rent_payee", 12000, is_expense=True, date="2026-07-01"),
        ]

        # Per-month: only 1 transfer each → fails min_occurrences=3
        transfer_txns_may_only = [t for t in txns if t["date"][:7] == "2026-05"]
        labels_single = classify_transfer_payees(transfer_txns_may_only)
        assert labels_single.get("rent_payee") == "Social/Discretionary (Transfer)"

        # Full history: 5 transfers → passes min_occurrences=3
        labels_full = classify_transfer_payees(txns)
        assert labels_full["rent_payee"] == "Recurring Obligation (Transfer)"

    def test_precomputed_labels_passed_to_summary(self):
        """compute_monthly_summary with pre-computed labels should use them
        instead of re-classifying from the (possibly single-month) input."""
        # Only July's transactions
        july_txns = [
            _make_txn("Salary/Income", 50000, is_expense=False, date="2026-07-01"),
            _make_transfer("rent_payee", 12000, is_expense=True, date="2026-07-01"),
        ]

        # Without pre-computed labels: rent_payee has only 1 occurrence →
        # classified as Social/Discretionary
        result_no_precompute = compute_monthly_summary(july_txns)
        july_no = result_no_precompute[0]
        assert july_no["total_social_transfer"] == 12000.0
        assert july_no["total_recurring_obligation"] == 0.0

        # With pre-computed labels from full history
        precomputed = {"rent_payee": "Recurring Obligation (Transfer)"}
        result_with_precompute = compute_monthly_summary(
            july_txns, transfer_payee_labels=precomputed,
        )
        july_pre = result_with_precompute[0]
        assert july_pre["total_recurring_obligation"] == 12000.0
        assert july_pre["total_social_transfer"] == 0.0
