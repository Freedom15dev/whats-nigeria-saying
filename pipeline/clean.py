"""Phase 4: one clean table of posts (CLAUDE.md 5.1 and 5.2).

    python -m pipeline.clean

Builds data/processed/posts_clean.parquet from the raw files of phase 2 (videos,
threads) and phase 3 (comments, replies, transcripts), found through the pull log.
Makes no API calls. Phase 1 test calls are not included.

Steps, each counted in data/processed/clean_report.csv:
 1. read every row from the raw files
 2. de-duplicate on channel + post_id (a video found by several search words is one row)
 3. dates: keep 29 May to 29 Nov only, on every row
 4. Nigeria only: keep a row when it, or its parent video/thread, shows a signal
 5. usernames out: authors -> author_hash; @mentions, u/names, creator names and
    handle-like commenter names removed from text
 6. language flag, Pidgin fixes, and a flag for exactly repeated texts
"""

from __future__ import annotations

import csv
import json
import re
from collections import Counter
from pathlib import Path

import pandas as pd
import yaml

from pipeline.language import detect
from pipeline.privacy import author_hash, load_salt, post_scrubber, scrub_post
from pipeline.signals import NIGERIAN_SUBREDDITS, nigeria_signal

ROOT = Path(__file__).resolve().parents[1]
PULL_LOG = ROOT / "docs" / "pull_log.csv"
OUT_DIR = ROOT / "data" / "processed"
OUT = OUT_DIR / "posts_clean.parquet"
REPORT = OUT_DIR / "clean_report.csv"
SETTINGS = ROOT / "config" / "settings.json"
PIDGIN_FIXES = ROOT / "config" / "pidgin_fixes.yaml"

COLUMNS = ["post_id", "channel", "kind", "parent_id", "month", "created_at", "text",
           "text_pidgin_fixed", "language", "likes", "views", "found_by", "author_hash",
           "is_nigerian", "nigeria_signal", "is_duplicate"]
# Extra columns kept for traceability (not in the brief's list, but useful):
EXTRA = ["root_id", "date_precision", "language_note", "text_repeats", "subreddit"]

PHASE = re.compile(r"^phase (\d+)")
VTT_TIME = re.compile(r"^\d{2}:\d{2}:\d{2}\.\d{3} --> .*$")


def _ts(unix):
    try:
        return pd.Timestamp(float(unix), unit="s", tz="UTC")
    except (TypeError, ValueError):
        return pd.NaT


def _iso(s):
    try:
        return pd.Timestamp(s).tz_convert("UTC") if s else pd.NaT
    except (TypeError, ValueError):
        try:
            return pd.Timestamp(s, tz="UTC")
        except (TypeError, ValueError):
            return pd.NaT


def _num(v):
    """Counts arrive as ints, strings or '1.2K'."""
    if v is None or v == "":
        return None
    if isinstance(v, (int, float)):
        return v
    s = str(v).replace(",", "").strip().upper()
    mult = {"K": 1e3, "M": 1e6, "B": 1e9}.get(s[-1:], 1)
    try:
        return float(s[:-1] if mult != 1 else s) * mult
    except ValueError:
        return None


def vtt_text(vtt: str) -> str:
    lines = []
    for line in str(vtt or "").splitlines():
        line = line.strip()
        if not line or line == "WEBVTT" or VTT_TIME.match(line) or line.isdigit():
            continue
        if not lines or lines[-1] != line:
            lines.append(line)
    return " ".join(lines)


def _logged_calls():
    with open(PULL_LOG, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            m = PHASE.match(r.get("note") or "")
            if m and int(m.group(1)) >= 2 and r["status"] in ("success", "partial") and r["raw_file"]:
                yield r


# ---- 1. read raw files ---------------------------------------------------------

def read_raw() -> tuple[list[dict], dict[str, pd.Timestamp]]:
    rows, exact_yt = [], {}
    for r in _logged_calls():
        body = json.loads((ROOT / r["raw_file"]).read_text(encoding="utf-8"))["body"]
        ep, tgt = r["endpoint"], r["query_or_target"]

        if ep == "tiktokSearchKeyword":
            for it in body.get("item_list") or []:
                st = it.get("stats") or {}
                rows.append(dict(post_id=str(it["id"]), channel="tiktok", kind="video",
                                 parent_id="", root_id=str(it["id"]),
                                 created_at=_ts(it.get("createTime")), date_precision="exact",
                                 text=it.get("desc"), likes=st.get("diggCount"),
                                 views=st.get("playCount"), found_by=tgt,
                                 author=(it.get("author") or {}).get("uniqueId")))
        elif ep == "youtubeSearch":
            for v in body.get("videos") or []:
                ch = v.get("channel") or {}
                rows.append(dict(post_id=str(v["id"]), channel="youtube", kind="video",
                                 parent_id="", root_id=str(v["id"]),
                                 created_at=_iso(v.get("publishedTime")),
                                 date_precision=f"approx ({v.get('publishedTimeText')})",
                                 text=v.get("title"), likes=None, views=v.get("viewCountInt"),
                                 found_by=tgt,
                                 author=(ch.get("id") or ch.get("handle") or ch.get("name"))
                                 if isinstance(ch, dict) else ch))
        elif ep == "youtubeVideo":
            if body.get("publishDate"):
                exact_yt[tgt] = _iso(body["publishDate"])
        elif ep in ("redditSubredditSearch", "redditPosts"):
            for p in body.get("posts") or []:
                created = _ts(p["created_utc"]) if p.get("created_utc") is not None \
                    else _iso(p.get("created_at"))
                sub = p.get("subreddit")
                sub = sub.get("name") if isinstance(sub, dict) else sub
                a = p.get("author")
                text = p.get("title") or ""
                if p.get("selftext"):
                    text += "\n\n" + p["selftext"]
                pid = str(p["id"]).removeprefix("t3_")
                rows.append(dict(post_id=pid, channel="reddit", kind="thread", parent_id="",
                                 root_id=pid, created_at=created, date_precision="exact",
                                 text=text, likes=p.get("score", p.get("votes")), views=None,
                                 found_by=tgt, subreddit=sub,
                                 author=a.get("name") if isinstance(a, dict) else a))
        elif ep == "tiktokVideoComments":
            for c in body.get("comments") or []:
                rows.append(_tiktok_comment(c, tgt, "comment", tgt))
                for rep in c.get("reply_comment") or []:
                    rows.append(_tiktok_comment(rep, str(c.get("cid")), "reply", tgt))
        elif ep == "youtubeVideoComments":
            for c in body.get("comments") or []:
                a, e = c.get("author") or {}, c.get("engagement") or {}
                rows.append(dict(post_id=str(c["id"]), channel="youtube",
                                 kind="comment" if not c.get("replyLevel") else "reply",
                                 parent_id=tgt, root_id=tgt,
                                 created_at=_iso(c.get("publishedTime")),
                                 date_precision=f"approx ({c.get('publishedTimeText')})",
                                 text=c.get("content"), likes=_num(e.get("likes")), views=None,
                                 found_by="", author=a.get("channelId") or a.get("name")))
        elif ep == "redditGetComments":
            post = body.get("post") or {}
            if isinstance(post, dict) and post.get("id"):
                text = (post.get("title") or "") + ("\n\n" + post["selftext"] if post.get("selftext") else "")
                pid = str(post["id"]).removeprefix("t3_")
                rows.append(dict(post_id=pid, channel="reddit", kind="thread", parent_id="",
                                 root_id=pid, created_at=_ts(post.get("created_utc")),
                                 date_precision="exact", text=text, likes=post.get("score"),
                                 views=None, found_by="", subreddit=post.get("subreddit"),
                                 author=post.get("author")))
            _reddit_tree(body.get("comments"), tgt, rows, top=True)
        elif ep == "tiktokVideoTranscript":
            if body.get("transcript"):
                rows.append(dict(post_id=f"{tgt}:transcript", channel="tiktok", kind="transcript",
                                 parent_id=tgt, root_id=tgt, created_at=pd.NaT,
                                 date_precision="from video", text=vtt_text(body["transcript"]),
                                 likes=None, views=None, found_by="", author=None,
                                 transcript_source=body.get("transcriptSource")))
        elif ep == "youtubeVideoTranscript":
            text = body.get("transcript_only_text") or " ".join(
                s.get("text", "") for s in body.get("transcript") or [] if isinstance(s, dict))
            if text.strip():
                rows.append(dict(post_id=f"{tgt}:transcript", channel="youtube", kind="transcript",
                                 parent_id=tgt, root_id=tgt, created_at=pd.NaT,
                                 date_precision="from video", text=text, likes=None, views=None,
                                 found_by="", author=None))
    return rows, exact_yt


def _tiktok_comment(c: dict, parent: str, kind: str, video: str) -> dict:
    u = c.get("user") or {}
    return dict(post_id=str(c.get("cid")), channel="tiktok", kind=kind, parent_id=parent,
                root_id=video, created_at=_ts(c.get("create_time")), date_precision="exact",
                text=c.get("text"), likes=c.get("digg_count"), views=None, found_by="",
                author=u.get("unique_id") or u.get("uid"))


def _reddit_tree(comments, thread: str, rows: list, top: bool) -> None:
    for c in comments or []:
        if not isinstance(c, dict) or not c.get("id"):
            continue
        parent = str(c.get("parent_id") or thread)
        parent = re.sub(r"^t[13]_", "", parent)
        rows.append(dict(post_id=str(c["id"]).removeprefix("t1_"), channel="reddit",
                         kind="comment" if parent == thread else "reply",
                         parent_id=parent, root_id=thread, created_at=_ts(c.get("created_utc")),
                         date_precision="exact", text=c.get("body"), likes=c.get("score"),
                         views=None, found_by="", author=c.get("author")))
        replies = c.get("replies")
        items = replies.get("items") if isinstance(replies, dict) else replies
        _reddit_tree(items, thread, rows, top=False)


# ---- 2-6. clean --------------------------------------------------------------------

def build() -> tuple[pd.DataFrame, pd.DataFrame]:
    period = json.loads(SETTINGS.read_text(encoding="utf-8"))["period"]
    start, end = pd.Timestamp(period["start"]).date(), pd.Timestamp(period["end"]).date()
    report = []

    def note(step, df, extra=""):
        for ch, n in df.groupby("channel").size().items():
            report.append({"step": step, "channel": ch, "rows": int(n), "note": extra})

    raw_rows, exact_yt = read_raw()
    df = pd.DataFrame(raw_rows)
    for col in ("subreddit", "transcript_source"):
        if col not in df:
            df[col] = None
    note("1 read from raw files", df)

    # 2. de-duplicate on channel + post_id, keeping every search word that found it
    fb = (df[df["found_by"] != ""].groupby(["channel", "post_id"])["found_by"]
            .agg(lambda s: " | ".join(sorted(set(s)))))
    df["_text_len"] = df["text"].fillna("").str.len()
    df = (df.sort_values("_text_len", ascending=False)        # thread with body beats title-only
            .drop_duplicates(["channel", "post_id"]).drop(columns="_text_len"))
    df["found_by"] = [fb.get((c, p), "") for c, p in zip(df["channel"], df["post_id"])]
    note("2 after de-duplication (channel + post_id)", df)

    # Exact YouTube dates where we fetched them; transcripts take their video's date.
    yt_exact = (df["channel"] == "youtube") & (df["kind"] == "video") & df["post_id"].isin(exact_yt)
    df.loc[yt_exact, "created_at"] = df.loc[yt_exact, "post_id"].map(exact_yt)
    df.loc[yt_exact, "date_precision"] = "exact (youtubeVideo)"
    video_dates = df[df["kind"].isin(["video", "thread"])].set_index(["channel", "post_id"])["created_at"]
    tr = df["kind"] == "transcript"
    df.loc[tr, "created_at"] = [video_dates.get((c, p)) for c, p in zip(df.loc[tr, "channel"],
                                                                         df.loc[tr, "parent_id"])]
    df["created_at"] = pd.to_datetime(df["created_at"], utc=True)

    # 3. dates
    six = (df["channel"] == "youtube") & df["date_precision"].str.contains("6 months ago", na=False)
    dropped_six = df[six]
    df = df[~six]
    d = df["created_at"].dt.date
    keep = df["created_at"].notna() & (d >= start) & (d <= end)
    dropped_dates = df[~keep]
    df = df[keep].copy()
    note("3a dropped: YouTube 'about 6 months ago' without an exact date", dropped_six,
         "13 of 15 such videos checked were before 29 May")
    note("3b dropped: outside 29 May to 29 Nov, or no date", dropped_dates)
    note("3 after the date check", df)

    # 4. Nigeria only: own signal, or the parent video/thread's, or the subreddit.
    df["own_signal"] = df["text"].map(nigeria_signal)
    sub = df["subreddit"].fillna("").str.lower()
    df.loc[sub.isin(NIGERIAN_SUBREDDITS), "own_signal"] = "r/" + sub
    roots = df[df["kind"].isin(["video", "thread"])].set_index(["channel", "post_id"])["own_signal"]
    root_sig = [roots.get((c, r), "") for c, r in zip(df["channel"], df["root_id"])]
    df["nigeria_signal"] = [o if o else (f"parent: {p}" if p else "")
                            for o, p in zip(df["own_signal"], root_sig)]
    df["is_nigerian"] = df["nigeria_signal"] != ""
    note("4a dropped: no Nigerian signal in the row or its parent", df[~df["is_nigerian"]])
    df = df[df["is_nigerian"]].copy()
    note("4 after the Nigeria check", df)

    # 5. usernames out
    salt = load_salt()
    df["author_hash"] = [author_hash(c, a, salt) for c, a in zip(df["channel"], df["author"])]
    commenters = set(df.loc[df["kind"].isin(["comment", "reply"]), "author"].dropna().astype(str))
    # A word used by at least 3 people other than an account with that name is a
    # word, not a handle ("grace", "prosperity"), and is never scrubbed.
    users_of = {}
    for t, a in zip(df["text"].fillna(""), df["author"].fillna("").astype(str).str.lower()):
        for w in {w.lower() for w in re.findall(r"[\w.]{5,}", t)}:
            users_of.setdefault(w, set()).add(a)
    common = {w for w, us in users_of.items() if len(us - {w, ""}) >= 3}
    scrub = post_scrubber(commenters, common)
    df["text"] = df["text"].map(lambda t: scrub_post(t, scrub))
    df = df.drop(columns=["author"])

    # 6. language, Pidgin fixes, repeated texts
    lang = df["text"].map(detect)
    df["language"] = [l for l, _ in lang]
    df["language_note"] = [n for _, n in lang]
    df["text_pidgin_fixed"] = df["text"].map(pidgin_fix)
    norm = (df["text"].str.lower().str.replace(r"@user|\[creator\]", "", regex=True)
              .str.replace(r"\s+", " ", regex=True).str.strip())
    long_enough = norm.str.split().str.len() >= 4      # "😂😂" or "true" repeating is not a signal
    tmp = pd.DataFrame({"ch": df["channel"], "n": norm})[long_enough]
    counts = tmp.groupby(["ch", "n"])["n"].transform("size")
    df["text_repeats"] = counts.reindex(df.index).fillna(1).astype(int)
    df["is_duplicate"] = df["text_repeats"] > 1

    df["month"] = df["created_at"].dt.strftime("%Y-%m")
    for c in ("likes", "views"):
        df[c] = pd.to_numeric(df[c].map(_num), errors="coerce")
    df = df[COLUMNS + EXTRA + ["transcript_source"]].sort_values(
        ["channel", "root_id", "kind", "created_at"]).reset_index(drop=True)
    note("5 final rows", df)
    return df, pd.DataFrame(report)


_FIXES = None


def pidgin_fix(text) -> str:
    """Apply config/pidgin_fixes.yaml. Caption misreads are fixed only in money context."""
    global _FIXES
    if _FIXES is None:
        cfg = yaml.safe_load(PIDGIN_FIXES.read_text(encoding="utf-8")) or {}
        _FIXES = ([(re.compile(rf"(?<![\w']){re.escape(k)}(?![\w'])", re.I), v)
                   for k, v in sorted((cfg.get("caption_misreads") or {}).items(), key=lambda kv: -len(kv[0]))],
                  [(re.compile(rf"(?<![\w']){re.escape(k)}(?![\w'])", re.I), v)
                   for k, v in sorted((cfg.get("fixes") or {}).items(), key=lambda kv: -len(kv[0]))])
    misreads, fixes = _FIXES
    t = str(text or "")
    if re.search(r"naira|dollar|₦|\$", t, re.I):
        for pat, rep in misreads:
            t = pat.sub(rep, t)
    for pat, rep in fixes:
        t = pat.sub(rep, t)
    return t


def main() -> pd.DataFrame:
    df, report = build()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    df.to_parquet(OUT, index=False)
    report.to_csv(REPORT, index=False)
    print(report.pivot_table(index="step", columns="channel", values="rows", aggfunc="sum",
                             fill_value=0).to_string())
    print(f"\nWrote {OUT.relative_to(ROOT)}: {len(df):,} rows")
    return df


if __name__ == "__main__":
    main()
