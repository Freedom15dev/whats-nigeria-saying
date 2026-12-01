"""Phase 6: money claims and app mentions (CLAUDE.md 6).

    python -m pipeline.claims

Reads data/processed/posts_labelled.parquet (comments, replies and Reddit threads:
what people say, not creators' titles). Makes no API calls.

Writes
- data/processed/money_claims.csv: one row per claim, keyed by post_id (local only).
  Columns from the brief, plus channel and n_rates. implied_rate_pa only when an
  amount, an interest and a period are all stated. THESE ARE CLAIMS, NOT FACTS: "users say".
- data/processed/money_claims_public.csv: the same claims without post_id (public).
- data/processed/app_mentions.csv: one row per post per app, with a stance
  (praise, complaint, switching, trust_question, mention). Local only.
- data/processed/app_mentions_monthly.csv: counts by app, month and stance (public).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
POSTS = ROOT / "data" / "processed" / "posts_labelled.parquet"
APPS = ROOT / "config" / "apps.yaml"
CLAIMS = ROOT / "data" / "processed" / "money_claims.csv"
CLAIMS_PUBLIC = ROOT / "data" / "processed" / "money_claims_public.csv"   # no post_id: the public version
MENTIONS = ROOT / "data" / "processed" / "app_mentions.csv"
MENTIONS_MONTHLY = ROOT / "data" / "processed" / "app_mentions_monthly.csv"

USER_KINDS = {"comment", "reply", "thread"}
CLAIM_COLUMNS = ["post_id", "channel", "app_or_bank", "product", "amount_naira", "interest_naira", "period",
                 "rate_stated", "n_rates", "implied_rate_pa", "kind", "month", "confidence"]

# ---- parsing amounts, rates and periods ----------------------------------------------

AMOUNT = re.compile(
    r"(?P<cur>₦|#(?=\d)|\bngn\s?|(?<![a-z])n(?=\d)|\$|\busd\s?)?"
    r"(?P<num>\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)"
    r"\s?(?P<mult>k\b|m\b|mil\b|million\b|mill\b|b\b|bn\b|billion\b|thousand\b)?"
    r"(?P<after>\s?(?:naira|ngn)\b|\s?(?:usd|dollars?)\b|\s?%|\s?percent\b|\s?per ?cent\b)?",
    re.I)
MULT = {"k": 1e3, "thousand": 1e3, "m": 1e6, "mil": 1e6, "mill": 1e6, "million": 1e6,
        "b": 1e9, "bn": 1e9, "billion": 1e9}
RATE = re.compile(r"(\d+(?:\.\d+)?)\s?(?:%|percent\b|per ?cent\b)", re.I)
AGE = re.compile(r"^\s*\d{2}\s?[mf]\b|\b\d{2}\s?[mf]\s*(,|\.|\||/|in\b|from\b)|\b(i'?m|i am)\s*\d{2}\s?[mf]\b", re.I)
# A percentage is a rate only near words about returns, and not next to tax, fees,
# inflation or pay rises ("attacks dropped 73%" is not a rate).
RATE_CONTEXT = re.compile(r"interest|returns?|yield|annum|p\.?a\b|roi\b|\bfunds?\b|sav(e|ing|ings)|invest|t-?bills?|"
                          r"treasury|fixed|deposit|offers?|pays?|gives?|\bearn|\brate\b|mmf|money market|lock", re.I)
RATE_NOT = re.compile(r"\btax|\bfees?\b|inflation|\braise\b|discount|\boff\b|charge|commission|\bvat\b", re.I)

PERIOD = [("day", r"daily|a day|per day|every day|each day|/day|a dey"),
          ("week", r"weekly|a week|per week|every week|/week"),
          ("month", r"monthly|a month|per month|every month|each month|/month|/mo\b|p\.?m\b|a mont"),
          ("year", r"yearly|a year|per year|every year|annually|per annum|p\.?a\b|/yr|/year|per anum")]
PERIOD_RX = [(name, re.compile(rf"(?:{p})", re.I)) for name, p in PERIOD]
PER_YEAR = {"day": 365, "week": 52, "month": 12, "year": 1}

INTEREST_WORD = re.compile(r"interest|\bearn\w*|returns?|profit|yield|dividend|\bgain\w*|getting|\bgives?\b|\bgave\b|"
                           r"paid me|\bpays\b|paying|credited|accru\w*|\bget\b|\bgot\b|collect\w*|receiv\w*|\broi\b", re.I)
PRINCIPAL_WORD = re.compile(r"\bput\b|putting|invest\w*|\bsav(e|es|ed|ing)\b|\block\w*|deposit\w*|\bkeep\b|\bkept\b|"
                            r"capital|\bwith\b|\bon\b|\bof\b|\bin\b|\binto\b|\bfor\b", re.I)
SALARY = re.compile(r"salary|income|\bwage|i make|\bjob\b|allowance|net ?worth|rent\b|spend\w*", re.I)
# A post is a returns claim only with words about returns, a savings/investment
# product or a named app (plain 'save' or 'invest' is not enough).
CONTEXT = re.compile(r"interest|returns?|yield|profit|dividend|per annum|p\.a\b|money market|\bmm+fs?\b|t-?bills?|"
                     r"treasury|fixed deposit|fixed savings|mutual fund|equity fund|\bfunds?\b|savings? (app|plan|account)|"
                     r"\block(ed)?\b|\bvault\b|\broi\b", re.I)
QUESTION = re.compile(r"\?|^\s*(how much|which|what|can i|should i|pls|please|abeg)\b|"
                      r"\b(what if|if i|if you|if u|i think i can|let'?s say|let say|say i|suppose)\b", re.I)
GOT_WORD = re.compile(r"\b(i|i'?m|im|i've|my)\b.{0,40}\b(got|get|getting|receiv\w*|earn\w*|made|make|credited|"
                      r"use|using|save|saved|saving|invest\w*|put|have|locked|collect\w*)\b", re.I)
PROMISE_WORD = re.compile(r"\boffers?\b|up to|\bpays?\b|\bgives?\b|promis\w*|guarantee\w*|\bis \d|\bat \d|advert\w*|"
                          r"they (say|said|claim)", re.I)
COMPLAINT = re.compile(r"reduc\w*|\bcut\b|dropped|slash\w*|can'?t withdraw|cannot withdraw|unable to withdraw|"
                       r"\bdelay\w*|\bscam\w*|took my|deduct\w*|lowest|worst|disappoint\w*|not paying|"
                       r"stopped paying|refund|stuck|frozen|\bcharges?\b|\btax\w*|ration\w*|"
                       r"\bfake\b|\blie\b|\bpoor\b", re.I)
FIRST_PERSON = re.compile(r"\b(i|i'm|im|i've|ive|my|me|mine)\b", re.I)


@dataclass
class Amount:
    value: float
    start: int
    end: int


@lru_cache(maxsize=1)
def apps_config():
    cfg = yaml.safe_load(APPS.read_text(encoding="utf-8"))
    apps = {name: [re.compile(p, re.I) for p in pats] for name, pats in cfg["apps"].items()}
    products = {name: [re.compile(p, re.I) for p in pats] for name, pats in cfg["products"].items()}
    return apps, products


def find_apps(text: str) -> list[str]:
    apps, _ = apps_config()
    return [name for name, pats in apps.items() if any(p.search(text) for p in pats)]


def find_product(text: str) -> str:
    _, products = apps_config()
    for name, pats in products.items():
        if any(p.search(text) for p in pats):
            return name
    return ""


def parse_amount(text: str) -> float | None:
    """'730k' -> 730000, '₦4,000' -> 4000, '1.5m' -> 1500000. None if not a naira amount."""
    found = amounts(text)
    return found[0].value if found else None


def amounts(text: str) -> list[Amount]:
    """Naira amounts in the text. A bare number counts only with ₦/N, k/m/b or 'naira'
    after it. Dollar amounts, rates and ages ('25M in Lagos') are left out."""
    t = str(text or "")
    ages = {m.start() for m in AGE.finditer(t)}
    out = []
    for m in AMOUNT.finditer(t):
        cur = (m.group("cur") or "").strip().lower()
        after = (m.group("after") or "").strip().lower()
        mult = (m.group("mult") or "").lower()
        if cur in ("$", "usd") or after.startswith(("usd", "dollar", "%", "percent", "per")):
            continue
        naira = cur in ("₦", "ngn", "n") or after in ("naira", "ngn")
        if not (naira or mult):
            continue
        start = m.start()
        if not naira and mult in ("m", "b") and any(abs(start - a) <= 2 for a in ages):
            continue                                       # '25M in Lagos' is an age
        try:
            v = float(m.group("num").replace(",", "")) * MULT.get(mult, 1)
        except ValueError:
            continue
        if v < 50:                                        # '1k' fine, '5 naira' fine, '2' alone no
            if not naira:
                continue
        out.append(Amount(v, start, m.end()))
    return out


def period_after(text: str, pos: int, window: int = 25) -> str:
    seg = text[pos:pos + window]
    best = None
    for name, rx in PERIOD_RX:
        m = rx.search(seg)
        if m and (best is None or m.start() < best[1]):
            best = (name, m.start())
    return best[0] if best else ""


def rates(text: str) -> list[float]:
    """Percentages that read as returns: near a returns word, not next to tax/fees/
    inflation, and at most 100."""
    t, out = str(text or ""), []
    for m in RATE.finditer(t):
        near = t[max(0, m.start() - 40):m.end() + 40]
        tight = t[max(0, m.start() - 15):m.end() + 8]
        v = float(m.group(1))
        if v <= 100 and (RATE_CONTEXT.search(near) or find_apps(near) or re.search(r"up to\s*$", t[:m.start()], re.I)) \
                and not RATE_NOT.search(tight):
            out.append(v)
    return out


def claim_kind(text: str) -> str:
    """asking, complaint, got, was_promised; 'other' for advice and statements that
    are none of these (the brief's four kinds, plus one so nothing is forced)."""
    t = str(text or "")
    if QUESTION.search(t):
        return "asking"
    if COMPLAINT.search(t):
        return "complaint"
    if GOT_WORD.search(t):
        return "got"
    if PROMISE_WORD.search(t):
        return "was_promised"
    return "other"


def parse_claim(text: str) -> dict | None:
    """Pull one claim out of a post, or None.

    - interest: an amount with an interest word in the 25 characters before it
      ('getting 4k', 'interest of ₦4,000') or right after it, never in a salary
      context; its period is the period word just after it ('4k a month').
    - principal: the largest other amount with a saving/investing word just before it
      ('put 730k', 'invest 1m', '730k in piggyvest'), bigger than the interest.
    - implied_rate_pa only when principal, interest and period are all there.
    """
    t = str(text or "")
    am, rs = amounts(t), rates(t)
    if not (am or rs):
        return None
    interest = period = None
    for a in am:
        before = t[max(0, a.start - 25):a.start]
        after = t[a.end:a.end + 20]
        if (INTEREST_WORD.search(before) or re.match(r"\s*(interest|returns?|profit)", after, re.I)) \
                and not SALARY.search(before):
            interest, period = a, period_after(t, a.end, 30)
            break
    cands = [a for a in am if a is not interest
             and (PRINCIPAL_WORD.search(t[max(0, a.start - 20):a.start]) or re.match(r"\s*(in|into|on)\b", t[a.end:a.end + 6], re.I))
             and not SALARY.search(t[max(0, a.start - 25):a.start])]
    principal = max(cands, key=lambda a: a.value) if cands else None
    if interest and principal and interest.value >= principal.value:
        interest = period = None                         # 'make 400k, save 70k' is income, not interest
    implied = None
    if principal and interest and period:
        implied = round(interest.value * PER_YEAR[period] / principal.value * 100, 2)
    apps = find_apps(t)
    if not (CONTEXT.search(t) or apps or (interest and principal)):
        return None                                      # not about returns, a product or an app
    if not (rs or interest or apps or find_product(t)):
        return None                                      # an amount with no returns, product or app
    conf = "high" if implied is not None else ("medium" if (rs or (principal and (apps or find_product(t)))) else "low")
    if implied is not None and implied > 200:
        conf = "low"                                       # implausible: probably misread
    return {
        "app_or_bank": "; ".join(apps),
        "product": find_product(t),
        "amount_naira": principal.value if principal else None,
        "interest_naira": interest.value if interest else None,
        "period": period or "",
        "rate_stated": rs[0] if rs else None,
        "n_rates": len(rs),
        "implied_rate_pa": implied,
        "kind": claim_kind(t),
        "confidence": conf,
    }


def implied_rate(amount: float, interest: float, period: str) -> float:
    return round(interest * PER_YEAR[period] / amount * 100, 2)


# ---- app mentions -------------------------------------------------------------------

STANCE = [
    ("trust_question", re.compile(r"is (it|this|they|my money) (safe|legit|real|reliable)|\blegit\b|\bndic\b|\bbvn\b|"
                                  r"insured|\btrust\w*|run away|can i withdraw|guarantee\w*|\bsafe\?", re.I)),
    ("complaint", COMPLAINT),
    ("switching", re.compile(r"switch\w*|moved my (money|savings)|i left|stopped using|now (i )?use|now using|"
                             r"instead of|rather than|better than|pass am", re.I)),
    ("praise", re.compile(r"\bbest\b|\blove\b|\bgood\b|\bgreat\b|recommend\w*|reliable|never (failed|disappoint)|"
                          r"👍|🔥|sweet|\bfast\b|\beasy\b", re.I)),
]


def stance(text: str) -> str:
    for name, rx in STANCE:
        if rx.search(str(text or "")):
            return name
    return "mention"


def build(posts: pd.DataFrame | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    p = pd.read_parquet(POSTS) if posts is None else posts
    users = p[p["kind"].isin(USER_KINDS)]
    rows, ments = [], []
    for r in users.itertuples():
        c = parse_claim(r.text)
        if c and (c["amount_naira"] is not None or c["rate_stated"] is not None):
            rows.append({"post_id": r.post_id, "channel": r.channel, "month": r.month, **c})
        for app in find_apps(r.text):
            ments.append({"post_id": r.post_id, "channel": r.channel, "kind": r.kind, "month": r.month,
                          "app": app, "stance": stance(r.text)})
    claims = pd.DataFrame(rows, columns=CLAIM_COLUMNS)
    mentions = pd.DataFrame(ments, columns=["post_id", "channel", "kind", "month", "app", "stance"])
    return claims, mentions


def main() -> int:
    claims, mentions = build()
    claims.to_csv(CLAIMS, index=False)
    claims.drop(columns=["post_id"]).to_csv(CLAIMS_PUBLIC, index=False)
    mentions.to_csv(MENTIONS, index=False)
    monthly = mentions.pivot_table(index=["app", "month"], columns="stance", values="post_id",
                                   aggfunc="count", fill_value=0).reset_index()
    monthly.to_csv(MENTIONS_MONTHLY, index=False)
    print(f"{len(claims):,} money claims (users say; not checked against any account)")
    print(claims.groupby(["channel", "kind"]).size().unstack(fill_value=0).to_string())
    print("with an implied rate:", int(claims["implied_rate_pa"].notna().sum()),
          "| with a stated rate:", int(claims["rate_stated"].notna().sum()))
    print(f"\n{len(mentions):,} app mentions")
    print(mentions.pivot_table(index="app", columns="stance", values="post_id", aggfunc="count",
                               fill_value=0).assign(total=lambda d: d.sum(axis=1))
          .sort_values("total", ascending=False).head(15).to_string())
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
