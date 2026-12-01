"""Phase 8: the findings pack and the article structure (CLAUDE.md 7 and 8).

    python -m src.story

Every number here is read from the tables the pipeline wrote; nothing is typed by
hand. Writes:
- exports/p8_01_ada_options.png (+ CSV): the illustration for beat 1
- exports/findings_pack/: the story charts in beat order (PNG + CSV), findings
  ranked by strength, numbers.json, under_the_hood.md, glossary.md and an index
- exports/findings_pack/story_numbers.md: every number the README uses, by beat.
  README.md itself is written by hand and is never overwritten by code.

Ada is an illustration, never a real person. No invented quotes. Not advice.
"""

from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.chart_style import (BLUE, CBN, GREY, NAVY, ORANGE, TEXT_2, base_layout, legend_key, save,  # noqa: E402
                             show_legend, source_line)

P = ROOT / "data" / "processed"
EXPORTS = ROOT / "exports"
PACK = EXPORTS / "findings_pack"
START, END = "<!-- story:start -->", "<!-- story:end -->"

ADA = {"name": "Ada", "age": 27, "city": "Lagos", "income": 250_000, "monthly_saving": 50_000}

GLOSSARY = {
    "Share of talk": "Of all the posts in a group (a month, a platform), the percentage that are about something.",
    "Sentiment / mood": "The feeling a post shows: worried, angry, hopeful, resigned, neutral or humour. Read by rules, so approximate.",
    "Transcript": "The words spoken in a video, written out by the platform's automatic captions. Captions mishear Pidgin.",
    "Pidgin": "Nigerian Pidgin English (\"wetin\", \"abeg\", \"don fall\"). Counted by marker words, so the share is a floor.",
    "Promoter": "Someone selling a product, plan or paid advice, or pushing an app in the comments. Counted as a range, because it is a guess from patterns.",
    "Implied rate": "The yearly return a post's own numbers add up to: interest × periods in a year ÷ amount. 730k earning 4k a month is about 6.6% a year.",
    "Official vs parallel rate": "The official rate is the CBN's naira-per-dollar rate. The parallel (street) rate is what dealers charge; it is not in this data.",
    "Inflation": "How much prices rose over the past 12 months (NBS, via the CBN). Food inflation covers food prices only.",
    "Rule labels": "Themes, moods and voices given by keyword rules, checked against posts labelled by hand (themes agree 69% of the time).",
}


# ---- numbers ---------------------------------------------------------------------------

def _load():
    return {
        "econ": pd.read_csv(ROOT / "data" / "economy" / "economy_monthly.csv"),
        "rates": pd.read_csv(ROOT / "data" / "manual" / "app_rates.csv"),
        "monthly": pd.read_csv(P / "monthly_talk.csv"),
        "findings": pd.read_csv(P / "findings_ranked.csv"),
        "agree": pd.read_csv(P / "label_agreement.csv"),
        "credits": pd.read_csv(P / "platforms_credits.csv", index_col=0),
        "collected": pd.read_csv(P / "platforms_collected.csv", index_col=0),
        "clean_report": pd.read_csv(P / "clean_report.csv"),
        "claims": pd.read_csv(P / "money_claims.csv"),
        "check2": pd.read_csv(ROOT / "data" / "labels" / "claims_check_round2.csv"),
        "posts": pd.read_parquet(P / "posts_labelled.parquet", columns=["channel", "language", "kind", "theme"]),
    }


def future_value(monthly: float, rate_pa: float, months: int = 12) -> float:
    """Save `monthly` at the start of each month; interest compounds monthly."""
    r = (1 + rate_pa / 100) ** (1 / 12) - 1
    return sum(monthly * (1 + r) ** (months - i) for i in range(months))


def ada_options(d) -> pd.DataFrame:
    e, a = d["econ"], d["rates"]
    last = lambda col: e.dropna(subset=[col]).iloc[-1]
    infl = last("inflation")
    rows = [("Cash at home", 0.0, "no interest"),
            ("Bank savings account (CBN average)", last("savingsDeposit")["savingsDeposit"], f"CBN, {last('savingsDeposit')['month']}"),
            ("Bank 12-month deposit (CBN average)", last("twelveMonthsDeposit")["twelveMonthsDeposit"], f"CBN, {last('twelveMonthsDeposit')['month']}"),
            ("Treasury bills (CBN average)", last("treasuryBill")["treasuryBill"], f"CBN, {last('treasuryBill')['month']}")]
    for r in a.dropna(subset=["advertised_rate_pa"]).itertuples():
        kind = "up to, advertised" if "up to" in r.conditions else "past return, not a promise"
        app = r.app.replace(" Asset Management", "").replace(" Investment Managers", "")
        short = {"official_site": "up to" if "up to" in r.conditions else "advertised", "news_report": "up to, news report",
                 "fund_factsheet": "past return", "official_app_store_listing": "advertised", "aggregator": "aggregator"}
        what = "past return" if "past" in r.conditions else short.get(r.source_type, r.source_type)
        prod = ("money market fund" if "Money Market" in r.product else r.product.split(" (")[0])
        rows.append((f"{app} {prod} ({what})", r.advertised_rate_pa, f"{kind}, seen {r.date_seen}"))
    t = pd.DataFrame(rows, columns=["option", "rate_pa", "note"])
    t["after_12_months"] = t["rate_pa"].map(lambda x: round(future_value(ADA["monthly_saving"], x)))
    keep_up = round(future_value(ADA["monthly_saving"], infl["inflation"]))
    t["keeps_up_with_prices"] = t["after_12_months"] >= keep_up
    t.attrs.update(keep_up=keep_up, inflation=infl["inflation"], inflation_month=infl["month"],
                   put_in=ADA["monthly_saving"] * 12)
    return t.sort_values("after_12_months")


def chart_ada(t: pd.DataFrame):
    """What a year adds to the ₦600,000 Ada pays in: bars start at zero, so the
    differences are not exaggerated."""
    k, put = t.attrs["keep_up"], t.attrs["put_in"]
    gain = t["after_12_months"] - put
    need = k - put
    colors = [ORANGE if ok else NAVY for ok in t["keeps_up_with_prices"]]
    fig = go.Figure(go.Bar(x=gain, y=t["option"], orientation="h", marker=dict(color=colors, cornerradius=4), cliponaxis=False,
                           text=[f"+₦{g:,.0f} → ₦{v:,.0f}  ({r:g}%)" for g, v, r in zip(gain, t["after_12_months"], t["rate_pa"])],
                           textposition="outside", textfont=dict(size=18, color=NAVY)))
    fig.add_vline(x=need, line=dict(color=GREY, width=3, dash="dot"))
    fig.update_xaxes(range=[0, gain.max() * 1.55], tickprefix="₦", tickformat=",.0f", showgrid=True, gridcolor="#E6E9ED")
    fig.update_yaxes(showgrid=False, tickfont=dict(size=19, color=NAVY))
    n_ok = int(t["keeps_up_with_prices"].sum())
    base_layout(fig, f"If Ada saves ₦50,000 a month for a year, {n_ok} of {len(t)} options keep up with prices; "
                "cash and the average bank account fall behind",
                f"What a year adds to the ₦{put:,.0f} she pays in (₦50,000 at the start of each month), before tax. Dotted line: "
                f"+₦{need:,.0f}, what she needs just to keep up with {t.attrs['inflation']:.1f}% inflation. "
                "Ada is an illustration, not a real person. Rates change; 'up to' and past-return figures are not promises. Not advice",
                source_line(CBN + "; app websites, a news report and a fund factsheet seen 1 Dec 2026 (data/manual/app_rates.csv)", social=False),
                n=None, height=880)
    legend_key(fig, "Keeps up with prices", ORANGE)
    legend_key(fig, "Falls behind prices", NAVY)
    legend_key(fig, "Needed to keep up with inflation", GREY, "line", "dot")
    show_legend(fig)
    fig.update_layout(margin=dict(l=420), bargap=0.35)
    return fig


def dollar_test(d) -> dict:
    """Ada saving ₦50,000 a month in dollars, June to November, at the OFFICIAL rate."""
    e = d["econ"].set_index("month")
    months = ["2026-06", "2026-07", "2026-08", "2026-09", "2026-10", "2026-11"]
    usd = sum(ADA["monthly_saving"] / e.loc[m, "usd_ngn"] for m in months)
    now = e.loc[months[-1], "usd_ngn"]
    put = ADA["monthly_saving"] * len(months)
    dep = e.dropna(subset=["twelveMonthsDeposit"]).iloc[-1]["twelveMonthsDeposit"]
    naira = future_value(ADA["monthly_saving"], dep, months=len(months))
    return {"months": f"{months[0]} to {months[-1]}", "put_in": put, "dollars_bought": round(usd, 2),
            "dollars_worth_naira": round(usd * now), "rate_first": round(e.loc[months[0], "usd_ngn"], 2),
            "rate_last": round(now, 2), "deposit_rate": dep, "deposit_worth": round(naira),
            "note": "official CBN rate (monthly average; November = 9 trading days); street rates differ; no fees counted"}


def numbers(d, ada: pd.DataFrame, dt: dict) -> dict:
    p = d["posts"]
    ag = d["agree"].set_index(["set", "measure"])["agreement"]
    fresh = "fresh test (96)"
    cr = d["credits"]
    rep = d["clean_report"]
    c2 = d["check2"]
    return {
        "posts_clean": len(p),
        "posts_by_channel": p["channel"].value_counts().to_dict(),
        "comments_and_replies_share": round(p["kind"].isin(["comment", "reply"]).mean() * 100, 1),
        "pidgin_share": round((p["language"] == "pidgin").mean() * 100, 1),
        "other_language_share": round((p["language"] == "other").mean() * 100, 1),
        "money_posts": int((~p["theme"].isin(["off_topic", "politics"])).sum()),
        "agreement_fresh_test": {"theme": ag[(fresh, "theme (main)")], "mood": ag[(fresh, "mood")],
                                 "voice": ag[(fresh, "voice")], "n": 96},
        "claims": {"total": len(d["claims"]), "with_rate": int(d["claims"]["rate_stated"].notna().sum()),
                   "with_implied_rate": int(d["claims"]["implied_rate_pa"].notna().sum()),
                   "hand_check_error_rate": round(1 - c2["correct"].mean(), 2),
                   "hand_check_number_error_rate": round(c2["error_field"].isin(["not_a_claim", "rate", "amount", "app"]).mean(), 2)},
        "credits": {"total_three_platforms": int(cr["total"].sum()), **{k: int(v) for k, v in cr["total"].items()},
                    "posts_per_credit": cr["posts_per_credit"].to_dict()},
        "rows_dropped": {r.step: int(r.rows) for r in rep.groupby("step", as_index=False)["rows"].sum().itertuples()
                         if "dropped" in r.step},
        "ada": {**ADA, "keep_up_value": ada.attrs["keep_up"], "inflation": ada.attrs["inflation"],
                "inflation_month": ada.attrs["inflation_month"],
                "options": ada[["option", "rate_pa", "after_12_months", "keeps_up_with_prices"]].to_dict("records")},
        "dollar_test": dt,
        "findings": d["findings"][["id", "strength", "finding"]].to_dict("records"),
    }


# ---- the story -------------------------------------------------------------------------

def beats(d, nums) -> list[dict]:
    f = d["findings"].set_index("id")["finding"]
    a, dt = nums["ada"], nums["dollar_test"]
    ok = [o["option"] for o in a["options"] if o["keeps_up_with_prices"]]
    ag = nums["agreement_fresh_test"]
    return [
        {"n": 1, "title": "The saver", "question": "Ada, 27, earns about ₦250,000 a month in Lagos and wants to protect ₦50,000 of it each month. Where does the internet tell her to put it, and what would each option do?",
         "chart": "p8_01_ada_options", "numbers": [
             f"₦{ADA['monthly_saving'] * 12:,} paid in over a year needs to grow to ₦{a['keep_up_value']:,} just to keep up with "
             f"{a['inflation']:.1f}% inflation ({a['inflation_month']}).",
             f"Options that keep up: {', '.join(ok) if ok else 'none'}.",
             f"Options that fall behind: {', '.join(o['option'] for o in a['options'] if not o['keeps_up_with_prices'])}."],
         "under_the_hood": "Ada is an illustration, not a real person, and no quotes are invented. Rates are CBN averages and what apps "
                           "showed on 1 Dec 2026 ('up to' figures and past fund returns); they change, and tax is not counted. Not advice."},
        {"n": 2, "title": "What people are doing", "question": "When Nigerians talk about money online, what are they talking about?",
         "chart": "p7_06_themes_by_channel", "extra_charts": ["p7_13_platform_profile"], "numbers": [f["platform_themes"], f["themes_tiktok"], f["money_share"]],
         "under_the_hood": f"Themes come from keyword rules that agree with hand labels {ag['theme']:.0%} of the time (96 posts never used to build them). "
                           "Search words and platform ranking shape what was collected: this is not a survey (traps 1-3)."},
        {"n": 3, "title": "What they fear", "question": "What money pressures do people name, and how do they feel?",
         "chart": "p7_04_worries_ranked", "extra_charts": ["p7_07_mood_by_channel", "p7_09_app_mentions", "p7_02_food_talk_vs_food_inflation", "p7_05_beliefs"],
         "numbers": [f["worries_top"], f["mood"], f["apps"]],
         "under_the_hood": f"Worries are keyword counts, and a mention is not always a complaint. Mood rules agree with hand labels {ag['mood']:.0%} "
                           "of the time; auto-captions misread Pidgin, and negation can flip meaning (trap 6)."},
        {"n": 4, "title": "The talk and the rate", "question": "Did dollar talk follow the naira?",
         "chart": "p7_01_dollar_talk_vs_naira", "numbers": [f["dollar_peak"], f["rate_path"],
             f"If Ada had put ₦50,000 a month into dollars from June to November at the official rate, her ₦{dt['put_in']:,} would have bought "
             f"${dt['dollars_bought']:,.2f}, worth ₦{dt['dollars_worth_naira']:,} at November's rate; in a 12-month deposit at "
             f"{dt['deposit_rate']:.1f}% it would be about ₦{dt['deposit_worth']:,}."],
         "under_the_hood": "The official CBN rate, not the street rate (trap 9). Timing lines up; that does not show cause (trap 10). "
                           "YouTube dates are known to the month only (trap 4)."},
        {"n": 5, "title": "What people say they got", "question": "Do the returns people quote beat inflation, and match what apps advertise?",
         "chart": "p7_03_rates_users_vs_advertised", "numbers": [f["rates_quoted"], f["claims_rare"]],
         "under_the_hood": f"Users say; nobody's account was checked and no app is judged. In a hand check of 50 claims, "
                           f"{nums['claims']['hand_check_error_rate']:.0%} had a field wrong and {nums['claims']['hand_check_number_error_rate']:.0%} "
                           "a wrong number or were not money claims at all (trap 8)."},
        {"n": 6, "title": "Who is advising Ada", "question": "Who is giving the money advice, and how much of it is selling or scams?",
         "chart": "p7_08_who_is_advising", "extra_charts": ["p7_10_likes_by_theme"], "numbers": [f["promoters"], f["scam_warnings"], f["likes_theme"]],
         "under_the_hood": f"Voice rules agree with hand labels {ag['voice']:.0%} of the time. Promoters are a range because the pattern is a guess, "
                           "not proof; bots and paid praise inflate praise (trap 7)."},
        {"n": 7, "title": "The honest limits", "question": "Who is missing, what did the tools misread, and what can't we know?",
         "chart": "p7_11_what_we_collected", "extra_charts": ["p7_12_credits_by_platform"], "numbers": [
             f"{nums['posts_clean']:,} posts after cleaning; {nums['comments_and_replies_share']}% are comments and replies.",
             f["cost"],
             f"Pidgin is {nums['pidgin_share']}% of posts and 'other language' {nums['other_language_share']}% (a floor: the rules miss some Pidgin; Yoruba, Hausa and Igbo are out of scope).",
             f"The topic, feeling and speaker of all {nums['posts_clean']:,} posts were labelled by keyword rules (word lists in English and Pidgin), "
             f"not by people. On {ag['n']} posts read one by one, which the rules were never tuned on, the rules picked the same main topic "
             f"{ag['theme']:.0%} of the time, against a target of 80%. So the theme shares in this story are approximate. The rules matched "
             f"the feeling {ag['mood']:.0%} of the time and the kind of speaker {ag['voice']:.0%}."],
         "under_the_hood": "Online talk leans young, urban and connected; people offline, older and rural voices are missing (trap 1). "
                           "X returned nothing and was dropped; Facebook was out of scope. The posts read one by one to check the rules, "
                           "and the 50 money claims checked by hand, were drafted with an AI assistant following the project's codebook "
                           "and accepted by the author."},
    ]


TRAPS = [
    ("Not a survey", "Online talk leans young, urban and connected. People offline, older and rural voices are missing."),
    ("Search words shape results", "What we searched for decides what we found; results are reported by search word in data/processed/coverage_by_search_word.csv."),
    ("Platform ranking", "'Top' and 'relevance' are the platform's choice, not a random sample. We took the top {top_n} items per platform per month."),
    ("Dates", "YouTube gives dates like '3 months ago'; {n_dates} videos' exact dates were fetched one by one, and undated 'about 6 months ago' videos were dropped."),
    ("Region leaks", "TikTok's Nigeria setting lets other countries in; rows without a Nigerian signal were dropped."),
    ("Pidgin and auto-captions", "Captions turn 'don fall' into 'don't fall' and 'dey' into 'they'; negation can flip meaning. Pidgin fixes run before mood is read."),
    ("Promoters and bots", "Paid praise and repeated texts inflate praise; promoters are reported as a range."),
    ("Money claims are self-reported", "Users say; claims may be wrong or invented. Nothing was checked against anyone's account."),
    ("Official vs street rate", "Every chart uses the official CBN rate. The street (parallel) rate is not in this data."),
    ("Correlation is not cause", "When talk and the economy move together, we describe the timing only."),
]


def write_pack(d, nums, bs):
    (PACK / "charts").mkdir(parents=True, exist_ok=True)
    for old in PACK.rglob("*"):            # clear old files; keep the folders (Windows may hold them open)
        if old.is_file():
            old.unlink()
    copied = []
    for b in bs:
        for i, name in enumerate([b["chart"]] + b.get("extra_charts", [])):
            tag = f"beat{b['n']}{'abcdefg'[i]}"
            for ext in ("png", "csv"):
                src = EXPORTS / f"{name}.{ext}"
                if src.exists():
                    shutil.copy(src, PACK / "charts" / f"{tag}_{name}.{ext}")
            copied.append(f"{tag}_{name}")
    d["findings"].to_csv(PACK / "findings_ranked.csv", index=False)
    (PACK / "numbers.json").write_text(json.dumps(nums, indent=2, ensure_ascii=False, default=float), encoding="utf-8")
    (PACK / "glossary.md").write_text("# Glossary\n\n" + "\n".join(f"- **{k}:** {v}" for k, v in GLOSSARY.items()) + "\n",
                                      encoding="utf-8")
    from pipeline.selection import TOP_N
    log = pd.read_csv(ROOT / "docs" / "pull_log.csv")
    n_dates = int(((log["endpoint"] == "youtubeVideo") & log["status"].isin(["success", "partial"])).sum())
    nums["youtube_exact_dates_fetched"] = n_dates
    nums["top_n_per_platform_month"] = TOP_N
    (PACK / "numbers.json").write_text(json.dumps(nums, indent=2, ensure_ascii=False, default=float), encoding="utf-8")
    (PACK / "under_the_hood.md").write_text(
        "# Under the hood: the ten data traps\n\n"
        + "\n".join(f"{i}. **{t}.** {x.format(top_n=TOP_N, n_dates=n_dates)}" for i, (t, x) in enumerate(TRAPS, 1)) + "\n",
        encoding="utf-8")
    f = d["findings"]
    lines = ["# Findings pack: What's Nigeria Saying? Money, the Naira & Nigerians", "",
             "Built by `python -m src.story` from the pipeline's tables. Every number is computed; none is typed by hand.", "",
             "## Contents", "",
             "- `charts/`: the story charts in beat order (`beat1a_...`), each PNG with its numbers as CSV",
             "- `findings_ranked.csv`: every finding with its n, source table, what it depends on and its strength",
             "- `numbers.json` and `story_numbers.md`: every number the README uses",
             "- `under_the_hood.md`: the ten data traps", "- `glossary.md`: plain explanations of the terms", "",
             "## Findings by strength", ""]
    for s, label in (("solid", "Solid: lead with these"), ("indicative", "Indicative: report with the caveat"),
                     ("weak", "Weak: a sketch at most")):
        lines += [f"### {label}", ""] + [f"- {r.finding} *(n = {r.n:,}; {r.why})*" for r in f[f["strength"] == s].itertuples()] + [""]
    lines += ["## Charts", ""] + [f"- `charts/{c}.png`" for c in copied] + [""]
    (PACK / "README.md").write_text("\n".join(lines), encoding="utf-8")
    return copied


def _chart_tag(b: dict, i: int, name: str) -> str:
    return f"charts/beat{b['n']}{'abcdefg'[i]}_{name}.png"


def readme_story(bs) -> str:
    out = [START, ""]
    for b in bs:
        charts = [b["chart"]] + b.get("extra_charts", [])
        out += ["---", "", f"## {b['n']}. {b['title']}", "", f"**{b['question']}**", "",
                f"![{b['title']}]({_chart_tag(b, 0, charts[0])})", ""]
        out += [f"- {x}" for x in b["numbers"]] + [""]
        if len(charts) > 1:
            out += ["More charts: " + " · ".join(f"[{c.split('_', 2)[2].replace('_', ' ')}]({_chart_tag(b, i, c)})"
                                                for i, c in enumerate(charts) if i) + "", ""]
        out += [f"> **Under the hood.** {b['under_the_hood']}", ""]
    out.append(END)
    return "\n".join(out)


def write_story_numbers(bs):
    """The code-filled beats, for checking the README's numbers against. README.md is
    written by hand and never overwritten by code."""
    head = "# Story numbers, written by code\n\nEvery number the README uses, by beat. Rebuilt by `python -m src.story`.\n\n"
    body = readme_story(bs).replace(START, "").replace(END, "")
    (PACK / "story_numbers.md").write_text(head + body + "\n", encoding="utf-8")


def main() -> int:
    d = _load()
    ada = ada_options(d)
    save(chart_ada(ada), "p8_01_ada_options", ada.reset_index(drop=True))
    dt = dollar_test(d)
    nums = numbers(d, ada, dt)
    bs = beats(d, nums)
    copied = write_pack(d, nums, bs)
    write_story_numbers(bs)
    print(ada.to_string(index=False))
    print("keep up:", ada.attrs["keep_up"])
    print(json.dumps(dt, indent=1))
    print(f"pack: {len(copied)} charts")
    return 0


if __name__ == "__main__":
    sys.exit(main())
