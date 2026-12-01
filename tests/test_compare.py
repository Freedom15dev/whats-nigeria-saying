"""Phase 7: economy data, comparison measures and exploration rules. No API calls."""

import re

import pandas as pd
import pytest

from pipeline.compare import DOLLAR, FOOD, ROOT
from pipeline.explore import BELIEFS, PROMOTER_EXTRA, WORRIES


@pytest.mark.parametrize("text, hit", [
    ("The dollar to naira is rising again", True),
    ("Naira don fall again o", True),
    ("I paid $20 for it", True),
    ("Black market rate today", True),
    ("I saved 50k in piggyvest", False),
])
def test_dollar_measure(text, hit):
    assert bool(DOLLAR.search(text)) is hit


def test_food_measure():
    assert FOOD.search("Tomatoes and pepper are so costly now")
    assert not FOOD.search("I invested in a money market fund")


def test_beliefs_and_worries_compile_and_match():
    for pats in (BELIEFS, WORRIES):
        for p in pats.values():
            re.compile(p, re.I)
    assert re.search(BELIEFS["Dollars are the safe place for savings"], "save your money in dollars", re.I)
    assert re.search(BELIEFS["Saving in naira makes you poorer"], "inflation is eating your savings", re.I)
    assert re.search(WORRIES["Rent and housing"], "my landlord increased rent", re.I)
    assert re.search(PROMOTER_EXTRA, "DM me on WhatsApp [phone]", re.I)


def test_economy_table_is_monthly_and_official_rate():
    e = pd.read_csv(ROOT / "data" / "economy" / "economy_monthly.csv")
    assert e["month"].is_unique and e["month"].min() == "2025-01" and e["month"].max() == "2026-11"
    assert e["usd_ngn"].between(1000, 2000).all()          # naira per dollar, official CBN
    sources = (ROOT / "data" / "economy" / "SOURCES.md").read_text(encoding="utf-8")
    assert "OFFICIAL" in sources and "parallel" in sources


def test_app_rates_table_has_the_brief_columns():
    a = pd.read_csv(ROOT / "data" / "manual" / "app_rates.csv")
    assert list(a.columns) == ["app", "product", "advertised_rate_pa", "conditions", "date_seen", "source_url", "source_type"]
    assert a["source_url"].str.startswith("https://").all()
    assert a.loc[a["advertised_rate_pa"].isna(), "conditions"].str.startswith("no figure").all()


def test_findings_are_computed_and_rated():
    from pipeline.findings import build
    f = build()
    assert set(f["strength"]) <= {"solid", "indicative", "weak"}
    assert f["id"].is_unique and (f["n"] > 0).all()
    # cross-platform likes are never called solid
    assert f.loc[f["id"] == "likes_reddit", "strength"].iloc[0] == "weak"
    assert f.loc[f["id"] == "rate_path", "strength"].iloc[0] == "solid"
