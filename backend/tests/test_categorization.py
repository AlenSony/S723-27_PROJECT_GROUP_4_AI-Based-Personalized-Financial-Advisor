# Unit tests for categorization logic and models.
import pytest

from app.ml.categorizer import ExpenseCategorizer
from app.ml.normalize import normalize_merchant
from app.ml.rules import CASH_DEPOSIT_CATEGORY, match_rule


@pytest.mark.parametrize("description", [
    "CSH DEP (CDM) CDM1234567 BANK BRANCH",
    "CDM1234567BANK MAIN ROAD",
    "Cash Deposit",
    "ATM CASH DEP",
])
def test_cash_deposit_narrations(description):
    assert match_rule(normalize_merchant(description)) == CASH_DEPOSIT_CATEGORY


def test_generic_transfer_and_cash_withdrawal_are_not_cash_deposits():
    assert match_rule(normalize_merchant("DEP TFR UPI")) != CASH_DEPOSIT_CATEGORY
    assert match_rule(normalize_merchant("ATM CASH WITHDRAWAL")) == "ATM & Cash Withdrawal"


@pytest.mark.parametrize("description", [
    "WDL TFR UPI/DR/123456789012/APJ ABDU/HDFC/apjabdulka/UPI",
    "WDL TFR UPI/DR/123456789012/COLLEGE/SBIN/cechengann/UPI",
    "WDL TFR APJ Abdul Kalam Technological University",
    "WDL TFR College of Engineering Chengannur",
])
def test_education_institutions_take_precedence_over_transfer(description):
    assert match_rule(normalize_merchant(description)) == "Education"


def test_generic_college_reference_does_not_imply_education():
    description = "WDL TFR UPI/DR/123456789012/COLLEGE ROAD/SBIN/localcafe/UPI"
    assert match_rule(normalize_merchant(description)) == "Transfer"


@pytest.mark.parametrize("merchant", [
    "IFTHAR/UT IB",
    "FUNDUQ A/YESB",
    "CAFE CLU/SIBL",
    "KIZZA GR/YESB",
    "DELICIA/SIBL",
    "Deva Cafe/IOBA",
])
def test_food_merchants_take_precedence_over_transfer(merchant):
    description = f"WDL TFR UPI/DR/123456789012/{merchant}/merchantupi/UPI"
    assert match_rule(normalize_merchant(description)) == "Food & Delivery"


def test_dining_reference_in_transfer_memo_does_not_classify_the_payee():
    description = "WDL TFR UPI/DR/123456789012/ALICE/SIBL/alice/DELICIA SIBL"
    assert match_rule(normalize_merchant(description)) == "Transfer"


@pytest.mark.parametrize("memo", ["UPI", "NO R", "Sent", "Paid"])
def test_generic_google_play_upi_debit_requires_review(memo):
    from app.ml.transfer_review import apply_review_fields

    description = f"WDL TFR UPI/DR/123456789012/Google A/UTIB/playstoreg/{memo}"
    category = match_rule(normalize_merchant(description))
    transaction = apply_review_fields({"category": category, "is_expense": True})
    assert category == "Transfer"
    assert transaction["needs_review"] is True


@pytest.mark.parametrize("description", [
    "WDL TFR UPI/DR/123456789012/Google A/UTIB/playstoreg/AutoPay",
    "WDL TFR UPI/DR/123456789012/Google P/UTIB/playstore1/Mand",
    "WDL TFR UPI/DR/123456789012/SPOTIFY/HDFC/merchantupi/Exec",
])
def test_subscription_evidence_still_matches(description):
    assert match_rule(normalize_merchant(description)) == "Subscriptions"


@pytest.mark.parametrize("description", [
    "ATM PENDING AMC",
    "ATM CARD AMC",
    "ATM CARD ANNUAL MAINTENANCE CHARGE",
])
def test_atm_maintenance_charge_is_a_bank_fee(description):
    assert match_rule(normalize_merchant(description)) == "Bank Charges & Fees"


def test_atm_withdrawal_remains_a_cash_withdrawal():
    assert match_rule(normalize_merchant("ATM WDL ATM CASH 1234")) == "ATM & Cash Withdrawal"


@pytest.mark.parametrize("description", [
    "DEP TFR UPI/REV/123456789012",
    "UPI REVERSAL",
])
def test_upi_reversal_takes_precedence_over_a_generic_transfer(description):
    assert match_rule(normalize_merchant(description)) == "UPI Reversal"


@pytest.mark.parametrize("payee", [
    "Amazon P/UTIB/amazon.ref/Refu",
    "PayU/UTIB/poweracces/Flipkart",
    "GOOGLE I/UTIB/goog-payme/UPI",
    "Google P/UTIB/playstore1/UPI",
])
def test_upi_credit_merchant_and_payment_handle_do_not_establish_income(payee):
    from app.ml.transfer_review import apply_review_fields

    description = f"DEP TFR UPI/CR/123456789012/{payee}"
    category = match_rule(normalize_merchant(description))
    transaction = apply_review_fields({"category": category, "is_expense": False})
    assert category == "Transfer"
    assert transaction["needs_review"] is True


@pytest.mark.parametrize(("description", "expected"), [
    ("INTEREST CREDIT", "Interest & Cashback"),
    ("DEP TFR UPI/CR/123456789012/Employer/Payroll", "Salary/Income"),
    ("DEP TFR UPI/CR/123456789012/Google/UPI Cashback", "Interest & Cashback"),
    ("WDL TFR UPI/DR/123456789012/AMAZON/UTIB/merchantupi", "Shopping"),
])
def test_explicit_credit_labels_and_upi_debit_categories_still_match(description, expected):
    assert match_rule(normalize_merchant(description)) == expected


def test_missing_default_model_keeps_rules_and_requests_fallback(monkeypatch, tmp_path):
    monkeypatch.setattr(
        "app.ml.categorizer.DEFAULT_MODEL_PATH",
        str(tmp_path / "missing-model.joblib"),
    )
    categorizer = ExpenseCategorizer()

    rule_result = categorizer.categorize("Swiggy")
    assert rule_result["category"] == "Food & Delivery"
    assert rule_result["source"] == "rule"

    fallback_result = categorizer.categorize("Unknown merchant")
    assert fallback_result == {
        "category": None,
        "spend_type": None,
        "source": "needs_llm_fallback",
        "confidence": 0.0,
        "normalized_text": "unknown merchant",
    }


def test_explicit_missing_model_path_still_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        ExpenseCategorizer(str(tmp_path / "missing-model.joblib"))
