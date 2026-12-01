"""Phase 7: set the talk against the economy (CLAUDE.md 1, sub-question 4).

    python -m pipeline.compare

We describe; we never claim cause. Every number comes from these tables:
- data/processed/monthly_talk.csv: per month, posts and the share that mention the
  dollar/exchange rate and food prices (keyword measures from the codebook, not the
  69%-agreement theme labels), next to the official rate and inflation.
- data/processed/rates_compared.csv: rates users state, advertised rates
  (data/manual/app_rates.csv) and the economy's benchmarks.
Charts go to exports/ as PNG plus CSV. May is left out of monthly charts: it holds
only 29 to 31 May.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.chart_style import (AQUA, BLUE, CBN, GREY, NAVY, ORANGE, TEXT_2, base_layout, legend_key, show_legend,  # noqa: E402
                             save, source_line)

POSTS = ROOT / "data" / "processed" / "posts_labelled.parquet"
ECONOMY = ROOT / "data" / "economy" / "economy_monthly.csv"
CLAIMS = ROOT / "data" / "processed" / "money_claims.csv"
APP_RATES = ROOT / "data" / "manual" / "app_rates.csv"
MONTHLY = ROOT / "data" / "processed" / "monthly_talk.csv"
RATES = ROOT / "data" / "processed" / "rates_compared.csv"
MONTHS = ["2026-06", "2026-07", "2026-08", "2026-09", "2026-10", "2026-11"]
LABEL = {m: pd.Timestamp(m).strftime("%b") for m in MONTHS}

DOLLAR = re.compile(r"\bdollars?\b|\busd\b|\$\s?\d|exchange rate|black market|parallel market|\bbdc\b|\baboki\b|"
                    r"\bforex\b|devalu|naira to (the )?dollar|dollar to (the )?naira|"
                    r"naira (has fallen|don fall|is falling|falls?|rise|rises|rising|gain\w*|appreciat\w*|"
                    r"depreciat\w*|stronger|weaker)", re.I)
FOOD = re.compile(r"food ?prices?|food ?stuffs?|price of (food|rice|garri|beans|tomato\w*|yam|pepper|bread)|"
                  r"\btomato\w*|\bpepper\b|\bgarri\b|bag of rice|\byam\b|\bbeans\b|\bonions?\b|\bmarket price|"
                  r"\bfoodstuff", re.I)


def monthly_talk(posts: pd.DataFrame | None = None, econ: pd.DataFrame | None = None) -> pd.DataFrame:
    p = pd.read_parquet(POSTS) if posts is None else posts
    e = pd.read_csv(ECONOMY) if econ is None else econ
    t = p["text"].fillna("")
    p = p.assign(dollar=t.map(lambda s: bool(DOLLAR.search(s))), food=t.map(lambda s: bool(FOOD.search(s))))
    g = p[p["month"].isin(MONTHS)].groupby("month")
    out = pd.DataFrame({"posts": g.size(), "dollar_posts": g["dollar"].sum(), "food_posts": g["food"].sum()})
    out["dollar_share"] = (out["dollar_posts"] / out["posts"] * 100).round(2)
    out["food_share"] = (out["food_posts"] / out["posts"] * 100).round(2)
    by_ch = (p[p["month"].isin(MONTHS)].groupby(["month", "channel"])["dollar"].mean().mul(100).round(2)
             .unstack().add_prefix("dollar_share_"))
    out = out.join(by_ch).reset_index()
    return out.merge(e[["month", "usd_ngn", "usd_days", "inflation", "food_inflation"]], on="month", how="left")


def chart_dollar(m: pd.DataFrame):
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.12, row_heights=[0.55, 0.45],
                        subplot_titles=("Share of posts that mention the dollar or the exchange rate (%)",
                                        "Official naira per US dollar, monthly average (CBN)"))
    x = [LABEL[v] for v in m["month"]]
    fig.add_trace(go.Scatter(x=x, y=m["dollar_share"], mode="lines+markers+text", line=dict(color=ORANGE, width=3),
                             marker=dict(size=12), text=[f"{v:.1f}%" for v in m["dollar_share"]],
                             textposition="top center", textfont=dict(size=19, color=NAVY), name="Dollar talk",
                             showlegend=False), 1, 1)
    fig.add_trace(go.Scatter(x=x, y=m["usd_ngn"], mode="lines+markers+text", line=dict(color=NAVY, width=3),
                             marker=dict(size=12), text=[f"₦{v:,.0f}" + ("*" if d < 15 else "") for v, d in
                                                         zip(m["usd_ngn"], m["usd_days"])],
                             textposition="top center", textfont=dict(size=19, color=NAVY), name="Official rate",
                             showlegend=False), 2, 1)
    fig.update_yaxes(range=[0, max(m["dollar_share"]) * 1.35], ticksuffix="%", row=1, col=1)
    lo, hi = m["usd_ngn"].min(), m["usd_ngn"].max()
    fig.update_yaxes(range=[lo - 40, hi + 40], tickprefix="₦", tickformat=",.0f", row=2, col=1)
    for a in fig.layout.annotations:
        a.font = dict(size=21, color=NAVY)
        a.x, a.xanchor = 0, "left"
    peak = m.loc[m["dollar_share"].idxmax()]
    strongest = m.loc[m["usd_ngn"].idxmin()]
    tail = (", the month the official naira was strongest" if peak["month"] == strongest["month"]
            else f"; the naira was strongest in {pd.Timestamp(strongest['month']):%B}")
    base_layout(fig, f"Dollar talk peaked in {pd.Timestamp(peak['month']):%B} ({peak['dollar_share']:.1f}% of posts){tail}",
                "Two panels, one time axis: each has its own scale. Describes timing; does not show cause.",
                source_line(CBN), n=f"n = {int(m['posts'].sum()):,} posts, {int(m['posts'].min()):,}–{int(m['posts'].max()):,} a month · "
                f"*November averages {int(m['usd_days'].iloc[-1])} trading days", height=1000)
    legend_key(fig, "Dollar talk: share of all posts that mention the dollar or exchange rate", ORANGE, "line")
    legend_key(fig, "Official exchange rate: naira per US dollar, CBN monthly average", NAVY, "line")
    show_legend(fig)
    return fig


def chart_food(m: pd.DataFrame):
    mm = m[m["food_inflation"].notna()]
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.12, row_heights=[0.55, 0.45],
                        subplot_titles=("Share of posts that mention food prices or foodstuff (%)",
                                        "Food inflation, year on year (%)"))
    x = [LABEL[v] for v in mm["month"]]
    fig.add_trace(go.Scatter(x=x, y=mm["food_share"], mode="lines+markers+text", line=dict(color=ORANGE, width=3),
                             marker=dict(size=12), text=[f"{v:.1f}%" for v in mm["food_share"]],
                             textposition="top center", textfont=dict(size=19, color=NAVY)), 1, 1)
    fig.add_trace(go.Scatter(x=x, y=mm["food_inflation"], mode="lines+markers+text", line=dict(color=NAVY, width=3),
                             marker=dict(size=12), text=[f"{v:.1f}%" for v in mm["food_inflation"]],
                             textposition="top center", textfont=dict(size=19, color=NAVY)), 2, 1)
    fig.update_yaxes(range=[0, max(mm["food_share"]) * 1.35], ticksuffix="%", row=1, col=1)
    fig.update_yaxes(range=[0, max(mm["food_inflation"]) * 1.3], ticksuffix="%", row=2, col=1)
    for a in fig.layout.annotations:
        a.font = dict(size=21, color=NAVY)
        a.x, a.xanchor = 0, "left"
    base_layout(fig, f"Food talk stayed small ({mm['food_share'].min():.1f}–{mm['food_share'].max():.1f}% of posts) "
                f"while food inflation ran at {mm['food_inflation'].min():.0f}–{mm['food_inflation'].max():.0f}%",
                "Two panels, one time axis. November inflation is not published yet. Describes; does not show cause.",
                source_line("NBS food inflation via CBN, reused from (+234) Money Matters"),
                n=f"n = {int(mm['posts'].sum()):,} posts", height=1000)
    legend_key(fig, "Food talk: share of all posts that mention food prices or foodstuff", ORANGE, "line")
    legend_key(fig, "Food inflation: year on year, NBS via CBN", NAVY, "line")
    show_legend(fig)
    return fig


def rates_compared(econ: pd.DataFrame | None = None) -> pd.DataFrame:
    """Rates users state (money_claims) vs advertised rates (app_rates) vs benchmarks."""
    e = pd.read_csv(ECONOMY) if econ is None else econ
    c = pd.read_csv(CLAIMS)
    rows = [{"group": "Users say", "label": f"{r.app_or_bank or r.product or 'unnamed'}", "rate": r.rate_stated,
             "month": r.month, "kind": r.kind} for r in c[c["rate_stated"].notna()].astype(object).fillna("").itertuples()]
    if APP_RATES.exists():
        a = pd.read_csv(APP_RATES)
        rows += [{"group": "Advertised", "label": f"{r.app} {r.product}", "rate": r.advertised_rate_pa, "source_type": r.source_type,
                  "month": str(r.date_seen)[:7], "kind": "advertised"} for r in a.dropna(subset=["advertised_rate_pa"]).itertuples()]
    last_infl = e.dropna(subset=["inflation"]).iloc[-1]
    last_tb = e.dropna(subset=["treasuryBill"]).iloc[-1]
    last_sd = e.dropna(subset=["savingsDeposit"]).iloc[-1]
    rows += [{"group": "Economy", "label": f"Headline inflation ({pd.Timestamp(last_infl.month):%b %Y})", "rate": last_infl.inflation, "month": last_infl.month, "kind": "benchmark"},
             {"group": "Economy", "label": f"Food inflation ({pd.Timestamp(last_infl.month):%b %Y})", "rate": last_infl.food_inflation, "month": last_infl.month, "kind": "benchmark"},
             {"group": "Economy", "label": f"Treasury bill rate ({pd.Timestamp(last_tb.month):%b %Y})", "rate": last_tb.treasuryBill, "month": last_tb.month, "kind": "benchmark"},
             {"group": "Economy", "label": f"Bank savings deposit rate ({pd.Timestamp(last_sd.month):%b %Y})", "rate": last_sd.savingsDeposit, "month": last_sd.month, "kind": "benchmark"},
             {"group": "Economy", "label": f"Bank 12-month deposit rate ({pd.Timestamp(last_sd.month):%b %Y})", "rate": last_sd.twelveMonthsDeposit, "month": last_sd.month, "kind": "benchmark"}]
    return pd.DataFrame(rows)


def chart_rates(r: pd.DataFrame):
    users = r[r["group"] == "Users say"]
    adv = r[r["group"] == "Advertised"].sort_values("rate")
    eco = r[r["group"] == "Economy"]
    infl = eco[eco["label"].str.startswith("Headline")]["rate"].iloc[0]
    fig = go.Figure()
    rows = ["Rates users say"] + (["Advertised by apps"] if len(adv) else [])
    jitter = [((i * 37) % 21 - 10) / 50 for i in range(len(users))]
    fig.add_trace(go.Scatter(x=users["rate"], y=[0 + j for j in jitter], mode="markers", name="A rate a user states",
                             marker=dict(size=13, color=BLUE, opacity=0.65, line=dict(color="white", width=2))))
    med = users["rate"].median()
    fig.add_trace(go.Scatter(x=[med], y=[0], mode="markers+text", name="Median of user rates",
                             marker=dict(size=22, color=NAVY, symbol="line-ns", line=dict(width=4, color=NAVY)),
                             text=[f"median {med:.0f}%"], textposition="bottom center", textfont=dict(size=19)))
    if len(adv):
        fig.add_trace(go.Scatter(x=adv["rate"], y=[1] * len(adv), mode="markers", name="An advertised rate",
                                 marker=dict(size=16, color=ORANGE, line=dict(color="white", width=2)),
                                 text=adv["label"], hovertemplate="%{text}: %{x}%"))
        amed = adv["rate"].median()
        fig.add_trace(go.Scatter(x=[amed], y=[1], mode="markers+text", showlegend=False,
                                 marker=dict(size=22, color=NAVY, symbol="line-ns", line=dict(width=4, color=NAVY)),
                                 text=[f"median {amed:.0f}%"], textposition="top center", textfont=dict(size=19)))
    legend_key(fig, "Headline inflation", ORANGE, "line")
    legend_key(fig, "Other benchmarks (labelled at the top)", GREY, "line", dash="dot")
    for _, b in eco.iterrows():
        dash = "solid" if b["label"].startswith("Headline") else "dot"
        fig.add_vline(x=b["rate"], line=dict(color=ORANGE if dash == "solid" else GREY, width=3, dash=dash))
    XMAX = 40
    for i, (_, b) in enumerate(eco.sort_values("rate").iterrows()):
        fig.add_annotation(x=b["rate"], y=len(rows) - 0.45 + 0.17 * i, text=f"{b['label'].split(' (')[0]} {b['rate']:.1f}%",
                           showarrow=False, font=dict(size=17, color=ORANGE if b["label"].startswith("Headline") else TEXT_2),
                           xanchor="left", xshift=6, bgcolor="white")
    beyond = int((users["rate"] > XMAX).sum())
    if beyond:
        fig.add_annotation(x=XMAX, y=0, text=f"+{beyond} rates above {XMAX}% →", showarrow=False, xanchor="right",
                           yshift=-38, font=dict(size=17, color=TEXT_2))
    fig.update_yaxes(tickvals=list(range(len(rows))), ticktext=rows, range=[-0.6, len(rows) + 0.3], showgrid=False)
    fig.update_xaxes(ticksuffix="%", range=[0, XMAX], showgrid=True, gridcolor="#E6E9ED")
    above = (users["rate"] > infl).mean() * 100
    base_layout(fig, f"Most rates people quote beat inflation on paper ({above:.0f}% of them are above {infl:.1f}%)",
                "Rates users state in comments (users say; not checked; about 1 in 6 parsed claims has a wrong number), against benchmarks, % a year",
                source_line(CBN + "; app websites (date seen in data/manual/app_rates.csv)"),
                n=f"n = {len(users)} stated rates" + (f", {len(adv)} advertised rates" if len(adv) else ""), height=820)
    fig.update_layout(margin=dict(l=250))
    return fig


def main() -> int:
    m = monthly_talk()
    m.to_csv(MONTHLY, index=False)
    save(chart_dollar(m), "p7_01_dollar_talk_vs_naira", m[["month", "posts", "dollar_posts", "dollar_share", "usd_ngn", "usd_days"]])
    save(chart_food(m), "p7_02_food_talk_vs_food_inflation", m[["month", "posts", "food_posts", "food_share", "food_inflation"]])
    r = rates_compared()
    r.to_csv(RATES, index=False)
    save(chart_rates(r), "p7_03_rates_users_vs_advertised", r)
    print(m.to_string(index=False))
    print(r.groupby("group")["rate"].describe()[["count", "50%", "min", "max"]].to_string())
    return 0


if __name__ == "__main__":
    sys.exit(main())
