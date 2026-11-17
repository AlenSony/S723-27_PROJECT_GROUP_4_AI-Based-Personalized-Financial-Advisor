import pytest

from app.ml.liquidity import emergency_fund_months


@pytest.mark.parametrize("reserves,essential,obligations,expected", [
    (180000, 30000, 10000, 4.5),
    (0, 30000, 10000, 0),
    (100000, 0, 10000, 10),
    (100000, 0, 0, None),
    (0, 0, 0, None),
    (None, 30000, 10000, None),
    (100000, None, 10000, None),
    (-1, 30000, 10000, None),
    (float("nan"), 30000, 0, None),
    (100000, float("inf"), 0, None),
])
def test_emergency_coverage_requires_liquidity_and_valid_burn(reserves, essential, obligations, expected):
    assert emergency_fund_months(reserves, essential, obligations) == expected
