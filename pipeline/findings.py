"""Every headline finding, with its number, its n, where it comes from and how far
it can be trusted.

    python -m pipeline.findings

Reads only the tables the other steps wrote (data/processed, data/economy). Every
number in the sentences is computed here, so nothing is typed by hand.

Strength
- solid: a direct count or a simple keyword measure, or official economy data, with
  n of 300 or more. Does not lean on the rule labels.
- indicative: leans on the rule labels (theme agreement 69%, mood 77%, voice 88%) or
  has a modest n (30 to 299). Fine to report as "about" with the caveat.
- weak: n under 30, or leans on the claim type (30% wrong in the hand check).
  Mention only as a sketch, or leave out.

Writes data/processed/findings_ranked.csv (src/story.py copies it into the findings pack).
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / "data" / "processed"
OUT = [P / "findings_ranked.csv"]   # the public copy goes in exports/findings_pack/ (src/story.py)
ORDER = {"solid": 0, "indicative": 1, "weak": 2}


def strength(n: int, depends: str) -> tuple[str, str]:
    if depends.startswith("official"):
        return "solid", "official CBN/NBS data, not a sample"
    if "concentrated" in depends:
        return "weak", "driven by a few videos or threads"
    if "not comparable" in depends:
        return "weak", "Reddit counts upvote score, TikTok and YouTube count likes: not comparable"
    if "claim type" in depends or n < 30:
        return "weak", "n under 30" if n < 30 else "claim type was wrong for 30% of checked claims"
    if "rule labels" in depends:
        return "indicative", "leans on rule labels (" + depends.split("rule labels")[1].strip(" ()") + ")"
    if n < 300:
        return "indicative", f"modest n ({n})"
    return "solid", "direct count or keyword measure, large n"


def build() -> pd.DataFrame:
    f = []

    def add(key, text, number, n, source, depends):
        s, why = strength(int(n), depends)
        f.append({"id": key, "finding": text, "number": number, "n": int(n), "source": source,
                  "depends_on": depends, "strength": s, "why": why})

    m = pd.read_csv(P / "monthly_talk.csv")
    pk = m.loc[m["dollar_share"].idxmax()]
    from pipeline.compare import DOLLAR, MONTHS
    posts = pd.read_parquet(P / "posts_labelled.parquet", columns=["post_id", "root_id", "month", "text"])
    posts = posts[posts["month"].isin(MONTHS)]
    hit = posts["text"].fillna("").map(lambda t: bool(DOLLAR.search(t)))
    roots = posts.loc[hit].assign(root=lambda d: d["root_id"].fillna(d["post_id"])).groupby(["month", "root"]).size()
    without = {mo: (roots[mo].sum() - roots[mo].max()) / (posts["month"] == mo).sum() * 100 for mo in MONTHS}
    still_top = max(without, key=without.get) == pk["month"]
    lo = m.loc[m["usd_ngn"].idxmin()]
    add("dollar_peak", f"Dollar talk peaked in {pd.Timestamp(pk['month']):%B} ({pk['dollar_share']:.1f}% of posts); "
        f"the official naira was strongest in {pd.Timestamp(lo['month']):%B} (₦{lo['usd_ngn']:,.0f} per dollar). "
        f"Other months: {m['dollar_share'].drop(pk.name).min():.1f}–{m['dollar_share'].drop(pk.name).max():.1f}%. "
        f"Robustness: without its single busiest thread, {pd.Timestamp(pk['month']):%B} is still "
        f"{without[pk['month']]:.1f}% ({'still the highest month' if still_top else 'no longer the highest month'}).",
        pk["dollar_share"], m["posts"].sum(), "monthly_talk.csv", "keyword measure, checked without the busiest thread; official CBN rate")
    add("rate_path", f"The official rate went from ₦{m['usd_ngn'].iloc[0]:,.0f} in June to ₦{lo['usd_ngn']:,.0f} in "
        f"{pd.Timestamp(lo['month']):%B}, then back to ₦{m['usd_ngn'].iloc[-1]:,.0f} in November ({int(m['usd_days'].iloc[-1])} trading days).",
        m["usd_ngn"].iloc[-1], int(m["usd_days"].sum()), "economy_monthly.csv", "official CBN data")

    w = pd.read_csv(P / "explore_worries_by_month.csv", index_col=0)
    wo = w.mean(axis=1).sort_values(ascending=False)
    add("worries_top", f"Of the money pressures people name, the naira and the dollar come up most ({wo.iloc[0]:.1f}% of posts a month on average), "
        f"then {wo.index[1].lower()} ({wo.iloc[1]:.1f}%) and {wo.index[2].lower()} ({wo.iloc[2]:.1f}%). School fees barely appear "
        f"({wo['School fees']:.1f}%).", wo.iloc[0], m["posts"].sum(), "explore_worries_by_month.csv", "keyword measure")

    th = pd.read_csv(P / "explore_themes_by_channel.csv", index_col=0)
    nmoney = pd.read_parquet(P / "posts_labelled.parquet", columns=["theme", "channel"])
    nm = int((~nmoney["theme"].isin(["off_topic", "politics"])).sum())
    cc = pd.read_csv(P / "explore_theme_concentration.csv", index_col=0)
    held = [c for c, r in cc.iterrows() if r["lead_without_top3"] == r["leading_theme"]]
    fell = [c for c, r in cc.iterrows() if r["lead_without_top3"] != r["leading_theme"]]
    add("platform_themes", "Each platform's money talk leans a different way: "
        + "; ".join(f"{r['leading_theme'].lower()} leads {c} ({r['share']:.0f}%, still {r['share_without_top3']:.0f}% without its 3 busiest threads)"
                    for c, r in cc.loc[held].iterrows()) + ".",
        cc.loc[held[0], "share"] if held else 0, nm, "explore_theme_concentration.csv", "rule labels (theme agreement 69%)")
    for c in fell:
        r = cc.loc[c]
        add(f"themes_{c.lower()}", f"{c}'s apparent lead, {r['leading_theme'].lower()} ({r['share']:.0f}%), rests on a few videos: its 3 busiest "
            f"hold {r['top3_hold_pct']:.0f}% of it. Without them {r['lead_without_top3'].lower()} leads ({r['lead_without_top3_share']:.0f}%).",
            r["share"], int(r["roots"]), "explore_theme_concentration.csv", "rule labels (theme agreement 69%); concentrated in a few videos, so not comparable")

    pr = pd.read_csv(P / "platforms_profile.csv", index_col=0)
    add("money_share", f"Most collected posts are not about money: {pr.loc['Posts about money', 'YouTube']:.0f}% of YouTube posts are, "
        f"{pr.loc['Posts about money', 'Reddit']:.0f}% of Reddit's, {pr.loc['Posts about money', 'TikTok']:.0f}% of TikTok's.",
        pr.loc["Posts about money", "YouTube"], len(nmoney), "platforms_profile.csv", "rule labels (money vs not money 78%)")
    add("pidgin", f"Pidgin is rare in written money talk: {pr.loc['Written in Pidgin', 'TikTok']:.0f}% of TikTok posts, "
        f"{pr.loc['Written in Pidgin', 'Reddit']:.0f}% on Reddit, {pr.loc['Written in Pidgin', 'YouTube']:.0f}% on YouTube "
        "(a floor: the language rule misses some Pidgin).", pr.loc["Written in Pidgin", "TikTok"], len(nmoney),
        "platforms_profile.csv", "keyword measure (undercount)")
    add("likes_reddit", f"Reddit comments are the most liked: {pr.loc['Comments with 10+ likes', 'Reddit']:.0f}% have 10 or more likes, "
        f"against {pr.loc['Comments with 10+ likes', 'TikTok']:.0f}% on TikTok and {pr.loc['Comments with 10+ likes', 'YouTube']:.0f}% on YouTube.",
        pr.loc["Comments with 10+ likes", "Reddit"], 2788, "platforms_profile.csv", "direct count, but likes not comparable across platforms")

    e = pd.read_csv(P / "explore_engagement_by_theme.csv", index_col=0)
    avg = None
    allc = pd.read_parquet(P / "posts_labelled.parquet", columns=["kind", "likes", "channel"])
    allc = allc[allc["kind"].isin(["comment", "reply"]) & allc["likes"].notna() & allc["channel"].isin(["tiktok", "youtube"])]
    avg = (allc["likes"] >= 5).mean() * 100
    top = e.drop(index="Off-topic")["pct_5plus_likes"].sort_values(ascending=False)
    add("likes_theme", f"Comments on {top.index[0].lower()}, {top.index[1].lower()} and {top.index[2].lower()} are about twice as likely "
        f"to reach 5+ likes ({top.iloc[2]:.0f}–{top.iloc[0]:.0f}%) as the average comment ({avg:.0f}%); land and investing comments "
        f"least ({e.loc['Land or gold', 'pct_5plus_likes']:.0f}%, {e.loc['Investing', 'pct_5plus_likes']:.0f}%). TikTok and YouTube only. "
        f"Total likes are not used: one comment holds {e.loc['Politics', 'top_comment_share_of_likes']:.0f}% of all politics likes.",
        top.iloc[0], int(e.loc[top.index[:3], "posts"].sum()), "explore_engagement_by_theme.csv",
        "rule labels (theme agreement 69%)")

    v = pd.read_csv(P / "explore_voices.csv", index_col=0)
    add("promoters", f"Promoters make up between {v['promoter_low'].iloc[0]:.1f}% and {v['promoter_high'].iloc[0]:.1f}% of money posts; "
        f"ordinary people {v.loc['ordinary', 'voice_share_pct']:.0f}%, creators {v.loc['creator', 'voice_share_pct']:.0f}%. "
        f"Promoters are most common on TikTok (up to {pr.loc['Possible promoters (high end)', 'TikTok']:.0f}% of its posts).",
        v["promoter_high"].iloc[0], nm, "explore_voices.csv", "rule labels (voice agreement 88%)")

    sc = pd.read_csv(P / "explore_scams.csv", index_col=0)
    add("scam_warnings", f"Scam warnings far outnumber scam promises: {int(sc['posts that warn'].sum())} posts warn "
        f"(ponzi, scam, CBEX), {int(sc['posts that promise'].sum())} make promises.", sc["posts that warn"].sum(),
        int(sc["posts that warn"].sum() + sc["posts that promise"].sum()), "explore_scams.csv", "keyword measure")

    r = pd.read_csv(P / "rates_compared.csv")
    u, a = r[r["group"] == "Users say"]["rate"], r[r["group"] == "Advertised"]["rate"]
    infl = r[r["label"].str.startswith("Headline")]["rate"].iloc[0]
    add("rates_quoted", f"Rates people quote have a median of {u.median():.0f}% a year (middle half {u.quantile(.25):.0f}–{u.quantile(.75):.0f}%), "
        f"against {a.median():.0f}% advertised (5 products) and headline inflation of {infl:.1f}%. "
        f"{(u > infl).mean() * 100:.0f}% of quoted rates are above inflation.", u.median(), len(u), "rates_compared.csv",
        "money claims parser (16% wrong numbers)")
    c = pd.read_csv(P / "money_claims.csv")
    add("claims_rare", f"People quote rates far more than full sums: {int(c['rate_stated'].notna().sum())} of {len(c)} money claims "
        f"state a rate; only {int(c['implied_rate_pa'].notna().sum())} give amount, interest and period together.",
        int(c["implied_rate_pa"].notna().sum()), len(c), "money_claims.csv", "money claims parser (16% wrong numbers)")
    kinds = c["kind"].value_counts()
    add("claims_asking", f"Of {len(c)} money claims, {kinds.get('asking', 0)} are questions ('which fund pays 30%?'), "
        f"{kinds.get('got', 0)} say what someone got.", kinds.get("asking", 0), len(c), "money_claims.csv", "claim type")

    mo = pd.read_csv(P / "explore_mood_by_channel.csv", index_col=0)
    add("mood", f"Most money talk has no clear feeling (neutral: TikTok {mo.loc['neutral', 'TikTok']:.0f}%, YouTube "
        f"{mo.loc['neutral', 'YouTube']:.0f}%, Reddit {mo.loc['neutral', 'Reddit']:.0f}%). Reddit is the angriest "
        f"({mo.loc['angry', 'Reddit']:.0f}% angry).", mo.loc["angry", "Reddit"], 4760, "explore_mood_by_channel.csv",
        "rule labels (mood agreement 77%)")

    b = pd.read_csv(P / "explore_beliefs_by_month.csv", index_col=0).sum(axis=1).sort_values(ascending=False)
    add("beliefs", f"Beliefs are rarely spelled out: the most repeated ('{b.index[0]}', '{b.index[1]}') appear in "
        f"{int(b.iloc[0])} posts each.", int(b.iloc[0]), int(b.sum()), "explore_beliefs_by_month.csv", "keyword measure")

    am = pd.read_csv(P / "app_mentions.csv")
    st = am["stance"].value_counts()
    add("apps", f"Few app mentions take a side: of {len(am)} mentions, {st.get('praise', 0)} praise, {st.get('complaint', 0)} complain, "
        f"{st.get('trust_question', 0)} ask whether an app is safe.", len(am), len(am), "app_mentions.csv", "keyword measure")

    cr = pd.read_csv(P / "platforms_credits.csv", index_col=0)
    add("cost", f"The {int(cr['total'].sum())} credits on the three platforms bought {int(cr['posts_kept'].sum()):,} clean posts: "
        f"{cr.loc['TikTok', 'posts_per_credit']:.0f} per credit on TikTok, {cr.loc['Reddit', 'posts_per_credit']:.0f} on Reddit, "
        f"{cr.loc['YouTube', 'posts_per_credit']:.0f} on YouTube.", cr["total"].sum(), cr["total"].sum(), "platforms_credits.csv",
        "pull log (every call)")

    df = pd.DataFrame(f)
    df["rank"] = df["strength"].map(ORDER)
    return df.sort_values(["rank", "n"], ascending=[True, False]).drop(columns="rank").reset_index(drop=True)


def main() -> int:
    df = build()
    for p in OUT:
        df.to_csv(p, index=False)
    for s in ("solid", "indicative", "weak"):
        print(f"\n== {s.upper()}")
        for r in df[df["strength"] == s].itertuples():
            print(f"- [{r.id}] {r.finding}  (n={r.n:,}; {r.why})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
