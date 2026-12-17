"""Synthetic variations on compact bank narrations, including wrapped fields."""

import pytest

from app.ml.category_suggestions import suggest_expense_categories
from app.ml.normalize import normalize_merchant
from app.ml.parser.payee_extractor import extract_payee_id
from app.ml.rules import match_rule
from app.ml.upi_review import UPI_MARKER, extract_upi_debit_memo, review_upi_payee


@pytest.mark.parametrize("address, expected", [
    ("NetFlixUPI.payu@hd fcbank", "Subscriptions"),
    ("CF.chai hut@bank", "Food & Delivery"),
    ("chaihut.cf@upi", "Food & Delivery"),
    ("swiggyinstamart@okaxis", "Groceries"),
    ("ze ptoOnline@upi", "Groceries"),
    ("riverbendsupermarket@bank", "Groceries"),
    ("hillsidesuperm arket@", "Groceries"),
    ("keralartconline@ybl", "Transport"),
    ("kmrlprepaidcard42.rz", "Transport"),
    ("apollopharmacyoffli\nne@ax", "Healthcare"),
    ("gpay-tv-internet@okaxis", "Utilities"),
    ("gpayrecharge42@bank", "Utilities"),
    ("CP.BookMyShow@bank", "Entertainment"),
    ("apjabdulkalamtechn ol.123", "Education"),
    ("westsidebakery@bank", "Food & Delivery"),
    ("induspharmacy@upi", "Healthcare"),
    ("spotify.payu@upi", "Subscriptions"),
])
def test_upi_merchant_uses_payee_only(address, expected):
    debit = f"UPI_OUT/123456789012/{address}/Paid_via_Salary/9999"
    assert match_rule(normalize_merchant(debit)) == expected
    credit = debit.replace("UPI_OUT", "UPI_IN")
    assert match_rule(normalize_merchant(credit)) == "Transfer"


@pytest.mark.parametrize("payee", [
    "q12345678@ybl", "paytmqr99@paytm", "name-netflix@upi", "salary@upi",
    "person@jio", "payu@bank", "person@bank", "uber123@bank", "gpay-creditcard@upi",
])
def test_opaque_handles_and_merchant_names_in_notes_stay_in_review(payee):
    raw = f"UPIOUT/123456789012/{payee}/Netflix@upi"
    assert match_rule(normalize_merchant(raw)) == "Transfer"
    assert extract_payee_id(raw) == payee
    assert review_upi_payee(raw, "")[0] == payee


def test_wrap_repair_is_shared_by_parser_review_and_suggestions():
    raw = "UPIOUT/123456789012/Some-Store.9@ok\naxis/paid_via_other@bank"
    assert UPI_MARKER.search(raw)
    assert extract_payee_id(raw) == "some-store.9@okaxis"
    assert review_upi_payee(raw, "wrong@bank")[0] == "some-store.9@okaxis"
    pending = {"description": raw, "needs_review": True, "is_expense": True}
    past = {"description": "UPI/DR/1234/Shop/UTIB/some-store.9@okaxis/Paid",
            "manual_category": "Groceries", "is_expense": True}
    suggest_expense_categories([past], [pending])
    assert pending["suggested_category"] == "Groceries"


def test_missing_handle_cannot_be_grouped_by_memo_or_reference():
    raw = "UPIOUT/987654321098/merchant/other@bank"
    assert extract_payee_id(raw) == ""
    assert review_upi_payee(raw, "other@bank")[0] is None
    assert extract_upi_debit_memo(raw) is None
    assert extract_upi_debit_memo("UPIOUT/1234/name@upi/School_fees/123") == "School fees"
    assert extract_upi_debit_memo("UPI_IN/1234/name@upi/School_fees/123") is None


def test_standard_upi_merchant_handle_and_bank_credit_markers():
    assert match_rule(normalize_merchant("UPI/DR/123456789012/NETF/HDFC/netflixupi.payu@upi/Paid")) == "Subscriptions"
    assert match_rule(normalize_merchant("SBINT:01-04-2026_to_30-06-2026")) == "Interest & Cashback"
    assert match_rule(normalize_merchant("ACHCR/POWER_COMPANY/123/FIO")) == "Transfer"
    assert match_rule(normalize_merchant("ACHCR/JIO_FINANCIAL/123/FIO")) == "Transfer"
    assert match_rule(normalize_merchant("ACHCR/COMPANY/PAYROLL")) == "Salary/Income"
