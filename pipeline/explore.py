"""Phase 7 exploration: the sub-questions in CLAUDE.md 1, and what else the data allows.

    python -m pipeline.explore

Keyword measures (independent of the 69%-agreement theme labels) wherever possible;
theme, mood and voice labels where nothing else will do, always with n.
Writes tables to data/processed/explore_*.csv and charts to exports/p7_*.png (+ CSV): local
working copies; src/story.py copies them into exports/findings_pack/, the public set.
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
from src.chart_style import AQUA, BLUE, GREY, NAVY, ORANGE, TEXT_2, base_layout, legend_key, save, show_legend, source_line  # noqa: E402
from pipeline.compare import DOLLAR, FOOD, MONTHS  # noqa: E402

POSTS = ROOT / "data" / "processed" / "posts_labelled.parquet"
MENTIONS = ROOT / "data" / "processed" / "app_mentions.csv"
OUT = ROOT / "data" / "processed"
USER_KINDS = ["comment", "reply", "thread"]
CHANNELS = {"tiktok": "TikTok", "youtube": "YouTube", "reddit": "Reddit"}
THEME_NAMES = {"saving": "Saving", "dollars": "Dollars", "investing": "Investing", "land_or_gold": "Land or gold",
               "spending": "Spending", "japa": "Japa", "worries": "Worries", "scams": "Scams",
               "trust_and_safety": "Trust and safety", "politics": "Politics", "off_topic": "Off-topic"}

WORRIES = {
    "Food prices": FOOD.pattern + r"|\bhunger\b|\bhungry\b",
    "Rent and housing": r"\brent\b|landlord|accommodation|agent fee|house hunting",
    "Fuel and transport": r"\bfuel\b|\bpetrol\b|\bpms\b|transport|\bfare\b",
    "Electricity": r"light bills?|electricity|\bnepa\b|tariff|band a\b|generator",
    "School fees": r"school fees|tuition",
    "Pay and jobs": r"salary|minimum wage|unemploy\w*|no job|jobless|\bpay rise",
    "The naira and the dollar": DOLLAR.pattern,
    "Can't save or afford": r"can'?t (save|afford)|cannot (save|afford)|\bbroke\b|no money|survival|suffer\w*|hardship",
    "Losing money to a bank or app": r"took my money|my money (is |don )?gone|can'?t withdraw|cannot withdraw|deducted|debited",
}
BELIEFS = {
    "Dollars are the safe place for savings": r"(save|keep|hold|store|put) (your |my )?(money |savings |it )?in (usd|dollars?)|"
                                              r"dollars? (is|are) (the )?(only |best |safest )|convert (your |my )?(money|naira|savings) (to|into) dollars?",
    "The naira will keep falling": r"naira (will|go|go keep|go dey|is going to|would) (keep )?(fall|crash|depreciate|lose|weaken)|naira (has fallen|don fall|keeps falling)",
    "The naira is getting stronger": r"naira (is |dey |has been |don )?(getting stronger|appreciat\w*|gain\w*|stronger|recover\w*|strengthen\w*)",
    "Saving in naira makes you poorer": r"inflation (eats|is eating|will eat|eating)|sav(e|ing) in naira|savings? (lose|losing|lost) (its )?value|lose money (by|every)|making you poorer",
    "Land never loses value": r"land (never|doesn'?t|does not|can'?t|will never) (lose|depreciate|go down)|land appreciates|land is (the )?(best|safest)",
    "Don't trust the banks": r"banks? (are|is) (thieves|thief|scam\w*|evil|corrupt|stealing|wicked)|necessary evil|don'?t (keep|save|put) (your |my )?(money )?in (the )?banks?",
    "Money market funds are the safe bet": r"(mmf|money market)[^.?!]{0,40}(best|safe|safest|stable)",
    "Don't just save: invest": r"don'?t (just )?save|invest (your money|it) instead|make (your )?money work|saving (alone )?is not enough",
    "Leaving Nigeria is the way out": r"japa is the|only way out|leave (this )?country|no future in (this|nigeria)|i (will|go) japa",
}
PROMOTER_EXTRA = r"\[phone\]|whatsapp|\bwa\.me|telegram|\bdm me\b|\binbox me\b|i can help you|check my bio|link in (my )?bio"
SCAM_PROMISE = r"double your money|guaranteed (returns?|profit|income)|daily (returns?|profit|income|pay)|pays? (you )?daily|\b100% (interest|returns?)|invest \d+k? (and )?(get|earn)"
SCAM_WARNING = r"\bscam\w*|ponzi|\bfraud\w*|\bfake\b|beware|don'?t fall for|crash(ed)?|\bcbex\b|\bmmm\b"


def _share(df, mask_by_month):
    return (mask_by_month / df * 100).round(2)


def _hbar(series: pd.Series, title, subtitle, n, name, highlight=1, fmt="{:.1f}%", source=None, height=820, extra=None,
          keys=None):
    s = series.sort_values()
    colors = [GREY if i < len(s) - highlight else ORANGE for i in range(len(s))]
    colors = [NAVY if c == GREY else c for c in colors]
    fig = go.Figure(go.Bar(x=s.values, y=s.index, orientation="h", marker=dict(color=colors, cornerradius=4),
                           text=[fmt.format(v) for v in s.values], textposition="outside", textfont=dict(size=19, color=NAVY),
                           cliponaxis=False))
    if extra:
        extra(fig)
    fig.update_xaxes(showticklabels=False, showgrid=False, showline=False, ticks="", range=[0, s.max() * 1.2])
    fig.update_yaxes(showgrid=False, tickfont=dict(size=20, color=NAVY))
    base_layout(fig, title, subtitle, source or source_line(), n=n, height=height)
    fig.update_layout(showlegend=False, margin=dict(l=360), bargap=0.35)
    fig.update_xaxes(ticks="", showline=False)
    for k in keys or []:
        legend_key(fig, *k)
    if keys:
        show_legend(fig)
    return fig


def worries(p):
    t = p["text"].fillna("")
    p = p[p["month"].isin(MONTHS)]
    t = t.loc[p.index]
    rows = {k: t.str.contains(v, case=False, regex=True) for k, v in WORRIES.items()}
    m = pd.DataFrame(rows).assign(month=p["month"].values)
    overall = (m.drop(columns="month").mean() * 100).round(2)
    by_month = (m.groupby("month").mean() * 100).round(2).T
    ranks = by_month.rank(ascending=False, method="min").astype(int)
    return overall, by_month, ranks, len(p)


def beliefs(p):
    t = p["text"].fillna("")
    hits = pd.DataFrame({k: t.str.contains(v, case=False, regex=True) for k, v in BELIEFS.items()})
    counts = hits.sum().sort_values(ascending=False)
    by_month = hits.assign(month=p["month"].values).groupby("month").sum().T
    return counts, by_month


def doing(p):
    money = p[~p["theme"].isin(["off_topic", "politics"])]
    t = pd.crosstab(money["theme"], money["channel"], normalize="columns").mul(100).round(1)
    t.index = t.index.map(THEME_NAMES)
    t.columns = t.columns.map(CHANNELS)
    n = money["channel"].map(CHANNELS).value_counts()
    off = (p.groupby("channel")["theme"].apply(lambda s: (s == "off_topic").mean() * 100).round(1))
    off.index = off.index.map(CHANNELS)
    return t, n, off


def concentration(p, top_k=3):
    """For each platform's leading money theme: how much of it sits in its 3 busiest
    videos/threads, and which theme leads once those are left out."""
    p = p.assign(root=p["root_id"].fillna(p["post_id"]))
    rows = []
    for ch, name in CHANNELS.items():
        money = p[(p["channel"] == ch) & ~p["theme"].isin(["off_topic", "politics"])]
        lead = money["theme"].value_counts().idxmax()
        x = money[money["theme"] == lead].groupby("root").size().sort_values(ascending=False)
        drop = set(x.index[:top_k])
        rest = money[~money["root"].isin(drop)]
        rs = rest["theme"].value_counts(normalize=True) * 100
        rows.append({"channel": name, "leading_theme": THEME_NAMES[lead],
                     "share": round((money["theme"] == lead).mean() * 100, 1),
                     "roots": len(x), "top3_hold_pct": round(x.iloc[:top_k].sum() / x.sum() * 100, 1),
                     "share_without_top3": round(rs.get(lead, 0), 1),
                     "lead_without_top3": THEME_NAMES[rs.idxmax()], "lead_without_top3_share": round(rs.max(), 1)})
    return pd.DataFrame(rows).set_index("channel")


def chart_doing(t, n, off, conc=None):
    order = ["TikTok", "YouTube", "Reddit"]
    fig = make_subplots(rows=1, cols=3, shared_yaxes=True, horizontal_spacing=0.04,
                        subplot_titles=[f"{c} (n = {n[c]:,})" for c in order])
    themes = t.mean(axis=1).sort_values().index
    for i, c in enumerate(order, start=1):
        v = t.loc[themes, c]
        top = v.idxmax()
        fig.add_trace(go.Bar(x=v.values, y=list(themes), orientation="h",
                             marker=dict(color=[ORANGE if k == top else NAVY for k in themes], cornerradius=4),
                             text=[f"{x:.0f}%" for x in v.values], textposition="outside", cliponaxis=False,
                             textfont=dict(size=18, color=NAVY)), 1, i)
        fig.update_xaxes(range=[0, t.values.max() * 1.25], showticklabels=False, showgrid=False, showline=False,
                         ticks="", row=1, col=i)
    for a in fig.layout.annotations:
        a.font = dict(size=22, color=NAVY)
    lead = {c: t[c].idxmax() for c in order}
    if conc is not None:
        held = [c for c in order if conc.loc[c, "lead_without_top3"] == conc.loc[c, "leading_theme"]]
        fell = [c for c in order if c not in held]
        title = ("; ".join(f"{lead[c]} leads {c}'s money talk" for c in held)
                 + "".join(f"; {c}'s {lead[c].lower()} lead rests on a few videos" for c in fell))
    else:
        title = ", ".join(f"{lead[c].lower()} on {c}" for c in order)
    base_layout(fig, title,
                "Share of money posts by main theme (rule labels; 69% agreement with hand labels). Off-topic and politics left out: "
                + ", ".join(f"{c} {off[c]:.0f}% off-topic" for c in order)
                + "".join(f". Check: without its 3 busiest videos/threads, {c}'s lead becomes {r.lead_without_top3.lower()} ({r.lead_without_top3_share:.0f}%)"
                          for c, r in (conc.iterrows() if conc is not None else []) if r.lead_without_top3 != r.leading_theme),
                source_line(), n=f"n = {int(n.sum()):,} money posts", height=900)
    fig.update_layout(showlegend=False, margin=dict(l=220), bargap=0.3)
    fig.update_xaxes(ticks="", showline=False)
    legend_key(fig, "Largest theme on each platform", ORANGE)
    legend_key(fig, "Other themes", NAVY)
    show_legend(fig)
    fig.update_yaxes(tickfont=dict(size=19, color=NAVY), showgrid=False)
    return fig


def mood(p):
    money = p[p["theme"] != "off_topic"]
    t = pd.crosstab(money["mood"], money["channel"], normalize="columns").mul(100).round(1)
    t.columns = t.columns.map(CHANNELS)
    return t, money["channel"].map(CHANNELS).value_counts()


def chart_mood(t, n):
    order = ["TikTok", "YouTube", "Reddit"]
    moods = ["neutral", "hopeful", "worried", "angry", "resigned", "humour"]
    t = t.reindex(moods).fillna(0)
    fig = make_subplots(rows=1, cols=3, shared_yaxes=True, horizontal_spacing=0.04,
                        subplot_titles=[f"{c} (n = {n[c]:,})" for c in order])
    labels = [m.capitalize() for m in moods][::-1]
    for i, c in enumerate(order, start=1):
        v = t[c].reindex(moods[::-1])
        top = v.drop("neutral").idxmax()
        fig.add_trace(go.Bar(x=v.values, y=labels, orientation="h",
                             marker=dict(color=[ORANGE if k == top else (GREY if k == "neutral" else NAVY) for k in v.index], cornerradius=4),
                             text=[f"{x:.0f}%" for x in v.values], textposition="outside", cliponaxis=False,
                             textfont=dict(size=18, color=NAVY)), 1, i)
        fig.update_xaxes(range=[0, t.values.max() * 1.25], showticklabels=False, showgrid=False, showline=False, ticks="", row=1, col=i)
    for a in fig.layout.annotations:
        a.font = dict(size=22, color=NAVY)
    feel = {c: t[c].drop("neutral").idxmax() for c in order}
    base_layout(fig, "Most money talk has no clear feeling; where it does, " +
                ", ".join(f"{c} leans {feel[c]}" for c in order),
                "Mood of money posts by channel (rule labels; mood agreement with hand labels 77%). Orange: the largest non-neutral mood",
                source_line(), n=f"n = {int(n.sum()):,} money posts", height=820)
    fig.update_layout(showlegend=False, margin=dict(l=170), bargap=0.3)
    fig.update_xaxes(ticks="", showline=False)
    legend_key(fig, "Largest feeling on each platform (other than neutral)", ORANGE)
    legend_key(fig, "Other feelings", NAVY)
    legend_key(fig, "Neutral: no clear feeling", GREY)
    show_legend(fig)
    fig.update_yaxes(tickfont=dict(size=19, color=NAVY), showgrid=False)
    return fig


def advisers(p):
    """Voice shares among money posts, and the promoter share as a range (CLAUDE.md 5.5)."""
    money = p[~p["theme"].isin(["off_topic", "politics"])]
    t = money["text"].fillna("")
    low = money["voice"] == "promoter"
    extra = t.str.contains(PROMOTER_EXTRA, case=False, regex=True) | money["is_duplicate"].astype(bool)
    high = low | extra
    share = money["voice"].value_counts(normalize=True).mul(100).round(1)
    rng = (round(low.mean() * 100, 1), round(high.mean() * 100, 1))
    return share, rng, len(money)


def chart_advisers(share, rng, n):
    order = ["ordinary", "creator", "promoter", "news"]
    s = share.reindex(order).fillna(0)
    names = {"ordinary": "Ordinary people", "creator": "Creators", "promoter": "Promoters", "news": "News"}

    def extra(fig):
        fig.add_trace(go.Bar(x=[rng[1] - rng[0]], base=[rng[0]], y=["Promoters"], orientation="h",
                             marker=dict(color="#F0A65E", cornerradius=4), text=[f"{rng[0]:.1f}–{rng[1]:.1f}% (range)"],
                             textposition="outside", cliponaxis=False, textfont=dict(size=19, color=NAVY)))
        fig.update_layout(barmode="overlay")
    s.index = s.index.map(names)
    fig = _hbar(s, f"Ordinary people do most of the talking; promoters are between {rng[0]:.1f}% and {rng[1]:.1f}%",
                "Who is speaking in money posts (rule labels; voice agreement 88%). Promoter range: low = selling words; "
                "high = also phone numbers, WhatsApp/DM invitations and exactly repeated texts. A guess from patterns, not proof",
                f"n = {n:,} money posts", "", highlight=0, extra=extra, height=760,
                keys=[("Promoters by the rules (low end)", ORANGE), ("Possible promoters (up to the high end)", "#F0A65E"),
                      ("Other voices", NAVY)])
    fig.data[0].marker.color = [ORANGE if y == "Promoters" else NAVY for y in fig.data[0].y]
    fig.data[0].text = ["" if y == "Promoters" else tx for y, tx in zip(fig.data[0].y, fig.data[0].text)]
    return fig


def apps_chart(mentions):
    m = mentions[mentions["stance"].isin(["praise", "complaint", "trust_question", "switching"])]
    top = mentions["app"].value_counts().head(10).index
    t = pd.crosstab(mentions["app"], mentions["stance"]).reindex(top).fillna(0).astype(int)
    for c in ["praise", "complaint", "trust_question", "switching", "mention"]:
        if c not in t:
            t[c] = 0
    t = t.iloc[::-1]
    fig = go.Figure()
    for col, color, label in [("praise", BLUE, "Praise"), ("complaint", ORANGE, "Complaint"),
                              ("trust_question", AQUA, "Trust question")]:
        fig.add_trace(go.Bar(y=t.index, x=t[col], name=label, orientation="h", marker=dict(color=color, cornerradius=4),
                             text=[str(v) if v else "" for v in t[col]], textposition="outside", cliponaxis=False,
                             textfont=dict(size=17, color=NAVY)))
    fig.update_layout(barmode="group", bargap=0.25, bargroupgap=0.08)
    fig.update_xaxes(showticklabels=False, showgrid=False, showline=False, ticks="")
    fig.update_yaxes(showgrid=False, tickfont=dict(size=19, color=NAVY))
    tot = t[["praise", "complaint", "trust_question"]].sum()
    base_layout(fig, f"Few app mentions take a side: {int(tot.sum())} of {len(mentions)} praise, complain or ask whether an app is safe",
                f"Mentions with a clear stance, 10 most-named apps and banks: praise {tot['praise']}, complaints {tot['complaint']}, trust questions {tot['trust_question']}. Users' words, never our verdict on any app. "
                f"Plain mentions left out: {int(t['mention'].sum())}",
                source_line(), n=f"n = {len(mentions):,} app mentions, {len(m):,} with a stance", height=1000)
    fig.update_layout(margin=dict(l=230))
    fig.update_xaxes(ticks="", showline=False)
    return fig, t.iloc[::-1].reset_index()


def engagement(p):
    # TikTok and YouTube only: Reddit counts upvote score, which is not the same as likes
    c = p[p["kind"].isin(["comment", "reply"]) & p["likes"].notna() & p["channel"].isin(["tiktok", "youtube"])]
    g = c.groupby("theme")
    t = pd.DataFrame({"posts": g.size(), "share_of_posts": (g.size() / len(c) * 100).round(1),
                      "share_of_likes": (g["likes"].sum() / c["likes"].sum() * 100).round(1),
                      "median_likes": g["likes"].median()})
    t["likes_per_post_vs_average"] = (t["share_of_likes"] / t["share_of_posts"]).round(2)
    # Robust measure: total likes are swung by single viral comments (one comment holds
    # 71% of politics likes), so the chart uses the share of comments reaching 5 likes.
    t["pct_5plus_likes"] = (g["likes"].apply(lambda x: (x >= 5).mean()) * 100).round(1)
    t["top_comment_share_of_likes"] = (g["likes"].max() / g["likes"].sum() * 100).round(0)
    t.attrs["average_pct_5plus"] = round((c["likes"] >= 5).mean() * 100, 1)
    t.index = t.index.map(THEME_NAMES)
    return t.sort_values("pct_5plus_likes", ascending=False)


def scams(p):
    t = p["text"].fillna("")
    promise = t.str.contains(SCAM_PROMISE, case=False, regex=True)
    warning = t.str.contains(SCAM_WARNING, case=False, regex=True)
    return pd.DataFrame({"posts that promise": promise.groupby(p["channel"]).sum(),
                         "posts that warn": warning.groupby(p["channel"]).sum(),
                         "all posts": p.groupby("channel").size()}).rename(index=CHANNELS)


def main() -> int:
    p = pd.read_parquet(POSTS)
    mentions = pd.read_csv(MENTIONS)

    overall, wb_month, ranks, n = worries(p)
    wb_month.to_csv(OUT / "explore_worries_by_month.csv")
    ranks.to_csv(OUT / "explore_worries_rank_by_month.csv")
    save(_hbar(overall, f"Of the money pressures people name, {overall.idxmax().lower()} come up most, ahead of {overall.drop(overall.idxmax()).idxmax().lower()}",
               "Share of all posts that mention each topic, June to November (keyword measure; a mention is not always a complaint; a post can mention several)",
               f"n = {n:,} posts", "", highlight=1, height=860,
               keys=[("Most mentioned", ORANGE), ("Other money pressures", NAVY)]),
         "p7_04_worries_ranked", overall.rename("share_pct").reset_index().rename(columns={"index": "worry"}))

    counts, b_month = beliefs(p)
    b_month.to_csv(OUT / "explore_beliefs_by_month.csv")
    top = counts[counts == counts.max()].index.tolist()
    save(_hbar(counts.astype(float), f"Beliefs are rarely spelled out: the most repeated appear in only {counts.max()} posts each",
               "Posts that state each belief, in English or Pidgin (keyword and phrase measure; a post can state several)",
               f"n = {len(p):,} posts searched; {int(counts.sum()):,} belief statements", "", highlight=len(top), fmt="{:.0f}",
               height=900, keys=[("Most repeated (number of posts)", ORANGE), ("Other beliefs (number of posts)", NAVY)]), "p7_05_beliefs", counts.rename("posts").reset_index().rename(columns={"index": "belief"}))

    t, nn, off = doing(p)
    t.to_csv(OUT / "explore_themes_by_channel.csv")
    conc = concentration(p)
    conc.to_csv(OUT / "explore_theme_concentration.csv")
    save(chart_doing(t, nn, off, conc), "p7_06_themes_by_channel", t.reset_index().rename(columns={"theme": "theme"}))

    mt, mn = mood(p)
    mt.to_csv(OUT / "explore_mood_by_channel.csv")
    save(chart_mood(mt, mn), "p7_07_mood_by_channel", mt.reset_index())

    share, rng, an = advisers(p)
    pd.DataFrame({"voice_share_pct": share}).assign(promoter_low=rng[0], promoter_high=rng[1]).to_csv(OUT / "explore_voices.csv")
    save(chart_advisers(share, rng, an), "p7_08_who_is_advising",
         share.rename("share_pct").reset_index().assign(promoter_low=rng[0], promoter_high=rng[1]))

    fig, at = apps_chart(mentions)
    save(fig, "p7_09_app_mentions", at)

    e = engagement(p)
    e.to_csv(OUT / "explore_engagement_by_theme.csv")
    ev = e.drop(index="Off-topic")["pct_5plus_likes"]
    avg = e.attrs["average_pct_5plus"]
    def ref(fig):
        fig.add_vline(x=avg, line=dict(color=GREY, width=2, dash="dot"))
    top3 = ev.sort_values(ascending=False).index[:3]
    save(_hbar(ev, f"About a third of comments on {top3[0].lower()}, {top3[1].lower()} and {top3[2].lower()} reach 5+ likes, "
               f"twice the average ({avg:.0f}%); land and investing comments rarely do",
               "Share of comments with 5 or more likes, by theme. TikTok and YouTube only (Reddit counts upvote score, not likes). "
               "Used instead of total likes, which single viral comments swing",
               f"n = {int(e['posts'].sum()):,} comments; smallest themes: " + ", ".join(f"{k} {int(e.loc[k, 'posts'])}" for k in e['posts'].nsmallest(3).index),
               "", highlight=3, height=860, extra=ref,
               keys=[("Most liked themes", ORANGE), ("Other themes", NAVY), (f"All comments ({avg:.0f}%)", GREY, "line", "dot")]),
         "p7_10_likes_by_theme", e.reset_index())
    s = scams(p)
    s.to_csv(OUT / "explore_scams.csv")

    print("WORRIES\n", overall.sort_values(ascending=False).to_string(), "\n\nRANK BY MONTH\n", ranks.to_string())
    print("\nBELIEFS\n", counts.to_string(), "\n\nBY MONTH\n", b_month.to_string())
    print("\nTHEMES BY CHANNEL\n", t.to_string(), "\noff-topic:", off.to_dict())
    print("\nMOOD\n", mt.to_string())
    print("\nVOICE\n", share.to_string(), "\npromoter range", rng)
    print("\nENGAGEMENT\n", e.to_string())
    print("\nSCAMS\n", s.to_string())
    return 0


if __name__ == "__main__":
    sys.exit(main())
