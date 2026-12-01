"""Phase 2 coverage: what the searches found, per channel, per month, per search word.

Reads docs/pull_log.csv and the raw files it points to. Makes no API calls.
Writes to data/processed/ with no usernames: author and channel fields are dropped,
@mentions become "@user", and any known author/channel name inside text or a
suggested search becomes "[creator]" (pipeline/privacy.py).

Outputs
- phase2_items.csv               one row per unique video/thread (channel + id)
- coverage_by_month.csv          unique in-period items, channel x month
- coverage_by_search_word.csv    what each search word returned
- tiktok_search_suggestions.csv  TikTok's "people also search" words, by search word
"""

from __future__ import annotations

import csv
import json
import re
from collections import Counter
from datetime import date, datetime, timezone
from pathlib import Path

import pandas as pd

from pipeline.privacy import default_scrubber

ROOT = Path(__file__).resolve().parents[1]
PULL_LOG = ROOT / "docs" / "pull_log.csv"
OUT = ROOT / "data" / "processed"
SETTINGS = ROOT / "config" / "settings.json"

GROUP = re.compile(r"search group=(\w+)")
PHASE = re.compile(r"^phase (\d+)")


def strip_mentions(text) -> str:
    """Emails -> [email], phone numbers -> [phone], @mentions -> @user, and every known
    author/channel name -> [creator] (phones and emails added in phase 8: seller-ad
    captions carried phone numbers into the phase 2/3 tables)."""
    from pipeline.privacy import EMAIL, PHONE
    t = PHONE.sub("[phone]", EMAIL.sub("[email]", str(text or "")))
    return default_scrubber()(t)


def period() -> tuple[date, date]:
    s = json.loads(SETTINGS.read_text(encoding="utf-8"))["period"]
    return date.fromisoformat(s["start"]), date.fromisoformat(s["end"])


def phase_rows(phase: int = 2, pull_log: Path = PULL_LOG) -> list[dict]:
    with open(pull_log, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    out = []
    for r in rows:
        m = PHASE.match(r.get("note") or "")
        if m and int(m.group(1)) == phase:
            g = GROUP.search(r["note"])
            r["search_group"] = g.group(1) if g else ""
            out.append(r)
    return out


def _ts(unix) -> datetime | None:
    try:
        return datetime.fromtimestamp(float(unix), timezone.utc)
    except (TypeError, ValueError):
        return None


def items_from_raw(row: dict) -> tuple[list[dict], list[str]]:
    """Items (no usernames) and TikTok search suggestions from one logged call."""
    path = ROOT / row["raw_file"]
    body = json.loads(path.read_text(encoding="utf-8"))["body"]
    ep, items, suggestions = row["endpoint"], [], []
    base = {"found_by": row["query_or_target"], "search_group": row["search_group"],
            "raw_file": row["raw_file"]}

    if ep == "tiktokSearchKeyword":
        for it in body.get("item_list") or []:
            st = it.get("stats") or {}
            items.append({**base, "channel": "tiktok", "kind": "video", "item_id": str(it["id"]),
                          "created_at": _ts(it.get("createTime")), "date_precision": "exact",
                          "text": strip_mentions(it.get("desc")),
                          "views": st.get("playCount"), "likes": st.get("diggCount"),
                          "comments": st.get("commentCount"),
                          "text_language": it.get("textLanguage"), "is_ad": it.get("isAd")})
            for s in ((it.get("videoSuggestWordsList") or {}).get("video_suggest_words_struct") or []):
                suggestions += [w.get("word") for w in s.get("words") or [] if w.get("word")]

    elif ep == "youtubeSearch":
        for v in body.get("videos") or []:
            pub = v.get("publishedTime")
            items.append({**base, "channel": "youtube", "kind": "video", "item_id": str(v["id"]),
                          "created_at": pd.to_datetime(pub, utc=True).to_pydatetime() if pub else None,
                          "date_precision": f"approx ({v.get('publishedTimeText')})",
                          "text": strip_mentions(v.get("title")),
                          "views": v.get("viewCountInt"), "likes": None, "comments": None,
                          "length_seconds": v.get("lengthSeconds")})

    elif ep in ("redditSubredditSearch", "redditPosts"):
        # The two Reddit endpoints name things differently: listing posts carry
        # created_utc/score/"Nigeria"; search posts carry created_at/votes/{"name": ...}
        # and ids prefixed "t3_". Normalise so duplicates match across endpoints.
        for p in body.get("posts") or []:
            created = _ts(p.get("created_utc")) if p.get("created_utc") is not None else (
                pd.to_datetime(p["created_at"], utc=True).to_pydatetime() if p.get("created_at") else None)
            sub = p.get("subreddit")
            sub = sub.get("name") if isinstance(sub, dict) else sub
            items.append({**base, "channel": "reddit", "kind": "thread",
                          "item_id": str(p["id"]).removeprefix("t3_"),
                          "created_at": created, "date_precision": "exact",
                          "text": strip_mentions(p.get("title")),
                          "views": None, "likes": p.get("score", p.get("votes")),
                          "comments": p.get("num_comments"),
                          "subreddit": sub, "permalink": p.get("permalink")})
    return items, suggestions


def build(phase: int = 2, pull_log: Path = PULL_LOG) -> dict[str, pd.DataFrame]:
    start, end = period()
    rows = phase_rows(phase, pull_log)
    all_items, sugg = [], Counter()
    for r in rows:
        if r["status"] not in ("success", "partial") or not r["raw_file"]:
            continue
        items, s = items_from_raw(r)
        all_items += items
        for w in s:
            sugg[(r["query_or_target"], strip_mentions(w))] += 1

    found = pd.DataFrame(all_items)
    found["created_at"] = pd.to_datetime(found["created_at"], utc=True)
    found["month"] = found["created_at"].dt.strftime("%Y-%m")
    d = found["created_at"].dt.date
    found["in_period"] = (d >= start) & (d <= end)

    # One row per unique item; keep every search word that found it.
    first = found.drop_duplicates(["channel", "item_id"]).set_index(["channel", "item_id"])
    agg = found.groupby(["channel", "item_id"]).agg(
        found_by=("found_by", lambda s: " | ".join(sorted(set(s)))),
        search_groups=("search_group", lambda s: " | ".join(sorted(set(s)))),
        n_found_by=("found_by", "nunique"))
    unique = first.drop(columns=["found_by", "search_group", "raw_file"]).join(agg).reset_index()

    months = pd.period_range(start, end, freq="M").strftime("%Y-%m").tolist()
    inp = unique[unique["in_period"]]
    by_month = (inp.pivot_table(index="channel", columns="month", values="item_id",
                                aggfunc="count", fill_value=0)
                .reindex(columns=months, fill_value=0))
    by_month["total_in_period"] = by_month[months].sum(axis=1)
    dated = unique["created_at"].notna()
    by_month["outside_period"] = unique[dated & ~unique["in_period"]].groupby("channel").size() \
        .reindex(by_month.index, fill_value=0)
    by_month["no_date"] = unique[~dated].groupby("channel").size() \
        .reindex(by_month.index, fill_value=0)
    by_month = by_month.reset_index()

    calls = pd.DataFrame(rows)
    calls["credits"] = pd.to_numeric(calls["credits"], errors="coerce").fillna(0)
    per_call = calls.groupby(["channel", "search_group", "query_or_target"]).agg(
        calls=("endpoint", "size"), credits=("credits", "sum"),
        failed=("status", lambda s: (s == "failed").sum())).reset_index() \
        .rename(columns={"query_or_target": "found_by"})
    per_word = found.groupby(["channel", "found_by"]).agg(
        items_returned=("item_id", "size"), unique_items=("item_id", "nunique"),
        in_period=("in_period", "sum")).reset_index()
    by_word = per_call.merge(per_word, on=["channel", "found_by"], how="left").fillna(0)
    for c in ("items_returned", "unique_items", "in_period", "calls", "credits", "failed"):
        by_word[c] = by_word[c].astype(int)

    suggestions = pd.DataFrame([{"found_by": k[0], "suggested_word": k[1], "times_shown": v}
                                for k, v in sugg.items()],
                               columns=["found_by", "suggested_word", "times_shown"])
    suggestions = suggestions.sort_values(["found_by", "times_shown"], ascending=[True, False])
    return {"items": unique, "by_month": by_month, "by_word": by_word,
            "suggestions": suggestions, "calls": calls}


def main() -> dict[str, pd.DataFrame]:
    t = build()
    OUT.mkdir(parents=True, exist_ok=True)
    t["items"].to_csv(OUT / "phase2_items.csv", index=False)
    t["by_month"].to_csv(OUT / "coverage_by_month.csv", index=False)
    t["by_word"].to_csv(OUT / "coverage_by_search_word.csv", index=False)
    t["suggestions"].to_csv(OUT / "tiktok_search_suggestions.csv", index=False)
    print("Unique items in period, by channel and month:")
    print(t["by_month"].to_string(index=False))
    return t


if __name__ == "__main__":
    main()


# ---- phase 3: what the comment and transcript calls brought back -------------------

def _count_reddit(comments) -> int:
    n = 0
    for c in comments or []:
        if not isinstance(c, dict):
            continue
        n += 1
        replies = c.get("replies")
        if isinstance(replies, dict):
            n += _count_reddit(replies.get("items"))
        elif isinstance(replies, list):
            n += _count_reddit(replies)
    return n


def phase3_tables(pull_log: Path = PULL_LOG) -> dict[str, pd.DataFrame]:
    """Per selected item: comments collected vs the total the platform reports,
    and transcript status. Counts only: no text, no usernames."""
    rows = [r for r in phase_rows(3, pull_log) if r["endpoint"] != "youtubeVideo"]
    per = {}
    for r in rows:
        key = (r["channel"], r["endpoint"], r["query_or_target"])
        d = per.setdefault(key, {"channel": r["channel"], "endpoint": r["endpoint"],
                                 "item_id": r["query_or_target"], "pages": 0, "failed": 0,
                                 "collected": 0, "platform_total": None, "more_left": False,
                                 "transcript_source": None, "credits": 0})
        d["pages"] += 1
        d["credits"] += int(r["credits"] or 0)
        if r["status"] not in ("success", "partial") or not r["raw_file"]:
            d["failed"] += 1
            continue
        b = json.loads((ROOT / r["raw_file"]).read_text(encoding="utf-8"))["body"]
        ep = r["endpoint"]
        if ep == "tiktokVideoComments":
            d["collected"] += len(b.get("comments") or [])
            d["platform_total"] = b.get("total", d["platform_total"])
            d["more_left"] = bool(b.get("has_more"))
        elif ep == "youtubeVideoComments":
            d["collected"] += len(b.get("comments") or [])
            d["more_left"] = bool(b.get("continuationToken"))
        elif ep == "redditGetComments":
            d["collected"] += _count_reddit(b.get("comments"))
            post = b.get("post") or {}
            if isinstance(post, dict) and post.get("num_comments") is not None:
                d["platform_total"] = post.get("num_comments")
            more = b.get("more") or {}
            d["more_left"] = bool(isinstance(more, dict) and more.get("cursor") and more.get("has_more", True))
        elif ep in ("tiktokVideoTranscript", "youtubeVideoTranscript"):
            has = bool(b.get("transcript") or b.get("transcript_only_text"))
            d["collected"] += int(has)
            d["transcript_source"] = (b.get("transcriptSource") or b.get("type")
                                      or ("found" if has else "none"))
    items = pd.DataFrame(per.values())
    return {"items": items}
