"""Phase 5: the stratified sample of 150 posts for hand labelling (CLAUDE.md 5.4).

    python -m pipeline.label_sample

- 8 posts per channel per month, June to November (3 x 6 x 8 = 144), drawn at random
  with a fixed seed from posts_clean.parquet. May is left out: it holds 3 days.
- plus 6 transcripts, one per month (TikTok and YouTube in turn), cut to their first
  TRANSCRIPT_CHARS characters, so the hand labels also cover spoken, auto-captioned
  text, where Pidgin errors live.
- Exact repeated texts (is_duplicate) are skipped: a text is labelled once.
- Each post comes with the title of its video or thread (context), already scrubbed.

Writes data/labels/sample_150.csv. No usernames: text is the scrubbed text.
The 150 are a held-out TEST set: the labelling rules are written from the codebook
and the 50-post sheet, never tuned on these.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
POSTS = ROOT / "data" / "processed" / "posts_clean.parquet"
OUT = ROOT / "data" / "labels" / "sample_150.csv"

SEED = 20261201
PER_CELL = 8
MONTHS = ["2026-06", "2026-07", "2026-08", "2026-09", "2026-10", "2026-11"]
TRANSCRIPT_CHARS = 1200


def build(posts: pd.DataFrame | None = None, seed: int = SEED, per_cell: int = PER_CELL,
          exclude: set | None = None, prefix: str = "S") -> pd.DataFrame:
    df = pd.read_parquet(POSTS) if posts is None else posts
    if exclude:
        df = df[~df["post_id"].isin(exclude)]
    titles = df[df["kind"].isin(["video", "thread"])].set_index(["channel", "post_id"])["text"]

    def context(r):
        if r["kind"] in ("video", "thread"):
            return ""
        key = (r["channel"], r["root_id"] if pd.notna(r.get("root_id")) else r["parent_id"])
        t = titles.get(key, "")
        return (t or "")[:200]

    pool = df[(df["month"].isin(MONTHS)) & (~df["is_duplicate"].astype(bool))
              & (df["text"].fillna("").str.strip() != "")]
    posts_pool = pool[pool["kind"] != "transcript"]
    picks = [g.sample(n=min(per_cell, len(g)), random_state=seed)
             for _, g in posts_pool.groupby(["channel", "month"], sort=True)]

    tr = pool[pool["kind"] == "transcript"]
    for i, m in enumerate(MONTHS):
        ch = ["tiktok", "youtube"][i % 2]
        g = tr[(tr["channel"] == ch) & (tr["month"] == m)]
        if g.empty:
            g = tr[tr["month"] == m]
        if len(g):
            picks.append(g.sample(n=1, random_state=seed))

    s = pd.concat(picks, ignore_index=True)
    s["context"] = s.apply(context, axis=1)
    s["text"] = s.apply(lambda r: r["text"][:TRANSCRIPT_CHARS] + (" …" if len(r["text"]) > TRANSCRIPT_CHARS else "")
                        if r["kind"] == "transcript" else r["text"], axis=1)
    s = s.sort_values(["channel", "month", "kind"]).reset_index(drop=True)
    s.insert(0, "sample_id", [f"{prefix}{i:03d}" for i in range(1, len(s) + 1)])
    return s[["sample_id", "post_id", "channel", "kind", "month", "language", "text", "context"]]


FRESH = ROOT / "data" / "labels" / "sample_fresh_test.csv"


def main(argv=None) -> pd.DataFrame:
    """--fresh: a second, untouched test sample (5 per cell + 6 transcripts, new seed),
    drawn after the first 150 had been used to adjust the rules."""
    import sys
    argv = sys.argv[1:] if argv is None else argv
    if "--fresh" in argv:
        first = set(pd.read_csv(OUT, dtype=str)["post_id"])
        s, out = build(seed=20261202, per_cell=5, exclude=first, prefix="T"), FRESH
    else:
        s, out = build(), OUT
    out.parent.mkdir(parents=True, exist_ok=True)
    s.to_csv(out, index=False, encoding="utf-8")
    print(f"Wrote {out.relative_to(ROOT)}: {len(s)} posts")
    print(s.pivot_table(index="channel", columns="month", values="sample_id", aggfunc="count").to_string())
    print(s["kind"].value_counts().to_string())
    return s


if __name__ == "__main__":
    main()
