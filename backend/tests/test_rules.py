import pytest
from app.ml.rules import match_rule
from app.ml.normalize import normalize_merchant

def test_wdl_tfr_rule():
    # Test cases provided in the prompt
    test_cases = [
        "WDL TFR UPI/DR/609167707211/LOIS ROS/FDRL/loisrose20/UPI 0097692162094 AT 13407 THIRUVALLA ROAD MALLAPPALLY",
        "WDL TFR UPI/DR/609170791820/EVIN JA/SBIN/evinjaison/UPI 0097692162094 AT 13407 THIRUVALLA ROAD MALLAPPALLY",
        "WDL TFR UPI/DR/609170804026/HRITHIK K/UBIN/hrithik253/UPI 0097692162094 AT 13407 THIRUVALLA ROAD MALLAPPALLY",
        "WDL TFR UPI/DR/609170796850/HRITHIK K/UBIN/hrithik253/UPI 0097692162094 AT 13407 THIRUVALLA ROAD MALLAPPALLY",
        "WDL TFR UPI/DR/609170881761/JOEL GEO/SIBL/joelmathew/UPI 0097692162094 AT 13407 THIRUVALLA ROAD MALLAPPALLY"
    ]
    for case in test_cases:
        # Rules operate on lowercased normalized text usually, though match_rule gets whatever normalize_merchant outputs.
        # Let's test against the lowercased version since normalize_merchant lowercases it.
        normalized = case.lower()
        assert match_rule(normalized) == "Transfer"

def test_p2a_overrides_nothing_if_no_merchant():
    assert match_rule("upi imps p2a 123456789") == "Transfer"

def test_regression_wdl_tfr_does_not_swallow_merchant():
    # A generic structural marker like "WDL TFR" should NOT preempt a valid merchant
    # like "SWIGGY" which appears later in the string.
    raw_desc = "WDL TFR UPI/DR/12345/SWIGGY LTD/HDFC/swiggy_pay/UPI AT"
    norm = normalize_merchant(raw_desc)
    assert match_rule(norm) == "Food & Delivery"

def test_existing_rules_regression():
    # Ensure existing rules are not broken
    assert match_rule("swiggy instamart order") == "Groceries"
    assert match_rule("swiggy food") == "Food & Delivery"
    assert match_rule("amazon shopping") == "Shopping"
    assert match_rule("amazon prime video") == "Subscriptions"
    assert match_rule("netflix monthly") == "Subscriptions"
    assert match_rule("atm cash wdl") == "ATM & Cash Withdrawal"
    assert match_rule("salary credited") == "Salary/Income"
