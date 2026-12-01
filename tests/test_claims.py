"""Phase 6 money claims (CLAUDE.md 6). No API calls."""

import pytest

from pipeline.claims import amounts, claim_kind, find_apps, implied_rate, parse_amount, parse_claim, rates


@pytest.mark.parametrize("text, value", [
    ("730k", 730_000), ("1m", 1_000_000), ("₦4,000", 4_000), ("N4.6m", 4_600_000),
    ("1.5 million naira", 1_500_000), ("50 thousand", 50_000), ("N100,000", 100_000),
])
def test_parse_amount(text, value):
    assert parse_amount(text) == value


@pytest.mark.parametrize("text", ["$1,300 a month", "20%", "25M in Lagos", "in 2026", "7 years"])
def test_not_a_naira_amount(text):
    assert amounts(text) == []


def test_the_30_nov_example():
    # The brief: 730k at 20%, getting 4k a month -> about 6.6% a year, not 20%.
    # 4,000 x 12 / 730,000 = 6.58%
    assert implied_rate(730_000, 4_000, "month") == pytest.approx(6.58, abs=0.01)
    c = parse_claim("I put 730k in piggyvest at 20% and I'm getting 4k every month")
    assert c["amount_naira"] == 730_000 and c["interest_naira"] == 4_000 and c["period"] == "month"
    assert c["implied_rate_pa"] == pytest.approx(6.58, abs=0.01)
    assert c["rate_stated"] == 20 and c["kind"] == "got" and c["app_or_bank"] == "PiggyVest"


def test_no_implied_rate_without_all_three():
    c = parse_claim("Fixed savings on Kuda is 14% per annum")
    assert c["implied_rate_pa"] is None and c["rate_stated"] == 14 and c["kind"] == "was_promised"


def test_kinds():
    assert claim_kind("How much will 1m give me in a money market fund?") == "asking"
    assert claim_kind("They reduced it from 14% to 10.95%") == "complaint"
    assert claim_kind("I made 40k interest last month") == "got"


def test_daily_interest():
    c = parse_claim("He locked ₦194M on PiggyVest to earn ₦100k daily")
    assert c["implied_rate_pa"] == pytest.approx(100_000 * 365 / 194_000_000 * 100, abs=0.01)


def test_apps_and_rates():
    assert find_apps("piggvest and cowrywise") == ["PiggyVest", "Cowrywise"]
    assert rates("PiggyVest says up to 22 percent but I got 16% interest") == [22, 16]
    assert rates("attacks dropped by 73% this year") == []
    assert rates("interest is 15% but 10% tax is deducted") == [15]


def test_income_is_not_interest():
    c = parse_claim("I make around 400k monthly and save 70k in my piggyvest")
    assert c["implied_rate_pa"] is None and c["interest_naira"] is None


def test_hypothetical_is_asking():
    assert claim_kind("if i invest 20k every month for 15 years in a mutual fund") == "asking"
