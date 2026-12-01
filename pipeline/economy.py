"""Economy data for phase 7, reused from (+234) Money Matters (CLAUDE.md 2).

    python -m pipeline.economy [path/to/naija-money-dashboard]

Same cleaning as Money Matters: this script loads Money Matters' own
pipeline/clean.py (read only) and runs its parse/fix functions on its raw CBN files.
Money Matters' panel stops at September 2026 (its latest full month for every
series); its raw files, pulled 23 Nov 2026, hold October inflation and daily
exchange rates into November, so this extends the months we need to November.

Checks every value against Money Matters' panel.csv for the months both have, and
stops if any differs. Makes no network calls.

Writes data/economy/economy_monthly.csv (Jan 2025 to Nov 2026) and
data/economy/SOURCES.md.

The exchange rate is the OFFICIAL CBN central rate (monthly average of daily rates).
The street (parallel) rate is not in this data: every chart says which rate it uses.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MM = ROOT.parent / "naija-money-dashboard"
OUT_DIR = ROOT / "data" / "economy"
OUT = OUT_DIR / "economy_monthly.csv"
SOURCES = OUT_DIR / "SOURCES.md"
START, END = "2025-01-01", "2026-11-01"
COLUMNS = ["inflation", "food_inflation", "core_inflation", "usd_ngn", "usd_days",
           "treasuryBill", "savingsDeposit", "twelveMonthsDeposit", "mpr"]


def _load_clean(mm: Path):
    spec = importlib.util.spec_from_file_location("mm_clean", mm / "pipeline" / "clean.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def build(mm: Path = DEFAULT_MM) -> tuple[pd.DataFrame, list[str]]:
    clean = _load_clean(mm)
    raw = mm / "data" / "raw"
    load = lambda name: json.loads((raw / f"{name}.json").read_text(encoding="utf-8"))
    log = []

    infl = clean.parse_inflation(load("inflation"))
    for fix in ("fix_june_2025_inflation",):
        out = getattr(clean, fix)(infl)
        infl, msg = out if isinstance(out, tuple) else (out, "")
        log.append(msg)
    mm_rates = clean.parse_money_market(load("money_market"))
    for fix in ("fix_policy_rate", "fix_tbill_zeros", "fix_one_month_spikes"):
        out = getattr(clean, fix)(mm_rates)
        mm_rates, msg = (out[0], out[1]) if isinstance(out, tuple) else (out, "")
        log.append(msg)
    usd, msg = clean.usd_monthly_average(clean.parse_usd_daily(load("exchange_rates")))
    log.append(msg)

    df = (infl.merge(mm_rates, on="month", how="outer").merge(usd, on="month", how="outer")
              .sort_values("month"))
    df = df[(df["month"] >= START) & (df["month"] <= END)][["month"] + COLUMNS].reset_index(drop=True)

    # Same numbers as Money Matters wherever its panel has them
    panel = pd.read_csv(mm / "data" / "processed" / "panel.csv", parse_dates=["month"])
    both = df.merge(panel[["month"] + COLUMNS], on="month", suffixes=("", "_mm"))
    for c in COLUMNS:
        a, b = both[c], both[f"{c}_mm"]
        bad = both[(a.isna() != b.isna()) | ((a - b).abs() > 1e-6)]
        if len(bad):
            raise SystemExit(f"Differs from Money Matters panel: {c} in {bad['month'].dt.strftime('%Y-%m').tolist()}")
    log.append(f"Matches Money Matters panel.csv for every column, {both['month'].min():%b %Y} to {both['month'].max():%b %Y}.")
    return df, [m for m in log if m]


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    mm = Path(argv[0]) if argv else DEFAULT_MM
    df, log = build(mm)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = df.assign(month=df["month"].dt.strftime("%Y-%m"))
    out.to_csv(OUT, index=False)
    manifest = json.loads((mm / "data" / "raw" / "manifest.json").read_text(encoding="utf-8"))
    last_day = max(r["ratedate"] for r in json.loads((mm / "data" / "raw" / "exchange_rates.json").read_text(encoding="utf-8"))
                   if r["currency"].strip() == "US DOLLAR")
    lines = [
        "# Economy data: sources and notes", "",
        "Reused from (+234) Money Matters (`naija-money-dashboard`), with its own cleaning code",
        "(`pipeline/clean.py`) run on its raw CBN files by `pipeline/economy.py`.", "",
        "| Series | Source | Raw file pulled | sha256 |", "|---|---|---|---|",
    ]
    for key in ("inflation", "money_market", "exchange_rates"):
        m = manifest[key]
        lines.append(f"| {key} | {m['url']} | {m['pulled_at_utc']} | `{m['sha256'][:16]}…` |")
    lines += ["", "## Notes", "",
              "- **Exchange rate:** the OFFICIAL CBN central rate, naira per US dollar, monthly average of",
              "  daily rates. Not the street (parallel) rate, which this data does not have.",
              f"- **November 2026** averages the trading days up to {last_day} only (`usd_days`).",
              "- **Inflation** is year-on-year (headline, food, core). November 2026 is not published yet.",
              "- **Food prices:** Money Matters has food *inflation*, not prices of single items. Charts use",
              "  food inflation.",
              "- **Rates** (T-bill, savings deposit, 12-month deposit, MPR) are CBN averages, % a year.", "",
              "## Cleaning log", ""] + [f"- {m}" for m in log]
    SOURCES.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(out.tail(12).to_string(index=False))
    print("\n".join(log[-2:]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
