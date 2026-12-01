"""Phase 5: label every post with a theme, a mood and a voice, using rules only.

    python -m pipeline.label            # label posts_clean, write posts_labelled.parquet
    python -m pipeline.label --score    # agreement with the hand labels

Hand labels: dev (50, the agreed sheet) and dev 2 (150, first test; used to adjust the
rules after scoring 67%), and a fresh, untouched test of 96 posts drawn and labelled
before the rules ever ran on it.

Rules live in config/codebook.yaml (keyword and phrase lists, English and Pidgin).
Mood is read from text_pidgin_fixed. No model, no API calls.

Writes data/processed/posts_labelled.parquet (posts_clean plus theme, theme_2, mood,
voice, theme_source) and, with --score, data/processed/label_agreement.csv.
"""

from __future__ import annotations

import re
import sys
from functools import lru_cache
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
CODEBOOK = ROOT / "config" / "codebook.yaml"
POSTS = ROOT / "data" / "processed" / "posts_clean.parquet"
OUT = ROOT / "data" / "processed" / "posts_labelled.parquet"
DEV = ROOT / "data" / "labels" / "dev_labels_50.csv"
TEST = ROOT / "data" / "labels" / "hand_labels_150.csv"
SAMPLE = ROOT / "data" / "labels" / "sample_150.csv"
FRESH = ROOT / "data" / "labels" / "fresh_test_labels.csv"
FRESH_SAMPLE = ROOT / "data" / "labels" / "sample_fresh_test.csv"
AGREEMENT = ROOT / "data" / "processed" / "label_agreement.csv"

ROOT_KINDS = {"video", "thread"}
SHEET_NAMES = {"land or gold": "land_or_gold", "trust and safety": "trust_and_safety", "off-topic": "off_topic"}


def _rx(patterns):
    return [re.compile(p, re.I) for p in patterns]


@lru_cache(maxsize=1)
def codebook() -> dict:
    cb = yaml.safe_load(CODEBOOK.read_text(encoding="utf-8"))
    cb["_themes"] = {t: (_rx(r.get("strong", [])), _rx(r.get("words", []))) for t, r in cb["theme_rules"].items()}
    cb["_overrides"] = {t: _rx(ps) for t, ps in cb.get("theme_overrides", {}).items()}
    cb["_enquiry"] = _rx(cb["enquiry"])
    cb["_moods"] = {m: _rx(ps) for m, ps in cb["mood_rules"].items()}
    cb["_negation"] = re.compile(cb["negation"], re.I)
    cb["_praise"] = _rx(cb["praise"])
    cb["_voices"] = {v: _rx(ps) for v, ps in cb["voice_rules"].items()}
    return cb


def _any(pats, text) -> bool:
    return any(p.search(text) for p in pats)


# ---- theme --------------------------------------------------------------------------

def theme_scores(text: str) -> dict[str, int]:
    cb, t = codebook(), str(text or "")
    out = {}
    for theme, (strong, words) in cb["_themes"].items():
        s = 2 * sum(bool(p.search(t)) for p in strong) + sum(bool(p.search(t)) for p in words)
        if s:
            out[theme] = s
    return out


def own_theme(text: str) -> tuple[str, str, str]:
    """(theme, theme_2, source) from the post's own words."""
    cb = codebook()
    for theme, pats in cb["_overrides"].items():
        if _any(pats, str(text or "")):
            return theme, "", "override"
    sc = theme_scores(text)
    if not sc:
        return "off_topic", "", "none"
    order = {t: i for i, t in enumerate(cb["theme_order"])}
    ranked = sorted(sc, key=lambda t: (-sc[t], order.get(t, 99)))
    return ranked[0], (ranked[1] if len(ranked) > 1 else ""), "own"


def thread_theme(text: str) -> tuple[str, str, str]:
    """A Reddit thread: the title decides; the body counts only when strongly about money,
    so a long post about dating that mentions 'dollars' once stays off-topic."""
    t = str(text or "")
    title, _, body = t.partition("\n")
    th = own_theme(title)
    if th[2] != "none":
        return th
    sc = theme_scores(body)
    if sc and max(sc.values()) >= codebook().get("thread_body_min_score", 0):
        return own_theme(body)
    return "off_topic", "", "none"


def is_enquiry(text: str) -> bool:
    return _any(codebook()["_enquiry"], str(text or ""))


def is_praise(text: str) -> bool:
    return _any(codebook()["_praise"], str(text or ""))


def label_theme(text: str, parent_theme: str | None = None) -> tuple[str, str, str]:
    """A comment with no theme words of its own takes its video's/thread's theme
    (context), unless it is praise or thanks, or has no words at all (emoji)."""
    theme, theme_2, src = own_theme(text)
    if src != "none" or not parent_theme or parent_theme == "off_topic":
        return theme, theme_2, src
    t = str(text or "")
    if is_enquiry(t):
        return parent_theme, "", "parent (enquiry)"
    words = re.findall(r"[A-Za-z']{2,}", t)
    if (codebook().get("context_inherit", False) and len(words) >= codebook().get("context_min_words", 1)
            and not is_praise(t)):
        return parent_theme, "", "parent (context)"
    return theme, theme_2, src


# ---- mood ---------------------------------------------------------------------------

def label_mood(text: str, theme: str = "") -> str:
    cb, t = codebook(), str(text or "")
    if theme == "off_topic" and _any(cb["_praise"], t) and not _any(cb["_moods"]["humour"], t):
        return "neutral"
    for mood in cb["mood_order"]:
        for p in cb["_moods"][mood]:
            m = p.search(t)
            if not m:
                continue
            if mood == "hopeful" and cb["_negation"].search(t[:m.start()]):
                return "worried"            # "not safe", "no hope": negation flips it
            return mood
    return "neutral"


# ---- voice --------------------------------------------------------------------------

def label_voice(text: str, kind: str, channel: str = "", root_voice: str | None = None,
                by_root_author: bool = False) -> str:
    cb, t = codebook(), str(text or "")
    if _any(cb["_voices"]["promoter"], t):          # selling beats who is speaking
        return "promoter"
    if kind not in ROOT_KINDS | {"transcript"} and by_root_author and root_voice:
        return root_voice
    if kind in ROOT_KINDS | {"transcript"} and _any(cb["_voices"]["news"], t):
        return "news"
    if kind in {"video", "transcript"}:
        return "creator"
    return "ordinary"


# ---- whole table --------------------------------------------------------------------

def label_posts(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    roots = df[df["kind"].isin(ROOT_KINDS)]
    root_lab = {}
    for r in roots.itertuples():
        th, th2, src = thread_theme(r.text) if r.kind == "thread" else label_theme(r.text)
        root_lab[(r.channel, r.post_id)] = (th, th2, src, label_voice(r.text, r.kind, r.channel), r.author_hash)

    out = []
    for r in df.itertuples():
        key = (r.channel, r.post_id)
        if key in root_lab:
            th, th2, src, voice, _ = root_lab[key]
        else:
            root = root_lab.get((r.channel, r.root_id if isinstance(r.root_id, str) and r.root_id else r.parent_id))
            p_theme, p_voice, p_author = (root[0], root[3], root[4]) if root else (None, None, None)
            th, th2, src = label_theme(r.text, p_theme)
            same = bool(p_author) and r.author_hash == p_author
            voice = label_voice(r.text, r.kind, r.channel, p_voice, same)
        out.append((th, th2, label_mood(r.text_pidgin_fixed, th), voice, src))
    df[["theme", "theme_2", "mood", "voice", "theme_source"]] = pd.DataFrame(out, index=df.index)
    return df


# ---- agreement ----------------------------------------------------------------------

def _norm(s: pd.Series) -> pd.Series:
    return s.fillna("").map(lambda v: SHEET_NAMES.get(v, v))


def agreement(pred: pd.DataFrame, gold: pd.DataFrame, name: str) -> pd.DataFrame:
    """pred and gold aligned by index; columns theme, theme_2, mood, voice."""
    g = {c: _norm(gold[c]) for c in ("theme", "theme_2", "mood", "voice")}
    rows = [
        ("theme (main)", (pred["theme"] == g["theme"]).mean()),
        ("theme (rule's main is the hand main or second)",
         ((pred["theme"] == g["theme"]) | (pred["theme"] == g["theme_2"])).mean()),
        ("mood", (pred["mood"] == g["mood"]).mean()),
        ("voice", (pred["voice"] == g["voice"]).mean()),
    ]
    return pd.DataFrame([{"set": name, "n": len(gold), "measure": m, "agreement": round(float(v), 3)}
                         for m, v in rows])


def score_dev() -> tuple[pd.DataFrame, pd.DataFrame]:
    from pipeline.clean import pidgin_fix
    dev = pd.read_csv(DEV, dtype=str).fillna("")
    pred = pd.DataFrame(index=dev.index)
    lab = [label_theme(t) for t in dev["text"]]
    pred["theme"] = [x[0] for x in lab]
    pred["mood"] = [label_mood(pidgin_fix(t), th) for t, th in zip(dev["text"], pred["theme"])]
    pred["voice"] = [label_voice(t, k, c) for t, k, c in zip(dev["text"], dev["kind"], dev["channel"])]
    return agreement(pred, dev, "dev (50)"), dev.join(pred, rsuffix="_rule")


def score_test(labelled: pd.DataFrame, labels: Path = TEST, sample: Path = SAMPLE,
               name: str = "dev 2 (150)") -> tuple[pd.DataFrame, pd.DataFrame]:
    gold = pd.read_csv(labels, dtype=str).fillna("")
    sample = pd.read_csv(sample, dtype=str).fillna("")
    gold = gold.merge(sample[["sample_id", "post_id", "channel", "kind", "month"]], on="sample_id")
    lab = labelled.set_index(["channel", "post_id"])[["theme", "theme_2", "mood", "voice", "theme_source"]]
    pred = lab.loc[list(zip(gold["channel"], gold["post_id"]))].reset_index(drop=True)
    return agreement(pred, gold, name), gold.join(pred, rsuffix="_rule")


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    df = label_posts(pd.read_parquet(POSTS))
    df.to_parquet(OUT, index=False)
    print(f"Wrote {OUT.relative_to(ROOT)}: {len(df):,} rows")
    print(pd.crosstab(df["theme"], df["channel"], margins=True).to_string())
    if "--score" in argv:
        dev, _ = score_dev()
        dev2, _ = score_test(df)
        fresh, _ = score_test(df, FRESH, FRESH_SAMPLE, "fresh test (96)")
        res = pd.concat([dev, dev2, fresh], ignore_index=True)
        res.to_csv(AGREEMENT, index=False)
        print(res.to_string(index=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
