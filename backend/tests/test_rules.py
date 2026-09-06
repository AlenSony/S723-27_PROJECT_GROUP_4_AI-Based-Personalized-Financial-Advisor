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

def test_new_merchant_keywords():
    # Test cases for the 3 new keywords
    assert match_rule("vodafon payment") == "Utilities"
    # Line wrap artifact test
    assert match_rule("vodafon e recharge") == "Utilities"
    
    assert match_rule("scribd subscription") == "Subscriptions"
    
    assert match_rule("school fee xyz") == "Education"
    assert match_rule("schoolfee xyz") == "Education"


# ── Regression tests for pattern fixes validated against second real statement ──
# Each test uses the exact narration that exposed the bug, normalised through
# normalize_merchant() (the production code path).  Before the fix, every one of
# these would resolve to "Transfer" (via the generic "wdl tfr" or "dep tfr" catch-
# all at the bottom of RULES) instead of the correct merchant category.


class TestPlaystoreTrailingCharFix:
    """Google Play purchases: narration identifier is 'playstoreg' (trailing 'g'
    from a continuation token), which does NOT match a \\b-terminated 'playstore'
    pattern.  Fix: drop trailing \\b for playstore."""

    def test_playstoreg_matches_subscriptions(self):
        raw = "WDL TFR UPI/DR/646059362088/Google A/utib/playstoreg/Paid for stuff"
        norm = normalize_merchant(raw)
        result = match_rule(norm)
        # Before fix: "Transfer" (fell through to generic wdl tfr)
        assert result == "Subscriptions"

    def test_exact_playstore_still_matches(self):
        """Ensure the fix didn't break exact 'playstore' (no trailing char)."""
        assert match_rule("playstore purchase") == "Subscriptions"


class TestInsuranceSchemes:
    """Government insurance premiums PMSBY and PMJJBY had zero keyword coverage."""

    def test_pmsby_renewal(self):
        raw = "WDL TFR PMSBY RENEWAL SBISB13407261270061673222"
        norm = normalize_merchant(raw)
        result = match_rule(norm)
        # Before fix: "Transfer"
        assert result == "Insurance"

    def test_pmjjby_renewal(self):
        raw = "WDL TFR PMJJBY RENEWAL SBIJB13407261270046158755"
        norm = normalize_merchant(raw)
        result = match_rule(norm)
        # Before fix: "Transfer"
        assert result == "Insurance"


class TestJioSaavn:
    """JioSaavn (music streaming) had zero keyword coverage."""

    def test_jiosaavn_matches_subscriptions(self):
        raw = "WDL TFR UPI/DR/616665891021/JioSaavn/YESB/jiosaavnpg/Coll"
        norm = normalize_merchant(raw)
        result = match_rule(norm)
        # Before fix: "Transfer"
        assert result == "Subscriptions"


class TestGooglePaySubPatterns:
    """Google Pay is a payment RAIL, not a single merchant. Three distinct sub-
    patterns are handled individually instead of one blanket 'google' rule (which
    was explicitly tested and rejected against real data)."""

    def test_gpay_bp_re_bill_recharge(self):
        raw = "WDL TFR UPI/DR/612996318090/Google I/UTIB/gpay.bp.re/UPI"
        norm = normalize_merchant(raw)
        result = match_rule(norm)
        # Before fix: "Transfer"
        assert result == "Utilities"

    def test_gpayrechar_recharge(self):
        raw = "WDL TFR UPI/DR/610358858320/Google I/UTIB/gpayrechar/UPI"
        norm = normalize_merchant(raw)
        result = match_rule(norm)
        # Before fix: "Transfer"
        assert result == "Utilities"

    def test_goog_payme_cashback_credit(self):
        """'goog-payme' = Google Pay reward micro-credit.  normalize_merchant()
        converts the hyphen to a space, so the pattern must use \\s* bridge."""
        raw = "DEP TFR UPI/CR/894056051036/GOOGLE I/utib/goog-payme/UPI"
        norm = normalize_merchant(raw)
        result = match_rule(norm)
        # Before fix: "Transfer"
        assert result == "Interest & Cashback"

    def test_blanket_google_does_not_match(self):
        """A blanket 'google' rule was explicitly rejected. Bare 'google' narrations
        that aren't one of the three sub-patterns must NOT match any merchant category
        and should fall through to the generic transfer catch-all."""
        norm = normalize_merchant("WDL TFR UPI/DR/123/GOOGLE PAY USER/AXIS/someaddr/UPI")
        result = match_rule(norm)
        # Must NOT match Subscriptions/Utilities/Interest — falls to Transfer
        assert result == "Transfer"


class TestInterestCreditSuffixFix:
    """Real narration text shows 'INTEREST CREDIT' (no '-ed' suffix).
    Old pattern 'interest\\s*credited' required the suffix."""

    def test_interest_credit_without_ed(self):
        norm = normalize_merchant("INTEREST CREDIT")
        result = match_rule(norm)
        # Before fix: None (no match at all — not even Transfer)
        assert result == "Interest & Cashback"

    def test_interest_credited_still_matches(self):
        """Ensure the existing 'INTEREST CREDITED' form still works."""
        assert match_rule("interest credited") == "Interest & Cashback"


# ── Regression tests for pattern fixes validated against third real statement ──
# (431 transactions, 4+ months, validating: M M Mart, Lulu, Indian Railways /
# bdpg2.ir, unbounded railway glued-token, ATM rule two-tier split, BHIM
# recharge, Juice Hub, Jo Bakery, Burger King, APY pension, New India Assurance)


class TestMMMartAndLuluGroceries:
    """M M Mart appeared 19 times with zero rule coverage - the single
    highest-frequency hidden merchant found across all testing."""

    def test_m_m_mart_groceries(self):
        raw = "WDL TFR UPI/DR/205019785721/M M MART/YESB/Q127138773/NO R"
        norm = normalize_merchant(raw)
        result = match_rule(norm)
        # Before fix: "Transfer" (fell through to generic wdl tfr)
        assert result == "Groceries"

    def test_lulu_groceries(self):
        raw = "WDL TFR UPI/DR/112806885787/Lulu Tri/UTIB/LULUTRIVAN/Paym"
        norm = normalize_merchant(raw)
        result = match_rule(norm)
        # Before fix: "Transfer"
        assert result == "Groceries"


class TestIndianRailwaysBdpg2:
    """'Indian R' with UPI handle 'bdpg2.ir@s' is Indian Railways / IRCTC
    ticket booking via BillDesk payment gateway.  Evidence: exact debit-then-
    credit pairs consistent with ticket-booking + cancellation-refund.

    normalize_merchant() converts '.' to ' ', so the pattern must use
    'bdpg2\\s*ir' (NOT 'bdpg2\\.?ir')."""

    def test_bdpg2_ir_matches_travel(self):
        raw = "WDL TFR UPI/DR/100258515368/Indian R/SBIN/bdpg2.ir@s/NO R"
        norm = normalize_merchant(raw)
        result = match_rule(norm)
        # Before fix: "Transfer"
        assert result == "Travel"


class TestRailwayGluedToken:
    """In POS-network narrations, the reference number and merchant name can
    appear with ZERO separator (e.g. '619417734004RAILWAY').  A pattern
    requiring a leading \\b before 'railway' never matches because the
    preceding digit is a word character.  This test validates BOTH the
    unbounded railway pattern AND the ATM-rule reorder (the old bare \\batm\\b
    rule would have intercepted this narration first)."""

    def test_pos_atm_purch_railway_matches_travel(self):
        raw = "POS ATM PURCH OTHPG 619417734004RAILWAY +14157077"
        norm = normalize_merchant(raw)
        result = match_rule(norm)
        # Before BOTH fixes: "ATM & Cash Withdrawal" (bare \batm\b rule fired first)
        # After only railway fix but before ATM reorder: still "ATM & Cash Withdrawal"
        # After both fixes: "Travel"
        assert result == "Travel"


class TestATMRuleSplitNonRegression:
    """Confirm the ATM rule split didn't break genuine cash withdrawals.
    'ATM WDL' / 'ATM CASH' must still match the early, unambiguous ATM rule."""

    def test_genuine_atm_withdrawal(self):
        raw = "ATM WDL ATM CASH 4904 THIRUVALLA ADWM 1 PATHA"
        norm = normalize_merchant(raw)
        result = match_rule(norm)
        assert result == "ATM & Cash Withdrawal"

    def test_bare_atm_still_catches(self):
        """Bare 'ATM' narration (no 'WDL'/'CASH') should still match via
        the end-of-RULES catch-all."""
        assert match_rule("atm transaction") == "ATM & Cash Withdrawal"


class TestBHIMRecharge:
    """BHIM + 'bhimrechar' identifier is a mobile recharge via the government
    BHIM UPI app - architecturally identical to gpay.bp.re/gpayrechar."""

    def test_bhimrechar_matches_utilities(self):
        raw = "WDL TFR UPI/DR/182332609112/BHIM/ICIC/bhimrechar/NO REMAR"
        norm = normalize_merchant(raw)
        result = match_rule(norm)
        # Before fix: "Transfer"
        assert result == "Utilities"


class TestNewFoodMerchants:
    """Juice Hub, Jo Bakery, and Burger King - real merchants with 2-3
    occurrences each in the third statement."""

    def test_juice_hub(self):
        raw = "WDL TFR UPI/DR/192010861158/JUICE HUB/CNRB/juicehub@c/NO"
        norm = normalize_merchant(raw)
        result = match_rule(norm)
        # Before fix: "Transfer"
        assert result == "Food & Delivery"

    def test_jo_bakery(self):
        raw = "WDL TFR UPI/DR/143118233773/JO BAKERY/SBIP/SBIBHIM.IN/Sta"
        norm = normalize_merchant(raw)
        result = match_rule(norm)
        # Before fix: "Transfer"
        assert result == "Food & Delivery"

    def test_burger_king(self):
        raw = "WDL TFR UPI/DR/618055625262/Burger K/KKBK/burgerking/UPI"
        norm = normalize_merchant(raw)
        result = match_rule(norm)
        # Before fix: "Transfer"
        assert result == "Food & Delivery"


class TestAPYPension:
    """'APY_APR26_Mont_1000_...' = Atal Pension Yojana contribution.
    Same instrument class as NPS/PPF, already in Investments."""

    def test_apy_matches_investments(self):
        raw = "DEBIT APY_APR26_Mont_1000_1170020 1505925336_50083527574"
        norm = normalize_merchant(raw)
        result = match_rule(norm)
        # Before fix: None (no match at all)
        assert result == "Investments"


class TestNewIndiaAssurance:
    """'THE NEW INDIA ASSURA(NCE)' appeared as originator in a CEMTEX/ACH
    credit narration - a literal, unambiguous insurance company name."""

    def test_new_india_assurance_matches_insurance(self):
        raw = "CEMTEX DEP ACHCr NACH00000000020073 THE NEW INDIA ASSURA"
        norm = normalize_merchant(raw)
        result = match_rule(norm)
        # Before fix: None (no match at all)
        assert result == "Insurance"


from app.ml.rules import get_financial_role, get_trust_tier, TRUST_TIER_FULL_WEIGHT, TRUST_TIER_TOTALS_ONLY, TRUST_TIER_FLAG_IF_DRIVING

class TestRuleMetadata:
    def test_get_financial_role_known_categories(self):
        assert get_financial_role("Food & Delivery") == "Discretionary"
        assert get_financial_role("Salary/Income") == "Income"
        assert get_financial_role("Transfer") == "Ambiguous Transfer"
        assert get_financial_role("Uncategorized") == "Unclassified"
        assert get_financial_role("Bank Charges & Fees") == "Unclassified"
        
    def test_get_financial_role_unknown_category(self, caplog):
        assert get_financial_role("SomeWeirdCategory") == "Unclassified"
        assert "Unmapped category" in caplog.text

    def test_get_trust_tier(self, caplog):
        assert get_trust_tier("rule", 1.0) == TRUST_TIER_FULL_WEIGHT
        assert get_trust_tier("recurring_pattern", 0.9) == TRUST_TIER_FULL_WEIGHT
        assert get_trust_tier("ml", 0.7) == TRUST_TIER_FULL_WEIGHT
        assert get_trust_tier("ml", 0.69) == TRUST_TIER_TOTALS_ONLY
        assert get_trust_tier("transfer_code_default", 0.9) == TRUST_TIER_TOTALS_ONLY
        assert get_trust_tier("llm_fallback", 0.8) == TRUST_TIER_FLAG_IF_DRIVING
        
        assert get_trust_tier("unknown_source", 0.5) == TRUST_TIER_TOTALS_ONLY
        assert "Unrecognized source" in caplog.text
