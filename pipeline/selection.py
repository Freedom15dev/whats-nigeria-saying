"""Phase 3 selection: the top 10 items per channel per month.

Only items with a Nigerian signal are eligible (pipeline/signals.py):
- TikTok:  signal in the caption; ranked by views.
- YouTube: signal in the title; ranked by views, by EXACT month. Exact dates come
           from youtubeVideo calls (phase 3, part "dates") for the candidates: the
           top YOUTUBE_CANDIDATES per approximate month, because a video can move
           one month either way once its real date is known.
- Reddit:  the subreddit is the signal. Threads with a money word in the title come
           first, then the other threads the money searches found; ranked by comments.

Reads data/processed/phase2_items.csv, the pull log and raw youtubeVideo files.
Makes no API calls. Writes data/processed/phase3_selected.csv (no usernames).
"""

from __future__ import annotations

import csv
import json
import re
from pathlib import Path

import pandas as pd

from pipeline.signals import nigeria_signal

ROOT = Path(__file__).resolve().parents[1]
ITEMS = ROOT / "data" / "processed" / "phase2_items.csv"
PULL_LOG = ROOT / "docs" / "pull_log.csv"
OUT = ROOT / "data" / "processed" / "phase3_selected.csv"
SETTINGS = ROOT / "config" / "settings.json"

TOP_N = 10
YOUTUBE_CANDIDATES = 15
MONEY_WORD = re.compile(
    r"naira|dollar|money|sav|invest|salary|rent|price|japa|scam|bank|₦|cost|loan|business|"
    r"crypto|stock|share|forex|\bfx\b|income|pay|tax|inflation|econom|fuel|food|land|gold|"
    r"fund|interest|budget|afford|broke|rich|wealth|debt|cbn|exchange|rate|\bipo\b|dividend", re.I)


def _period():
    p = json.loads(SETTINGS.read_text(encoding="utf-8"))["period"]
    return pd.Timestamp(p["start"]).date(), pd.Timestamp(p["end"]).date()


def load_items() -> pd.DataFrame:
    it = pd.read_csv(ITEMS, dtype={"item_id": str})
    it["nigeria_signal"] = it["text"].map(nigeria_signal)
    it.loc[it["channel"] == "reddit", "nigeria_signal"] = "r/" + it["subreddit"].fillna("").str.lower()
    it["money_in_title"] = it["text"].fillna("").str.contains(MONEY_WORD)
    return it


def youtube_candidates(items: pd.DataFrame | None = None) -> pd.DataFrame:
    """Top YOUTUBE_CANDIDATES per approximate month, with a Nigerian signal."""
    it = load_items() if items is None else items
    yt = it[(it["channel"] == "youtube") & (it["nigeria_signal"] != "")]
    return (yt.sort_values("views", ascending=False).groupby("month", group_keys=False)
              .head(YOUTUBE_CANDIDATES))


def exact_youtube_dates(pull_log: Path = PULL_LOG) -> dict[str, pd.Timestamp]:
    """video id -> exact publish date, from logged youtubeVideo calls."""
    out = {}
    with open(pull_log, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["endpoint"] != "youtubeVideo" or r["status"] not in ("success", "partial"):
                continue
            body = json.loads((ROOT / r["raw_file"]).read_text(encoding="utf-8"))["body"]
            pub = body.get("publishDate")
            if pub:
                out[r["query_or_target"]] = pd.Timestamp(pub).tz_convert("UTC")
    return out


def select(top_n: int | None = TOP_N) -> pd.DataFrame:
    """The top `top_n` per channel per month; top_n=None ranks every eligible item."""
    start, end = _period()
    it = load_items()
    picks = []

    def head(df):
        return df.groupby("month").head(top_n) if top_n else df

    tk = it[(it["channel"] == "tiktok") & (it["nigeria_signal"] != "") & it["in_period"]]
    picks.append(head(tk.sort_values("views", ascending=False))
                   .assign(rank_by="views", date_source="exact"))

    dates = exact_youtube_dates()
    yt = (youtube_candidates(it) if top_n else
          it[(it["channel"] == "youtube") & (it["nigeria_signal"] != "")]).copy()
    yt["approx_month"] = yt["month"]
    yt["created_at"] = yt["item_id"].map(dates)
    yt = yt[yt["created_at"].notna()].copy()
    yt["month"] = yt["created_at"].dt.strftime("%Y-%m")
    d = yt["created_at"].dt.date
    yt = yt[(d >= start) & (d <= end)]
    picks.append(head(yt.sort_values("views", ascending=False))
                   .assign(rank_by="views", date_source="youtubeVideo publishDate"))

    rd = it[(it["channel"] == "reddit") & it["in_period"]]
    rd = rd.sort_values(["money_in_title", "comments"], ascending=[False, False])
    picks.append(head(rd).assign(rank_by="money title, then comments",
                                                        date_source="exact"))

    sel = pd.concat(picks, ignore_index=True)
    sel["rank"] = sel.groupby(["channel", "month"]).cumcount() + 1
    cols = ["channel", "month", "rank", "item_id", "kind", "created_at", "date_source",
            "views", "likes", "comments", "found_by", "search_groups", "nigeria_signal",
            "money_in_title", "rank_by", "permalink", "text"]
    if "approx_month" in sel:
        cols.insert(6, "approx_month")
    sel = sel[[c for c in cols if c in sel.columns]].sort_values(["channel", "month", "rank"])
    return sel


TOPUP = ROOT / "data" / "processed" / "phase3_topup.csv"


def top_up(old: pd.DataFrame | None = None, fresh: pd.DataFrame | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Replace picks that lost their Nigerian signal, keep everything else.

    The phase 3 rule matched "japa" inside "Japan"; phase 4 fixed it (\\bjapa\\b).
    Picks that still carry a signal stay, even if a fresh ranking would now
    prefer another item: they are collected and valid. Each channel/month is then
    filled back to TOP_N from the fresh ranking, taking only items with a money word
    in the caption or title (as the Reddit rule does), so a replacement is about
    money and not only Nigerian. Returns (selection, changes).
    """
    old = pd.read_csv(OUT, dtype={"item_id": str}) if old is None else old.copy()
    fresh = select(top_n=None) if fresh is None else fresh
    fresh = fresh[fresh["money_in_title"].astype(bool)]
    sig = old["text"].map(nigeria_signal)
    keep_mask = (old["channel"] == "reddit") | (sig != "")
    kept, dropped = old[keep_mask].copy(), old[~keep_mask].copy()
    kept["selected_in"] = kept.get("selected_in", pd.Series("phase 3", index=kept.index)).fillna("phase 3")

    have = set(zip(kept["channel"], kept["item_id"]))
    added = []
    for (ch, m), grp in fresh.groupby(["channel", "month"], sort=True):
        need = TOP_N - int(((kept["channel"] == ch) & (kept["month"] == m)).sum())
        if need <= 0:
            continue
        new = grp[[(ch, i) not in have for i in grp["item_id"]]].head(need)
        added.append(new.assign(selected_in="phase 4 top-up"))
    sel = pd.concat([kept, *added], ignore_index=True)
    sel = sel.sort_values(["channel", "month", "views"], ascending=[True, True, False])
    sel["rank"] = sel.groupby(["channel", "month"]).cumcount() + 1
    changes = pd.concat([
        dropped.assign(change="dropped: no Nigerian signal (Japan, not japa)"),
        *(a.assign(change="added: replacement") for a in added)], ignore_index=True)
    changes = changes[["change", "channel", "month", "item_id", "views", "nigeria_signal", "text"]]
    return sel, changes


def topup_date_candidates(per_month: int = 3) -> pd.DataFrame:
    """YouTube videos to date (youtubeVideo, 1 credit each) when a month is still short
    after the top-up: the top `per_month` undated videos with a Nigerian signal and a
    money word, per approximate month, in the short month and the months either side
    (an approximate date can be one month off)."""
    sel, _ = top_up()
    yt_sel = sel[sel["channel"] == "youtube"]
    counts = yt_sel.groupby("month").size()
    start, end = _period()
    months = pd.period_range(start, end, freq="M")
    short = [m for m in months if counts.get(m.strftime("%Y-%m"), 0) < TOP_N
             and m.strftime("%Y-%m") != start.strftime("%Y-%m")]
    near = {(m + k).strftime("%Y-%m") for m in short for k in (-1, 0, 1)}
    it = load_items()
    dated = exact_youtube_dates()
    pool = it[(it["channel"] == "youtube") & (it["nigeria_signal"] != "") & it["money_in_title"]
              & ~it["item_id"].isin(dated) & ~it["item_id"].isin(yt_sel["item_id"])
              & it["month"].isin(near)]
    return pool.sort_values("views", ascending=False).groupby("month").head(per_month)


def main_topup() -> pd.DataFrame:
    sel, changes = top_up()
    sel.to_csv(OUT, index=False)
    changes.to_csv(TOPUP, index=False)
    print(changes.groupby(["change", "channel"]).size().to_string())
    print(sel.pivot_table(index="channel", columns="month", values="item_id",
                          aggfunc="count", fill_value=0).to_string())
    return sel


def main() -> pd.DataFrame:
    sel = select()
    sel.to_csv(OUT, index=False)
    print(sel.pivot_table(index="channel", columns="month", values="item_id",
                          aggfunc="count", fill_value=0).to_string())
    return sel


if __name__ == "__main__":
    main()
