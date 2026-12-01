"""How we used each platform, and how Nigerians use each one for money talk.

    python -m pipeline.platforms

From the pull log (every credit) and the labelled posts. No API calls.
Writes data/processed/platforms_*.csv and exports/p7_11..13 (PNG + CSV, local working copies;
the public set is exports/findings_pack/).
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
from src.chart_style import (AQUA, BLUE, CHANNEL, NAVY, ORANGE, base_layout, legend_key, save,  # noqa: E402
                             show_legend, source_line)
from pipeline.compare import DOLLAR  # noqa: E402
from pipeline.explore import PROMOTER_EXTRA  # noqa: E402

POSTS = ROOT / "data" / "processed" / "posts_labelled.parquet"
CLAIMS = ROOT / "data" / "processed" / "money_claims.csv"
PULL_LOG = ROOT / "docs" / "pull_log.csv"
OUT = ROOT / "data" / "processed"
NAMES = {"tiktok": "TikTok", "youtube": "YouTube", "reddit": "Reddit"}
ORDER = ["TikTok", "YouTube", "Reddit"]
KIND = {"video": "Videos and threads", "thread": "Videos and threads", "comment": "Comments",
        "reply": "Replies", "transcript": "Transcripts"}
PURPOSE = {"tiktokSearchKeyword": "Finding videos and threads", "youtubeSearch": "Finding videos and threads",
           "redditPosts": "Finding videos and threads", "redditSubredditSearch": "Finding videos and threads",
           "youtubeVideo": "Finding videos and threads",
           "tiktokVideoComments": "Pulling comments", "youtubeVideoComments": "Pulling comments",
           "redditGetComments": "Pulling comments",
           "tiktokVideoTranscript": "Pulling transcripts", "youtubeVideoTranscript": "Pulling transcripts"}
PURPOSE_COLOR = {"Finding videos and threads": BLUE, "Pulling comments": ORANGE, "Pulling transcripts": AQUA}


def collected(p: pd.DataFrame) -> pd.DataFrame:
    t = pd.crosstab(p["kind"].map(KIND), p["channel"].map(NAMES))[ORDER]
    return t.reindex(["Videos and threads", "Comments", "Replies", "Transcripts"]).fillna(0).astype(int)


def credits(log: pd.DataFrame, p: pd.DataFrame) -> pd.DataFrame:
    log = log[log["channel"].isin(NAMES)]
    c = log.assign(purpose=log["endpoint"].map(PURPOSE), channel=log["channel"].map(NAMES))
    t = c.pivot_table(index="channel", columns="purpose", values="credits", aggfunc="sum", fill_value=0).reindex(ORDER)
    t["total"] = t.sum(axis=1)
    t["posts_kept"] = p["channel"].map(NAMES).value_counts().reindex(ORDER)
    t["posts_per_credit"] = (t["posts_kept"] / t["total"]).round(1)
    return t


def profile(p: pd.DataFrame, claims: pd.DataFrame) -> pd.DataFrame:
    t = p["text"].fillna("")
    users = p["kind"].isin(["comment", "reply", "thread"])
    rows = {}
    for ch, name in NAMES.items():
        m = p["channel"] == ch
        u = m & users
        rows[name] = {
            "Posts about money": (p.loc[m, "theme"] != "off_topic").mean() * 100,
            "Mention the dollar or exchange rate": t[m].map(lambda s: bool(DOLLAR.search(s))).mean() * 100,
            "Written in Pidgin": (p.loc[m, "language"] == "pidgin").mean() * 100,
            "State a money claim (amount or rate)": (claims["channel"] == ch).sum() / u.sum() * 100,
            "Possible promoters (high end)": ((p.loc[m, "voice"] == "promoter")
                                              | t[m].str.contains(PROMOTER_EXTRA, case=False, regex=True)
                                              | p.loc[m, "is_duplicate"].astype(bool)).mean() * 100,
            "Comments with 10+ likes": (p.loc[u & p["likes"].notna(), "likes"] >= 10).mean() * 100,
        }
    return pd.DataFrame(rows).round(1)[ORDER]


def chart_collected(t: pd.DataFrame, cr: pd.DataFrame):
    fig = go.Figure()
    for kind, color in zip(t.index, [NAVY, BLUE, ORANGE, AQUA]):
        fig.add_trace(go.Bar(y=ORDER, x=t.loc[kind], name=kind, orientation="h", marker=dict(color=color),
                             text=[f"{v:,}" if v >= 150 else "" for v in t.loc[kind]], textposition="inside",
                             insidetextanchor="middle", textfont=dict(size=17, color="white")))
    tot = t.sum()
    fig.add_trace(go.Scatter(y=ORDER, x=tot, mode="text", text=[f"  {v:,} posts" for v in tot], textposition="middle right",
                             textfont=dict(size=19, color=NAVY), showlegend=False, cliponaxis=False))
    fig.update_layout(barmode="stack", bargap=0.35)
    fig.update_xaxes(showticklabels=False, showgrid=False, showline=False, ticks="", range=[0, tot.max() * 1.2])
    fig.update_yaxes(showgrid=False, tickfont=dict(size=21, color=NAVY), autorange="reversed")
    big = tot.idxmax()
    share = (t.loc["Comments"].sum() + t.loc["Replies"].sum()) / tot.sum() * 100
    base_layout(fig, f"{big} gave the most posts, and {share:.0f}% of everything is comments and replies, not videos",
                "Posts kept after cleaning (29 May to 29 Nov 2026, Nigerian conversations only), by platform and kind. "
                "X was tested and dropped (search returned nothing); Facebook was out of scope",
                source_line(), n=f"n = {int(tot.sum()):,} posts", height=720)
    fig.update_layout(margin=dict(l=170), legend=dict(traceorder="normal"))
    fig.update_xaxes(ticks="", showline=False)
    return fig


def chart_credits(cr: pd.DataFrame):
    fig = go.Figure()
    for purpose, color in PURPOSE_COLOR.items():
        v = cr[purpose] if purpose in cr else pd.Series(0, index=cr.index)
        fig.add_trace(go.Bar(y=ORDER, x=v, name=purpose, orientation="h", marker=dict(color=color),
                             text=[f"{int(x)}" if x >= 20 else "" for x in v], textposition="inside",
                             insidetextanchor="middle", textfont=dict(size=17, color="white")))
    fig.add_trace(go.Scatter(y=ORDER, x=cr["total"], mode="text", showlegend=False, cliponaxis=False,
                             text=[f"  {int(c)} credits → {int(k):,} posts ({r:.0f} per credit)" for c, k, r in
                                   zip(cr["total"], cr["posts_kept"], cr["posts_per_credit"])],
                             textposition="middle right", textfont=dict(size=19, color=NAVY)))
    fig.update_layout(barmode="stack", bargap=0.35)
    fig.update_xaxes(showticklabels=False, showgrid=False, showline=False, ticks="", range=[0, cr["total"].max() * 1.9])
    fig.update_yaxes(showgrid=False, tickfont=dict(size=21, color=NAVY), autorange="reversed")
    best = cr["posts_per_credit"].idxmax()
    base_layout(fig, f"{best} gave the most posts per credit; YouTube cost more because its dates had to be fetched one by one",
                "Scrape Atlas credits by platform and purpose, from the pull log (every call is logged). "
                "Finding includes YouTube's exact-date calls (120 credits). The 30 Nov test calls are included; X's 4 test credits are not shown",
                source_line(), n=f"n = {int(cr['total'].sum())} credits on TikTok, YouTube and Reddit", height=720)
    fig.update_layout(margin=dict(l=170))
    fig.update_xaxes(ticks="", showline=False)
    return fig


def chart_profile(pr: pd.DataFrame, n: pd.Series):
    measures = list(pr.index)
    fig = make_subplots(rows=2, cols=3, subplot_titles=measures, vertical_spacing=0.2, horizontal_spacing=0.06)
    for i, m in enumerate(measures):
        r, c = i // 3 + 1, i % 3 + 1
        v = pr.loc[m]
        fig.add_trace(go.Bar(x=ORDER, y=v.values, marker=dict(color=[CHANNEL[o] for o in ORDER], cornerradius=4),
                             text=[f"{x:.1f}%" for x in v.values], textposition="outside", cliponaxis=False,
                             textfont=dict(size=18, color=NAVY), showlegend=False), r, c)
        fig.update_yaxes(range=[0, max(v.max() * 1.3, 1)], showticklabels=False, showgrid=False, row=r, col=c)
        fig.update_xaxes(showticklabels=False, ticks="", showline=True, row=r, col=c)
    for a in fig.layout.annotations:
        a.font = dict(size=20, color=NAVY)
    top = {m: pr.loc[m].idxmax() for m in measures}
    said = {}
    for m, o in top.items():
        said.setdefault(o, []).append(m)
    short = {"Posts about money": "the most money talk", "Mention the dollar or exchange rate": "the most dollar talk",
             "Written in Pidgin": "the most Pidgin", "State a money claim (amount or rate)": "the most money claims",
             "Possible promoters (high end)": "the most promoters", "Comments with 10+ likes": "the most-liked comments"}
    parts = [f"{o} has " + " and ".join(short[m] for m in said[o]) for o in ORDER if o in said]
    base_layout(fig, "Three platforms, three conversations: " + "; ".join(parts),
                "Share of each platform's posts (money claims: per 100 comments, replies and Reddit posts). Likes: Reddit counts upvote score, "
                "TikTok and YouTube count likes, so that panel compares unlike things",
                source_line(), n=" · ".join(f"{o}: n = {n[o]:,} posts" for o in ORDER), height=950)
    for o in ORDER:
        legend_key(fig, o, CHANNEL[o])
    show_legend(fig)
    return fig


def main() -> int:
    p = pd.read_parquet(POSTS)
    claims = pd.read_csv(CLAIMS)
    log = pd.read_csv(PULL_LOG)
    t = collected(p)
    cr = credits(log, p)
    pr = profile(p, claims)
    t.to_csv(OUT / "platforms_collected.csv")
    cr.to_csv(OUT / "platforms_credits.csv")
    pr.to_csv(OUT / "platforms_profile.csv")
    save(chart_collected(t, cr), "p7_11_what_we_collected", t.reset_index().rename(columns={"kind": "kind"}))
    save(chart_credits(cr), "p7_12_credits_by_platform", cr.reset_index())
    save(chart_profile(pr, p["channel"].map(NAMES).value_counts()), "p7_13_platform_profile", pr.reset_index())
    print(t.to_string(), "\n\n", cr.to_string(), "\n\n", pr.to_string())
    return 0


if __name__ == "__main__":
    sys.exit(main())
