"""Build and run the phase notebooks so each one is saved with its outputs.

    python notebooks/build_notebooks.py          # all notebooks
    python notebooks/build_notebooks.py 02       # just one

Notebooks only read local files (pull log, raw files, processed tables).
They never call Scrape Atlas and never show usernames.
"""

from __future__ import annotations

import sys
from pathlib import Path

import nbformat as nbf
from nbconvert.preprocessors import ExecutePreprocessor

HERE = Path(__file__).resolve().parent

SETUP = '''import sys, json, csv, subprocess, re
from pathlib import Path
import pandas as pd
pd.set_option("display.width", 200); pd.set_option("display.max_colwidth", 80)
pd.set_option("display.max_rows", 120)
ROOT = Path.cwd().parent
sys.path.insert(0, str(ROOT))
PY = sys.executable
def run(*args):
    """Run a project command and show its output (these commands make no API calls)."""
    out = subprocess.run([PY, *args], cwd=ROOT, capture_output=True, text=True)
    print(out.stdout + out.stderr)
log = pd.read_csv(ROOT / "docs" / "pull_log.csv", dtype=str).fillna("")
log["credits"] = log["credits"].astype(int)
print("Project root:", ROOT.name, "| pull log rows:", len(log))'''


def md(s): return nbf.v4.new_markdown_cell(s.strip())
def code(s): return nbf.v4.new_code_cell(s.strip())


def nb01():
    return [
        md("""
# 01 · Foundations

**What's Nigeria Saying? Investigation 1: Money, the Naira & Nigerians**

Phase 1 builds the plumbing before any real collection: the folders, the settings,
the pull log, the Scrape Atlas client and its tests, then **one call per channel** to
prove that a response lands in `data/raw/` and in the pull log.

*This notebook makes no API calls. It reads what the pipeline already saved.*
"""),
        code(SETUP),
        md("""
## Step 1 · Settings

All limits live in `config/settings.json`. The client reads them before **every** call:

- `max_requests_per_run`: a hard cap on requests in one run (100)
- `max_pages_per_target`: how many pages we follow for one search or video (3)
- `total_credit_budget`: the whole project (3,000 credits)
- `phase_budgets`: added in phase 2 (phase 2 = 300, phase 3 = 1,200)
- `period`: 29 May to 29 November 2026
"""),
        code('print(json.dumps(json.loads((ROOT / "config" / "settings.json").read_text()), indent=2))'),
        md("""
## Step 2 · Secrets stay secret

The API key and the author salt live in `.env`, which is never opened in a notebook,
never printed and never committed. Only the empty template `.env.example` is shared.
Git confirms what it ignores:
"""),
        code('''print((ROOT / ".env.example").read_text())
out = subprocess.run(["git", "check-ignore", "-v", ".env", "CLAUDE.md", "data/raw/example.json"],
                     cwd=ROOT, capture_output=True, text=True)
print(out.stdout)'''),
        md("## Step 3 · The repo layout (CLAUDE.md section 10)"),
        code('''skip = {".git", ".venv", "__pycache__", ".pytest_cache", ".ipynb_checkpoints", ".qodo", "doc"}
def tree(p, depth=0):
    for c in sorted(p.iterdir(), key=lambda x: (x.is_file(), x.name)):
        if c.name in skip or c.name == ".env":
            continue
        if c.is_dir():
            n = sum(1 for _ in c.rglob("*") if _.is_file())
            print("    " * depth + f"{c.name}/" + (f"   ({n} files, never committed)" if c.name == "raw" else ""))
            if c.name != "raw":
                tree(c, depth + 1)
        elif c.name != ".gitkeep":
            print("    " * depth + c.name)
tree(ROOT)'''),
        md("""
## Step 4 · The pull log, seeded with the 30 November tests

Every call goes in `docs/pull_log.csv`. It starts with the 16 test calls made on
30 November through the MCP connector (18 credits: 14 calls at 1 credit, 2 X calls at 2).

One fix was needed: line 15 of the original test file had a note with unquoted
commas ("India, Philippines, southern Africa"), which split it into extra columns.
The pull log joins the note back together. The original file is untouched.
"""),
        code('''tests = log[log["note"].str.startswith("[30 Nov test")]
print(f"{len(tests)} test calls, {tests['credits'].sum()} credits")
tests[["channel", "endpoint", "query_or_target", "status", "items", "credits"]]'''),
        md("""
## Step 5 · The client: the only code that calls the API

`pipeline/client.py` enforces the rules in CLAUDE.md 4.1:

| Rule | How |
|---|---|
| Key never shown | read from `.env`, sent only in the `x-api-key` header, scrubbed from anything written |
| Request cap | checked before every request, retries included |
| Credit budget | pull log credits + this call must stay within the total (and the phase budget) |
| One call at a time | plain blocking calls, no threads |
| One retry at most | only for temporary failures (rate limit, timeout, busy), after `retry-after` |
| Raw files kept | every response saved under `data/raw/<channel>/`, never overwritten |
| Page limit | page 4 of anything is refused |

These are the REST paths found in the Scrape Atlas docs. X is left out on purpose,
so it cannot be called by mistake.
"""),
        code('''from pipeline.client import ENDPOINTS
pd.DataFrame([vars(e) for e in ENDPOINTS.values()])'''),
        md("## Step 6 · Tests (the API is mocked: no calls, no credits)"),
        code('run("-m", "pytest", "-q")'),
        md("""
## Step 7 · Dry run

`run_all.py` is a dry run unless `--live` is given. It lists the calls and their cost
and makes none.
"""),
        code('run("pipeline/run_all.py", "--dry-run")'),
        md("## Step 8 · The three live calls (one per channel)"),
        code('''p1 = log[log["note"].str.startswith("phase 1")]
print(f"{len(p1)} calls, {p1['credits'].sum()} credits")
p1[["date_utc", "channel", "endpoint", "query_or_target", "status", "items", "credits", "credits_left"]]'''),
        code('''from datetime import datetime, timezone
rows = []
for _, r in p1.iterrows():
    raw = json.loads((ROOT / r["raw_file"]).read_text(encoding="utf-8"))
    b = raw["body"]
    lst = next(v for k, v in b.items() if k in ("item_list", "videos", "posts"))
    if "item_list" in b:
        dates = [datetime.fromtimestamp(i["createTime"], timezone.utc).date() for i in lst]
    elif "videos" in b:
        dates = [pd.Timestamp(i["publishedTime"]).date() for i in lst]
    else:
        dates = [datetime.fromtimestamp(i["created_utc"], timezone.utc).date() for i in lst]
    rows.append({"channel": r["channel"], "http": raw["httpStatus"], "body.status": b["status"],
                 "coverage.complete": b["coverage"]["complete"], "items": len(lst),
                 "earliest": min(dates), "latest": max(dates)})
pd.DataFrame(rows)'''),
        md("""
## Step 9 · What the first calls taught us

**TikTok partly misread the Pidgin search.** For "naira don fall", one of the four
videos was about *Niagara Falls*, and every "people also search" suggestion was about
Niagara. Search words in Pidgin can be "corrected" into something else. (In phase 2
the same word did better: most of its videos carry a Nigerian signal.)
"""),
        code('''raw = json.loads((ROOT / p1.iloc[0]["raw_file"]).read_text(encoding="utf-8"))["body"]
descs = [i.get("desc", "").lower() for i in raw["item_list"]]
print(f"{sum('niagara' in d for d in descs)} of {len(descs)} results mention Niagara; "
      f"{sum('naira' in d for d in descs)} mention naira")
sugg = {w["word"] for i in raw["item_list"]
        for s in (i.get("videoSuggestWordsList") or {}).get("video_suggest_words_struct", [])
        for w in s.get("words", [])}
sorted(sugg)[:10]'''),
        md("""
**"Top" threads in r/Nigeria are mostly not about money** (sport, art, culture), so
phase 2 searches r/Nigeria for money words instead:
"""),
        code('''money = re.compile(r"naira|dollar|money|sav|invest|salary|rent|price|japa|scam|bank|₦", re.I)
raw = json.loads((ROOT / p1.iloc[2]["raw_file"]).read_text(encoding="utf-8"))["body"]
hits = sum(bool(money.search(p["title"] + " " + (p.get("selftext") or ""))) for p in raw["posts"])
print(f"{hits} of {len(raw['posts'])} top r/Nigeria threads use a money word")'''),
        md("""
## Phase 1: done

- [x] Folders, settings, `.gitignore`, `.env.example`, pinned requirements
- [x] Pull log seeded with the 16 test calls (18 credits)
- [x] Client with cap, budget, one retry, raw files and logging; tests pass
- [x] One call per channel landed in `data/raw/` and in the pull log (3 credits)
"""),
    ]


def nb02():
    return [
        md("""
# 02 · Collect: video and thread lists

Phase 2 asks each channel: *which videos and threads match our search words, inside
our dates?* It collects **lists** only (titles, dates, counts). Comments and
transcripts come in phase 3.

*This notebook makes no API calls. It reads the pull log, the raw files and the
tables built by `pipeline/coverage.py`.*
"""),
        code(SETUP),
        md("""
## Step 1 · The search words

From `config/search_words.yaml`, grouped by sub-question. TikTok and YouTube use
the same list. Each item records which word found it (`found_by`), because the
words shape what comes back.
"""),
        code('''from pipeline.collect_common import load_search_words, video_search_words
words = load_search_words()
sw = pd.DataFrame(video_search_words(words), columns=["group", "search_word"])
print(len(sw), "search words for TikTok and YouTube")
sw.groupby("group")["search_word"].apply(", ".join).to_frame()'''),
        md("""
**Reddit works differently.** Phrase search inside r/Nigeria finds almost nothing
(30 Nov test), and "top" threads are not about money (notebook 01). So we search
r/Nigeria for **single money words, sorted by number of comments**, and take
**r/investnaira's own posts** (that whole community is about money).
"""),
        code('words["reddit"]'),
        md("""
## Step 2 · The plan and the budget

Phase 2 budget: **300 credits**. The cap is 100 requests per run, so each channel
runs separately. Each search follows at most 3 pages, and stops early when a page
is empty or the API says there is nothing more.

The dry run plans the worst case (every search uses all 3 pages):
TikTok 81 + YouTube 81 + Reddit 36 = **198 credits at most**.
"""),
        code('run("pipeline/run_all.py", "--phase", "2", "--channel", "tiktok")'),
        md("## Step 3 · What the live runs did"),
        code('''p2 = log[log["note"].str.startswith("phase 2")].copy()
p2["items"] = p2["items"].astype(int)
summary = p2.groupby("channel").agg(requests=("endpoint", "size"),
                                    succeeded=("status", lambda s: s.isin(["success", "partial"]).sum()),
                                    failed=("status", lambda s: (s == "failed").sum()),
                                    items_returned=("items", "sum"), credits=("credits", "sum"))
summary.loc["total"] = summary.sum()
summary'''),
        md("""
**Credits check.** The pull log should match what Scrape Atlas says it charged:
the account balance before phase 2 minus the balance after.
"""),
        code('''before = int(log[log["note"].str.startswith("phase 1")]["credits_left"].iloc[-1])
after = int(p2["credits_left"].replace("", pd.NA).dropna().iloc[-1])
print(f"Balance before phase 2: {before:,} | after: {after:,} | drop: {before - after}")
print(f"Credits in the pull log for phase 2: {p2['credits'].sum()}")
print(f"Phase 2 budget used: {p2['credits'].sum()} of 300")
print(f"Whole project so far: {log['credits'].sum()} of 3,000")'''),
        md("""
## Step 4 · Failures

Failed calls cost nothing. A failure that won't clear up on its own is not retried.
"""),
        code('''fails = p2[p2["status"] == "failed"].copy()
fails["failure"] = fails["note"].str.extract(r"failure=(\\w+)")
fails[["channel", "query_or_target", "failure", "credits"]]'''),
        md("""
TikTok refuses some searches to logged-out viewers (`restricted_page`). Each refused
search was reworded for TikTok, and tried once more if the new wording was refused
too. Land, gold and shares now work. Anything about scams or Ponzi schemes is refused
whatever the wording, so on TikTok scam talk can only show up in other videos'
comments; YouTube and Reddit cover it directly.

One more TikTok search, "palmpay cashbox interest", succeeded but came back empty
(0 videos in our dates).
"""),
        code('''rew = p2[p2["note"].str.contains("reword=")].copy()
rew["replaces"] = rew["note"].str.extract(r"of '(.*?)'(?=;|$)")
rew["kind"] = rew["note"].str.extract(r"reword=(\\w+)")
rew.groupby(["kind", "replaces", "query_or_target"]).agg(
    calls=("status", "size"), refused=("status", lambda s: (s == "failed").sum()),
    items=("items", "sum")).reset_index()'''),
        md("""
The "anchored" rows are a second kind of rewording, explained in step 8.

## Step 5 · Coverage: items per channel per month

Unique items only (a video found by three search words counts once). Every month
must have rows, or a note saying why.
"""),
        code('''from pipeline import coverage
t = coverage.build()
items = t["items"]
t["by_month"]'''),
        code('''bm = t["by_month"].set_index("channel")
months = [c for c in bm.columns if c.startswith("2026-")]
empty = [(ch, m) for ch in bm.index for m in months if bm.loc[ch, m] == 0]
print("Empty channel/month cells:", empty or "none")
print("Note: May covers only 29 to 31 May.")'''),
        md("""
## Step 6 · Results by search word

How much each word brought back, and how much of it was new. Words that return
little are candidates to drop or reword before phase 3.
"""),
        code('''bw = t["by_word"].sort_values(["channel", "search_group", "unique_items"], ascending=[True, True, False])
bw[["channel", "search_group", "found_by", "calls", "failed", "items_returned", "unique_items", "in_period"]]'''),
        code('''multi = items.groupby("channel")["n_found_by"].agg(unique_items="size",
                                                    found_by_2plus=lambda s: (s > 1).sum())
multi'''),
        md("""
## Step 7 · Date traps

**YouTube dates are rounded.** YouTube shows "3 months ago", and the API turns that
into a date by counting back from the day we asked. So "6 months ago" becomes
30 May, and a video that is really from early June lands in "May". Each "x months
ago" is only accurate to about half a month either way.
"""),
        code('''yt = items[items["channel"] == "youtube"]
yt.groupby("month")["date_precision"].agg(lambda s: s.value_counts().head(3).to_dict()).to_frame("most common labels")'''),
        md("""
The 90 YouTube videos counted in "May" are all labelled "6 months ago". Some may be
from before 29 May. Phase 3 fetches the exact date of every YouTube video it keeps.

## Step 8 · A rough relevance check (not the phase 4 filter)

Region is only a preference on TikTok, and search words get rewritten (Niagara
Falls). As a **first look**, how many items mention a Nigerian signal in their
title or caption? Phase 4 does this properly, with parent videos, Pidgin markers
and more places and apps.
"""),
        code('''signal = re.compile(r"naira|nigeria|naija|₦|lagos|abuja|port harcourt|ibadan|piggyvest|cowrywise|"
                    r"kuda|opay|palmpay|moniepoint|ngx|japa|cbn|\\bngn\\b", re.I)
items["signal_in_title"] = items["text"].fillna("").str.contains(signal)
items.groupby("channel")["signal_in_title"].agg(items="size", with_signal="sum",
                                                share=lambda s: round(s.mean(), 2))'''),
        code('''tk = items[items["channel"] == "tiktok"].assign(word=lambda d: d["found_by"].str.split(" \\\\| ")).explode("word")
tk.groupby("word")["signal_in_title"].agg(videos="size", share_with_signal="mean").round(2) \\
  .sort_values("share_with_signal")'''),
        md("""
About 4 in 10 items on every channel show no Nigerian signal in the title alone.
For Reddit that is expected: the community itself (r/Nigeria, r/investnaira) is the
signal (CLAUDE.md 5.2). On TikTok, four English searches found **no** Nigerian
signal at all ("black market rate", "double your money", "can't withdraw my money
app", "how much interest i made"). Region is only a preference, and generic English
words pull in other countries. Words that name Nigeria, the naira or a Nigerian app
do much better.

So those four were searched again on TikTok with a Nigerian word added ("anchored").
The original results stay in the data; the phase 4 Nigeria filter drops them.
"""),
        code('''anch = {"black market rate": "black market rate naira",
        "double your money": "double your money nigeria",
        "can't withdraw my money app": "can't withdraw my money app nigeria",
        "how much interest i made": "how much interest i made piggyvest cowrywise"}
share = tk.groupby("word")["signal_in_title"].agg(videos="size", share="mean").round(2)
pd.DataFrame([{"original": o, "videos": share.loc[o, "videos"], "share_with_signal": share.loc[o, "share"],
               "anchored": a, "videos_after": share.loc[a, "videos"] if a in share.index else 0,
               "share_after": share.loc[a, "share"] if a in share.index else None}
              for o, a in anch.items()])'''),
        md("""
Adding a Nigerian word moves every one of them from no Nigerian content to mostly
Nigerian content.

## Step 9 · What TikTok users search for next

TikTok attaches "people also search" words to each video. These are search terms,
not posts, so they carry no usernames. They show the questions people type.
"""),
        code('''sug = t["suggestions"]
top = sug.groupby("suggested_word")["times_shown"].sum().sort_values(ascending=False)
print(len(top), "distinct suggested searches")
top.head(25).to_frame()'''),
        md("""
## Phase 2: done

- [x] Video and thread lists for every search word, per channel
- [x] Refused and off-target TikTok searches reworded and run again
- [x] A coverage table: items per channel per month, with no empty cells
- [x] Results reported by search word
- [x] Credits in the pull log match the account balance; inside the 300 budget
"""),
    ]


def nb03():
    return [
        md("""
# 03 · Comments and transcripts

Phase 3 goes inside the conversations. For the **top 10 items per channel per month**
it collects the comments (up to 3 pages each) and, for videos, the transcript (the
words spoken in the video, from captions).

*This notebook makes no API calls. It reads the pull log, the raw files and the
tables built by the pipeline. It shows counts only: no comment text, no usernames.*
"""),
        code(SETUP),
        md("""
## Step 1 · Which items: the top 10 per month

Only items with a Nigerian signal can be picked (a Nigerian word, place, app or the
naira in the title or caption; for Reddit, the subreddit itself).

| Channel | Ranked by |
|---|---|
| TikTok | views |
| YouTube | views, by **exact** month (step 2) |
| Reddit | threads with a money word in the title first, then the other threads the money searches found; by number of comments |
"""),
        code('''sel = pd.read_csv(ROOT / "data" / "processed" / "phase3_selected.csv", dtype={"item_id": str})
print(len(sel), "items selected")
sel.pivot_table(index="channel", columns="month", values="item_id", aggfunc="count", fill_value=0)'''),
        md("""
May covers only 29 to 31 May, so it has few items. Two more limits are worth
knowing: platform ranking ("top", "most viewed") is the platform's choice, not a
random sample; and the top 10 are the loudest voices, not the typical ones.
"""),
        code('''sel.groupby("channel")[["views", "comments"]].median().rename(columns=lambda c: "median " + c)'''),
        md("""
## Step 2 · Exact dates for YouTube

YouTube search only says "3 months ago". To put each video in the right month, the
exact publish date was fetched (1 credit each) for the top 15 candidates per
approximate month, then the top 10 were picked by exact month.
"""),
        code('''from pipeline.selection import exact_youtube_dates, youtube_candidates
dates = exact_youtube_dates()
cand = youtube_candidates().copy()
cand["exact_month"] = cand["item_id"].map(dates).dt.strftime("%Y-%m")
print(f"{cand['exact_month'].notna().sum()} of {len(cand)} candidates got an exact date")
pd.crosstab(cand["month"].rename("approximate month"), cand["exact_month"].rename("exact month"))'''),
        code('''before = (cand["item_id"].map(dates).dt.date < pd.Timestamp("2026-05-29").date())
print(f"{before.sum()} of the {(cand['month'] == '2026-05').sum()} videos labelled '6 months ago' "
      f"were published before 29 May, outside our period.")'''),
        md("""
The approximate months were nearly right: only 2 videos moved. The "6 months ago"
group was the real problem: most of it was from before our period. Exact dates
removed them.

## Step 3 · What the live runs did

Each run stops at 100 requests and the next run carries on where it stopped (an
item already collected is never fetched twice). A run also stops *before* an item
whose pages might not fit, so no item is left half-collected.
"""),
        code('''p3 = log[log["note"].str.startswith("phase 3")].copy()
p3["items"] = p3["items"].astype(int)
summary = p3.groupby(["channel", "endpoint"]).agg(
    requests=("status", "size"),
    succeeded=("status", lambda s: s.isin(["success", "partial"]).sum()),
    failed=("status", lambda s: (s == "failed").sum()),
    items_returned=("items", "sum"), credits=("credits", "sum"))
summary.loc[("total", ""), :] = summary.sum()
summary.astype(int)'''),
        md("""
**Credits check.** The pull log should match what Scrape Atlas charged: the account
balance before phase 3 minus the balance after.
"""),
        code('''p2 = log[log["note"].str.startswith("phase 2")]
before = int(p2["credits_left"].replace("", pd.NA).dropna().iloc[-1])
after = int(p3["credits_left"].replace("", pd.NA).dropna().iloc[-1])
print(f"Balance before phase 3: {before:,} | after: {after:,} | drop: {before - after}")
print(f"Credits in the pull log for phase 3: {p3['credits'].sum()} (budget 1,200)")
print(f"Whole project so far: {log['credits'].sum()} of 3,000")'''),
        md("""
A first attempt at the date calls hit a bug in our code (a file named `select.py`
clashed with a Python built-in): each first try failed, and the one retry worked.
Failed calls cost nothing; the bug was fixed after 46 videos.
"""),
        code('''fails = p3[p3["status"] == "failed"].copy()
fails["reason"] = fails["note"].str.extract(r"failure=(\\w+)")
fails.groupby(["endpoint", "reason"]).size().to_frame("failed calls")'''),
        md("""
## Step 4 · Comments: how much of each conversation we have

Up to 3 pages per item: 150 comments on TikTok, 60 top comments on YouTube, and on
Reddit up to 3 pages of the thread (replies included). Popular videos have far more,
so for them we hold the **top** comments, not all of them.
"""),
        code('''from pipeline.coverage import phase3_tables
t3 = phase3_tables()["items"]
com = t3[t3["endpoint"].str.contains("Comments")]
com.groupby("channel").agg(items=("item_id", "size"), comments_collected=("collected", "sum"),
                           median_per_item=("collected", "median"),
                           items_with_more_left=("more_left", "sum"))'''),
        code('''known = com[com["platform_total"].notna()].copy()
known["platform_total"] = known["platform_total"].astype(float)
known["share_collected"] = (known["collected"] / known["platform_total"]).clip(upper=1)
known.groupby("channel").agg(items=("item_id", "size"),
                             collected=("collected", "sum"),
                             platform_says=("platform_total", "sum"),
                             median_share=("share_collected", "median")).round(2)'''),
        md("""
TikTok reports each video's total comment count and Reddit reports each thread's;
YouTube's comment endpoint does not, so its share can't be shown here. Comments
are also filtered to our dates.

## Step 5 · Transcripts

A transcript is the text of what is said in a video. Most come from **automatic
captions** (ASR, automatic speech recognition), which misread Nigerian Pidgin
("don fall" became "don't fall" in the 30 Nov test). Phase 5 applies the Pidgin
fix list before reading mood.
"""),
        code('''tr = t3[t3["endpoint"].str.contains("Transcript")]
tr.groupby("channel").agg(videos=("item_id", "size"), with_transcript=("collected", "sum"),
                          failed_calls=("failed", "sum"))'''),
        md("""
TikTok says where each transcript came from: **ASR** is automatic speech
recognition; **MT** is machine translation (captions translated from another
language), which is a second layer of possible error. The 20 TikTok videos without
a transcript came back `not_found`: most likely they have no captions at all.
YouTube's transcript endpoint does not report the source.
"""),
        code('''tr[tr["channel"] == "tiktok"].groupby("transcript_source").size().to_frame("TikTok videos")'''),
        md("""
## Phase 3: done

- [x] Top 10 items per channel per month selected from items with a Nigerian signal
- [x] Exact publish dates for YouTube candidates; selection by exact month
- [x] Comments (up to 3 pages) for every selected item; transcripts for every selected video
- [x] Credits in the pull log match the account balance; inside the 1,200 budget
"""),
    ]


def nb04():
    return [
        md("""
# 04 · Clean: one table of posts

Phase 4 turns the raw files into one table, `data/processed/posts_clean.parquet`,
with one row per video, thread, comment, reply or transcript. On the way it checks
dates, keeps Nigerian conversations only, removes duplicates and takes every
username out.

*This notebook makes no API calls. It reads the clean table and its report. It
shows counts only: no post text, no usernames.*
"""),
        code(SETUP),
        code('''posts = pd.read_parquet(ROOT / "data" / "processed" / "posts_clean.parquet")
report = pd.read_csv(ROOT / "data" / "processed" / "clean_report.csv")
steps = report.pivot_table(index="step", columns="channel", values="rows", aggfunc="sum", fill_value=0)
print(f"{len(posts):,} rows in the clean table")
posts.dtypes.to_frame("type")'''),
        md("""
## Step 1 · Read every row from the raw files

Videos and threads come from the phase 2 search lists; comments, replies and
transcripts from phase 3. The phase 1 test calls are not included. The pull log
says which raw file belongs to which call, so every row can be traced back.
"""),
        code('''steps.loc[["1 read from raw files"]]'''),
        md("""
## Step 2 · Remove duplicates

A video found by three search words appears three times in the raw files. It is kept
once, with all three words in `found_by`. A Reddit thread that appears both in a
search list (title only) and as a whole thread keeps the fuller version.
"""),
        code('''steps.loc[["1 read from raw files", "2 after de-duplication (channel + post_id)"]]'''),
        md("""
## Step 3 · Dates: 29 May to 29 November only

Every row is checked, even when the API was told the dates. Transcripts take the date
of their video.

YouTube says "6 months ago" for anything from about mid-May to mid-June. Phase 3
fetched exact dates for 15 such videos and **13 were from before 29 May**, so
"6 months ago" videos without an exact date are dropped. YouTube comment dates are
also worked out from "x weeks ago", so they are accurate to about a week or a month.
"""),
        code('''steps.loc[[s for s in steps.index if s.startswith("3")]]'''),
        md("""
## Step 4 · Nigerian conversations only

A row is kept when it, or its parent video or thread, shows a Nigerian signal: the
naira (word or ₦), Nigeria or Naija, a Nigerian place, bank or money app, Nigerian
Pidgin (two or more Pidgin markers), or a Nigerian subreddit. The signal found is
stored in `nigeria_signal`.
"""),
        code('''steps.loc[["3 after the date check", "4a dropped: no Nigerian signal in the row or its parent", "4 after the Nigeria check"]]'''),
        code('''src = posts["nigeria_signal"].str.startswith("parent").map({True: "from the parent video/thread", False: "in the row itself"})
pd.crosstab(posts["channel"], src)'''),
        code('''own = posts.loc[~posts["nigeria_signal"].str.startswith("parent"), "nigeria_signal"]
own.value_counts().head(15).to_frame("rows")'''),
        md("""
**A phase 3 mistake caught here.** The phase 3 selection matched "japa" anywhere in a
word, so it also matched **"Japan"**. 17 of the 124 selected videos (14 YouTube,
3 TikTok) were about Japan; they cost 62 credits. The phase 4 rule matches "japa"
only as a whole word, so those videos and their comments are dropped here. Most of
the YouTube rows dropped in this step are those comments.

**The fix: a top-up.** `python pipeline/run_all.py --phase 3 --part topup` keeps every
pick that still has a Nigerian signal and fills each month back to 10 with the next
items by views that have both a Nigerian signal and a money word in the title or
caption. It cost 65 more credits: 15 exact YouTube dates, then comments and
transcripts for the 17 replacements. Every change is listed in
`data/processed/phase3_topup.csv`.
"""),
        code('''topup = pd.read_csv(ROOT / "data" / "processed" / "phase3_topup.csv")
topup.pivot_table(index=["change", "channel"], columns="month", values="item_id",
                  aggfunc="count", fill_value=0)'''),
        code('''sel = pd.read_csv(ROOT / "data" / "processed" / "phase3_selected.csv")
sel.pivot_table(index="channel", columns="month", values="item_id", aggfunc="count", fill_value=0)'''),
        md("""
Every channel is back to 10 items a month (May covers only 29 to 31 May).

## Step 5 · No usernames past `data/raw/`

- Authors become `author_hash`: a SHA-256 code made from the username and a secret
  salt kept in `.env`. The same person always gets the same code, so we can count
  repeat posters, but the code can't be turned back into a name.
- In the text: mentions of other accounts become `@user`, Reddit usernames become `u/user`, emails become
  `[email]`, phone numbers become `[phone]` (kept as a promoter signal), and the
  names of creators and handle-like commenter names become `[creator]`.
- A name that is also an everyday word used by three or more other people ("grace",
  "prosperity") is left alone, so real words are not erased.
"""),
        code('''t = posts["text"].fillna("")
pd.DataFrame([{"replaced with": tag, "times": int(t.str.count(re.escape(tag)).sum()),
               "rows": int(t.str.contains(re.escape(tag)).sum())}
              for tag in ["@user", "u/user", "[creator]", "[email]", "[phone]"]])'''),
        code('''print("Rows with an author code:", int((posts["author_hash"] != "").sum()), "of", len(posts))
print("Distinct authors:", posts.loc[posts["author_hash"] != "", "author_hash"].nunique())'''),
        md("""
## Step 6 · Language: English, Pidgin or other

Rules, not a model (see `pipeline/language.py`): Pidgin markers such as *wetin*,
*abeg*, *dey*, *una*, *wahala*; Yoruba, Igbo and Hausa letters; other scripts; other
Latin-script languages (Tagalog, Malay, Spanish...). Posts we can't read are counted
as "other". TikTok's own language tag was not used: it calls much Pidgin "Igbo".
"""),
        code('''pd.crosstab(posts["channel"], posts["language"], margins=True)'''),
        code('''pd.crosstab(posts["channel"], posts["language"], normalize="index").round(3)'''),
        code('''posts.loc[posts["language"] == "other", "language_note"].value_counts().rename(
    {"no_words": "emoji or numbers only", "ng_language": "Yoruba, Igbo or Hausa letters",
     "script": "another script", "foreign": "another Latin-script language"}).to_frame("rows")'''),
        md("""
These Pidgin shares are probably **too low**: one marker in a long post isn't enough
for the rule, and auto-captions turn Pidgin into English-looking words. Phase 5
measures the rule against hand labels.

## Step 7 · Pidgin fixes

Before mood is read in phase 5, `text_pidgin_fixed` applies `config/pidgin_fixes.yaml`
("don fall" → "has fallen", "no be" → "is not"). The caption misread "don't fall" is
fixed only when the post talks about the naira or the dollar.
"""),
        code('''changed = posts["text_pidgin_fixed"] != posts["text"]
pd.crosstab(posts["channel"], posts["language"].where(changed, "unchanged")).rename(
    columns={"english": "changed (english)", "pidgin": "changed (pidgin)", "other": "changed (other)"})'''),
        md("""
## Step 8 · Exactly repeated texts

The same text (four words or more) posted more than once on a channel is flagged in
`is_duplicate`. This is one sign of promoters and bots (CLAUDE.md 5.5), not proof.
"""),
        code('''rep = posts[posts["is_duplicate"]]
print(f"{len(rep)} rows in {rep.groupby(['channel', 'text']).ngroups} repeated texts")
rep.groupby("channel")["text_repeats"].describe()[["count", "max"]].astype(int)'''),
        md("## Step 9 · The clean table"),
        code('''posts.pivot_table(index=["channel", "kind"], columns="month", values="post_id", aggfunc="count", fill_value=0)'''),
        md("""
May covers only 29 to 31 May. YouTube May is thin because the "6 months ago"
videos were dropped (step 3).

## Step 10 · Validation

`pipeline/validate.py` stops the run if any row is outside the period, any username,
mention of another account, email or phone number survives, a channel/month cell is empty without a note,
or a post appears twice.
"""),
        code('run("-m", "pipeline.validate")'),
        md("""
## Phase 4: done

- [x] `posts_clean.parquet`: one row per video, thread, comment, reply and transcript
- [x] Dates checked on every row; rows dropped reported
- [x] Nigerian rows only; rows dropped reported by channel
- [x] Usernames replaced by salted hashes; contacts and handles removed from text
- [x] Language flag, Pidgin fixes, repeated-text flag
- [x] Validation passes
"""),
    ]


def nb05():
    return [
        md("""
# 05 · Label: theme, mood and voice

Phase 5 gives every post one main **theme** (what it is about), a **mood** (how it
sounds) and a **voice** (who is talking), using rules only: keyword and phrase lists
in English and Pidgin, kept in `config/codebook.yaml`. No model and no paid calls.

The rules are checked against posts labelled by hand. The target in the brief is
80% agreement on theme.

*This notebook makes no API calls. It shows counts and scores only: no post text,
no usernames.*
"""),
        code(SETUP),
        code('''import importlib
from pipeline import label as L
labelled = pd.read_parquet(ROOT / "data" / "processed" / "posts_labelled.parquet")
print(f"{len(labelled):,} posts labelled")'''),
        md("""
## Step 1 · The hand labels

Three sets, each with a theme, a mood and a voice per post:

| Set | Posts | How it was used |
|---|---|---|
| dev (the agreed 50-post sheet) | 50 | The rules were written from it |
| dev 2 (the 150-post sheet) | 150 | First test: 67% on theme. Then used to adjust the rules |
| fresh test | 96 | Drawn and labelled after that, before the rules ever ran on it. Scored once |

The 150 and the 96 are stratified: the same number of posts per channel per month,
June to November, plus one transcript a month. The labels were drafted by Claude and
accepted by Freedom (21 of the 150 checked row by row, 1 changed).
"""),
        code('''for name, f in [("dev 2 (150)", "hand_labels_150.csv"), ("fresh test (96)", "fresh_test_labels.csv")]:
    d = pd.read_csv(ROOT / "data" / "labels" / f)
    print(name, d["theme"].value_counts().to_dict())'''),
        md("""
## Step 2 · The rules

- **Theme:** each theme has strong words (2 points) and weaker words (1 point). The
  highest score wins; ties go to the more specific theme (politics, scams, trust and
  safety, japa, dollars, land or gold, investing, saving, worries, spending).
- A Reddit thread's theme comes from its title; the body counts only when it is
  strongly about money.
- A comment with no theme words of its own is off-topic, unless it is an enquiry
  ("interested", "location?", "how much"), which takes its video's theme.
- **Mood** reads the Pidgin-fixed text. Order: angry, humour, resigned, worried,
  hopeful, else neutral. A hopeful word after a negation ("not safe") counts as worried.
  Praise with no money theme is neutral.
- **Voice:** selling words make a promoter; news words on a video make news; videos and
  transcripts are creators; comments are ordinary, unless written by the video's own author.
"""),
        code('''cb = L.codebook()
pd.DataFrame([{"theme": t, "strong patterns": len(r.get("strong", [])), "weaker patterns": len(r.get("words", []))}
              for t, r in cb["theme_rules"].items()])'''),
        md("""
**Tried and dropped:** letting every comment take its video's or thread's theme. On the
150 it scored 66–67% against 68% without it: comments under money videos are as often
praise or jokes as they are money talk.

## Step 3 · Agreement with the hand labels
"""),
        code('''agree = pd.read_csv(ROOT / "data" / "processed" / "label_agreement.csv")
agree.pivot(index="measure", columns="set", values="agreement")[["dev (50)", "dev 2 (150)", "fresh test (96)"]]'''),
        md("""
The fresh test is the honest number. **Theme: 69%, below the 80% target.** Mood 77%,
voice 88% (86.5% before a fix to the order of the voice rules: selling now beats
"written by the video's author").

## Step 4 · Where the theme rules miss
"""),
        code('''_, g = L.score_test(labelled, L.FRESH, L.FRESH_SAMPLE, "fresh")
g["hand"] = L._norm(g["theme"])
themed, money = g[g["theme_rule"] != "off_topic"], g[g["hand"] != "off_topic"]
pd.Series({
    "posts the rules give a money theme": len(themed),
    "... of which the hand label agrees": round((themed["hand"] == themed["theme_rule"]).mean(), 3),
    "money posts (hand)": len(money),
    "... of which the rules find a money theme": round((money["theme_rule"] != "off_topic").mean(), 3),
    "money vs not money, agreement": round(((g["hand"] == "off_topic") == (g["theme_rule"] == "off_topic")).mean(), 3),
}).to_frame("fresh test")'''),
        code('''pd.crosstab(g["hand"], g["theme_rule"], margins=True)'''),
        md("""
Most misses sit on the line between money talk and everything else: short replies
whose meaning comes from the thread ("Go and visit first" under a moving-back thread),
jokes, and posts without the usual money words. Keywords can't see that context.

## Step 5 · Themes across all posts

Rule labels, so read them with the agreement above in mind.
"""),
        code('''pd.crosstab(labelled["theme"], labelled["channel"], normalize="columns").round(3)'''),
        code('''money_posts = labelled[labelled["theme"] != "off_topic"]
pd.crosstab(money_posts["theme"], money_posts["channel"], normalize="columns").round(3)'''),
        code('''pd.crosstab(labelled["mood"], labelled["channel"], normalize="columns").round(3)'''),
        code('''pd.crosstab(labelled["voice"], labelled["channel"], normalize="columns").round(3)'''),
        md("""
## Phase 5: where it stands

- [x] Codebook rules for theme, mood and voice, English and Pidgin (`config/codebook.yaml`)
- [x] Every post labelled (`posts_labelled.parquet`)
- [x] Agreement measured on a fresh, untouched test: theme 69%, mood 77%, voice 88%
- [x] Theme agreement: 69% on the fresh test, below the 80% target. Accepted by Freedom
  (1 Dec 2026) rather than pay for a model-based labeller. Theme charts carry the 69%
  in their "Under the hood" note, and theme shares are described as approximate.
"""),
    ]


def nb06():
    return [
        md("""
# 06 · Money claims and app mentions

When people state numbers ("730k at 20%, getting 4k a month"), phase 6 pulls them
out: the amount, the interest, the period, any rate stated, the app or bank, the
product, and what kind of claim it is (got, was promised, asking, complaint, other).
An **implied rate** (the yearly return the numbers add up to) is worked out only
when the amount, the interest and the period are all stated.

**These are claims, not facts.** Users say them. Nobody's account was checked, no
app is judged, and none of this is investment advice.

*This notebook makes no API calls. It shows counts and rates only: no post text,
no usernames.*
"""),
        code(SETUP),
        code('''claims = pd.read_csv(ROOT / "data" / "processed" / "money_claims.csv")
mentions = pd.read_csv(ROOT / "data" / "processed" / "app_mentions.csv")
print(len(claims), "claims |", len(mentions), "app mentions")'''),
        md("""
## Step 1 · The worked example from the brief

730k earning 4k a month is 4,000 × 12 ÷ 730,000 = **6.6% a year**, not the 20%
advertised. `tests/test_claims.py` checks this sum.
"""),
        code('''from pipeline.claims import implied_rate, parse_claim
print(implied_rate(730_000, 4_000, "month"), "% a year")
{k: v for k, v in parse_claim("I put 730k in piggyvest at 20% and I'm getting 4k every month").items() if v not in ("", None)}'''),
        md("""
## Step 2 · What was found

Only comments, replies and Reddit posts count (what people say, not creators' titles).
A post counts as a claim when it states a naira amount or a rate *and* talks about
returns, a savings or investment product, or a named app.
"""),
        code('''pd.crosstab(claims["kind"], claims["channel"], margins=True)'''),
        code('''pd.Series({"with a stated rate": int(claims["rate_stated"].notna().sum()),
           "with amount + interest + period (implied rate)": int(claims["implied_rate_pa"].notna().sum())}).to_frame("claims")'''),
        md("""
People state **rates** far more often than full sums: only a handful of posts give
the amount, the interest and the period together. So the comparison in phase 7 will
use stated rates, not implied ones.
"""),
        code('''r = claims[claims["rate_stated"].notna()]
r.groupby("product")["rate_stated"].agg(["count", "median", "min", "max"]).sort_values("count", ascending=False)'''),
        code('''claims.groupby("month").size().to_frame("claims")'''),
        md("""
## Step 3 · Checked by hand

**Round 1** (first parser): 14 of 50 claims fully right, an error rate of **72%**.
Income and savings were read as interest ("I make 400k, save 70k" became a 210%
return), non-money percentages were read as rates, and ages as amounts.
The parser was rewritten (interest and principal need their own words; rates need
returns words nearby; tax, fees and inflation are not returns).

**Round 2** (new parser, 50 claims not seen in round 1): the honest number.
"""),
        code('''r1 = pd.read_csv(ROOT / "data" / "labels" / "claims_check_round1.csv")
r2 = pd.read_csv(ROOT / "data" / "labels" / "claims_check_round2.csv")
pd.DataFrame([{"round": 1, "checked": len(r1), "fully right": int(r1["correct"].sum()), "error rate": round(1 - r1["correct"].mean(), 2)},
              {"round": 2, "checked": len(r2), "fully right": int(r2["correct"].sum()), "error rate": round(1 - r2["correct"].mean(), 2)}])'''),
        code('''r2["error_field"].fillna("").replace("", "none (right)").value_counts().to_frame("round 2 claims")'''),
        md("""
**Round 2 error rate: 46%** of claims have at least one field wrong. Most of that is
the *kind* (got, asking, complaint...): 30% wrong. The numbers hold up better: 16% of
claims have a wrong amount, rate or app, or are not money claims at all. So: use the
amounts and rates, treat the kind as rough.

## Step 4 · App mentions

Every comment, reply or Reddit post naming an app or bank, with a stance: trust
question, complaint, switching, praise, or a plain mention. Users' words, never our
verdict on any app.
"""),
        code('''t = mentions.pivot_table(index="app", columns="stance", values="post_id", aggfunc="count", fill_value=0)
t.assign(total=t.sum(axis=1)).sort_values("total", ascending=False).head(15)'''),
        code('''top = mentions["app"].value_counts().head(6).index
mentions[mentions["app"].isin(top)].pivot_table(index="app", columns="month", values="post_id", aggfunc="count", fill_value=0)'''),
        md("""
## Phase 6: where it stands

- [x] `money_claims.csv`: 109 claims (users say), 77 with a stated rate, 5 with an implied rate
- [x] Worked example tested: 730k and 4k a month is about 6.6% a year
- [x] 50 claims checked by hand, twice; round 2 error rate 46% (16% on the numbers)
- [x] App mentions by app, month and stance
- [ ] App rates table (`data/manual/app_rates.csv`): waiting for the agreed app list
"""),
    ]


def nb07():
    img = lambda name: code(f'Image(filename=str(ROOT / "exports" / "{name}.png"), width=900)')
    return [
        md("""
# 07 · Compare with reality, and explore

Phase 7 sets the talk against the economy: the dollar talk against the naira rate,
food talk against food inflation, and the rates people quote against what apps
advertise and against inflation. Then it follows the data further: what people
worry about, what they believe, who is advising, which apps they name, and which
comments get liked.

We describe; we never claim cause. Every chart in `exports/` has a CSV of its
numbers beside it.

*This notebook makes no API calls. It shows counts, shares and rates only: no post
text, no usernames.*
"""),
        code(SETUP + "\nfrom IPython.display import Image"),
        md("""
## Step 1 · The economy data

Reused from (+234) Money Matters with its own cleaning code, run on its raw CBN files
(`pipeline/economy.py`). Every value matches Money Matters' panel for January 2025 to
September 2026; its raw files add October inflation and November exchange rates.

The exchange rate is the **official** CBN rate. The street (parallel) rate is not in
this data.
"""),
        code('''econ = pd.read_csv(ROOT / "data" / "economy" / "economy_monthly.csv")
econ[econ["month"] >= "2026-05"]'''),
        md("## Step 2 · Dollar talk and the naira"),
        code('''m = pd.read_csv(ROOT / "data" / "processed" / "monthly_talk.csv")
m[["month", "posts", "dollar_posts", "dollar_share", "dollar_share_reddit", "dollar_share_tiktok", "dollar_share_youtube", "usd_ngn"]]'''),
        img("p7_01_dollar_talk_vs_naira"),
        md("""
Dollar talk is a keyword measure (dollar, USD, exchange rate, black market, "naira
don fall"...), so it does not depend on the 69%-agreement theme labels. Two panels
share one time axis rather than putting two scales on one chart.

## Step 3 · Food talk and food inflation
"""),
        img("p7_02_food_talk_vs_food_inflation"),
        md("""
Money Matters has food *inflation*, not prices of single foods, so that is what the
chart uses. Much TikTok food talk sits under foodstuff sellers' ads.

## Step 4 · Rates people quote, rates apps advertise

`data/manual/app_rates.csv` holds the 8 agreed products, seen on 1 Dec 2026. Five have
a figure; OPay OWealth, Cowrywise and the big-bank fixed deposit publish none that
could be read, so the CBN's average 12-month deposit rate stands in as the bank
baseline. Two of the five are past fund returns, not advertised rates, and PalmPay's
comes from a news report: the `conditions` column says so for each.
"""),
        code('''pd.read_csv(ROOT / "data" / "manual" / "app_rates.csv")[["app", "product", "advertised_rate_pa", "source_type"]]'''),
        code('''r = pd.read_csv(ROOT / "data" / "processed" / "rates_compared.csv")
r.groupby("group")["rate"].describe()[["count", "50%", "min", "max"]]'''),
        img("p7_03_rates_users_vs_advertised"),
        md("""
Users' rates are claims (about 1 in 6 parsed claims has a wrong number, phase 6), and
many are questions or hopes ("which fund pays 30%?"), so the spread is wide.

## Step 5 · What people worry about (sub-question 2)
"""),
        code('''pd.read_csv(ROOT / "data" / "processed" / "explore_worries_rank_by_month.csv", index_col=0)'''),
        img("p7_04_worries_ranked"),
        md("## Step 6 · What people believe (sub-question 3)"),
        code('''pd.read_csv(ROOT / "data" / "processed" / "explore_beliefs_by_month.csv", index_col=0)'''),
        img("p7_05_beliefs"),
        md("""
Beliefs are rarely spelled out word for word: the phrase lists find only a few dozen
statements in 12,099 posts. Treat this chart as a sketch, not a ranking.

## Step 7 · What people are doing with their money (sub-question 1)
"""),
        img("p7_06_themes_by_channel"),
        md("## Step 8 · How they feel"),
        img("p7_07_mood_by_channel"),
        md("## Step 9 · Who is advising (sub-question 5)"),
        code('''pd.read_csv(ROOT / "data" / "processed" / "explore_voices.csv")'''),
        img("p7_08_who_is_advising"),
        code('''pd.read_csv(ROOT / "data" / "processed" / "explore_scams.csv", index_col=0)'''),
        md("""
Scam talk counts both promises ("double your money", "pays daily") and warnings
("ponzi", "scam", "CBEX crashed"). Warnings far outnumber promises in the comments.

## Step 10 · Apps people name
"""),
        img("p7_09_app_mentions"),
        md("## Step 11 · Which comments get liked"),
        code('''pd.read_csv(ROOT / "data" / "processed" / "explore_engagement_by_theme.csv", index_col=0)'''),
        img("p7_10_likes_by_theme"),
        md("""
Total likes were tried first and dropped: one comment holds 71% of all likes on
politics comments, so totals measure viral comments, not themes. The share of comments
that reach 5 likes is not swung by a single post. Reddit is left out: it counts upvote
score, not likes.

## Step 12 · How we used each platform
"""),
        code('''pd.read_csv(ROOT / "data" / "processed" / "platforms_credits.csv", index_col=0)'''),
        img("p7_11_what_we_collected"),
        img("p7_12_credits_by_platform"),
        md("## Step 13 · How Nigerians use each platform for money talk"),
        code('''pd.read_csv(ROOT / "data" / "processed" / "platforms_profile.csv", index_col=0)'''),
        img("p7_13_platform_profile"),
        md("""
## Step 14 · Which findings are solid

`pipeline/findings.py` computes every headline finding from the tables above and rates
it: **solid** (direct count, keyword measure or official data, n of 300 or more),
**indicative** (leans on the rule labels, or a modest n) or **weak** (small n, the
rough claim type, numbers that are not comparable, or a result carried by a few
videos). Two checks run on the big ones: does the result survive without the busiest
thread, and is it carried by a single viral comment?
"""),
        code('''f = pd.read_csv(ROOT / "data" / "processed" / "findings_ranked.csv")
pd.set_option("display.max_colwidth", 400)
f[["strength", "id", "finding", "n", "why"]]'''),
        code('''pd.read_csv(ROOT / "data" / "processed" / "explore_theme_concentration.csv", index_col=0)'''),
        md("""
## Phase 7: where it stands

- [x] Economy data reused from Money Matters, checked against its panel, extended to Nov 2026
- [x] App rates table for the 8 agreed products (5 with a figure)
- [x] Dollar talk vs the official naira rate; food talk vs food inflation; quoted vs advertised rates
- [x] Worries, beliefs, themes by channel, mood, voices with the promoter range, app stances, likes
- [x] Every chart in `exports/` with its numbers as CSV
- [x] Every chart has a legend; platform charts (collected, credits, profile)
- [x] Findings ranked solid / indicative / weak (`exports/findings_pack/findings_ranked.csv`)
"""),
    ]


def nb08():
    img = lambda name: code(f'Image(filename=str(ROOT / "exports" / "{name}.png"), width=900)')
    return [
        md("""
# 08 · Story: the findings pack and the article structure

Phase 8 turns the tables into what the article needs: the charts in story order, the
findings ranked by strength, every number as data, the "Under the hood" notes and a
glossary. `src/story.py` builds all of it and writes the article structure into the
findings pack (`story_numbers.md`), so every number the README uses comes from code.

*This notebook makes no API calls. It shows numbers and charts only: no post text, no
usernames.*
"""),
        code(SETUP + "\nfrom IPython.display import Image\nnums = json.loads((ROOT / 'exports' / 'findings_pack' / 'numbers.json').read_text(encoding='utf-8'))"),
        md("""
## Step 1 · Ada, the saver

Ada is an illustration, not a real person: 27, Lagos, about ₦250,000 a month, wanting to
protect ₦50,000 a month. The chart shows what a year adds to the ₦600,000 she pays in at
each rate, against what she needs just to keep up with inflation. The bars start at
zero, so the differences are not exaggerated. Rates change, "up to" and past-return
figures are not promises, tax is not counted, and none of this is advice.
"""),
        code('''pd.DataFrame(nums["ada"]["options"])'''),
        code('''print("needed to keep up with prices:", f"₦{nums['ada']['keep_up_value']:,}", f"({nums['ada']['inflation']}% inflation, {nums['ada']['inflation_month']})")'''),
        img("p8_01_ada_options"),
        md("""
## Step 2 · What saving in dollars did, June to November

₦50,000 a month turned into dollars at each month's official average rate, valued at
November's rate, against a 12-month deposit at the CBN average. The street rate is not
in this data, and fees are not counted.
"""),
        code('''pd.Series(nums["dollar_test"]).to_frame("value")'''),
        md("""
## Step 3 · Findings, ranked by how far they can be trusted

From `pipeline/findings.py`: solid findings lead, indicative ones carry their caveat,
weak ones are a sketch at most.
"""),
        code('''f = pd.read_csv(ROOT / "exports" / "findings_pack" / "findings_ranked.csv")
pd.set_option("display.max_colwidth", 400)
f.groupby("strength").size().to_frame("findings")'''),
        code('''f[["strength", "id", "finding", "n"]]'''),
        md("## Step 4 · The findings pack"),
        code('''for p in sorted((ROOT / "exports" / "findings_pack").rglob("*")):
    if p.is_file():
        print(p.relative_to(ROOT / "exports" / "findings_pack"))'''),
        code('''print((ROOT / "exports" / "findings_pack" / "under_the_hood.md").read_text(encoding="utf-8"))'''),
        md("""
## Step 5 · The story numbers

Seven beats, each with a plain question, one main chart and an "Under the hood" note.
`src/story.py` writes every number for them into `exports/findings_pack/story_numbers.md`;
the README is written by hand from these, and every number in it is checked against them.
"""),
        code('''story = (ROOT / "exports" / "findings_pack" / "story_numbers.md").read_text(encoding="utf-8")
print("\\n".join(l for l in story.splitlines() if l.startswith("## ") or l.startswith("**")))'''),
        md("""
## Step 6 · Checks before calling the phase done (CLAUDE.md 12)

The dry run plans calls without making any; validation checks every row and every shared
table for usernames, phone numbers and emails; credits match the pull log.
"""),
        code('run("pipeline/run_all.py", "--dry-run")'),
        code('run("-m", "pipeline.validate")'),
        code('''print("credits used (pull log):", int(log["credits"].sum()), "| credits left after the last call:", log["credits_left"].iloc[-1])'''),
        code('''a = pd.read_csv(ROOT / "data" / "processed" / "label_agreement.csv")
print(a[a["set"] == "fresh test (96)"].to_string(index=False))
print("money claims hand check, round 2 error rate:", nums["claims"]["hand_check_error_rate"],
      "| wrong number or not a claim:", nums["claims"]["hand_check_number_error_rate"])'''),
        md("""
## Phase 8: done

- [x] Findings pack in `exports/findings_pack/`: charts in beat order, ranked findings, numbers, traps, glossary
- [x] Ada chart (beat 1) and the dollar test (beat 4), from official data and app rates
- [x] Story numbers written by code (`story_numbers.md`); the README is checked against them
- [x] `run_all.py --build` rebuilds phases 4 to 8 from the raw files with no API calls
- [x] Dry run makes no calls; validation passes; agreement and claim error rates printed
"""),
    ]


NOTEBOOKS = {"01": ("01_foundations.ipynb", nb01), "02": ("02_collect.ipynb", nb02),
             "03": ("03_comments_transcripts.ipynb", nb03), "04": ("04_clean.ipynb", nb04),
             "05": ("05_label.ipynb", nb05), "06": ("06_claims.ipynb", nb06), "07": ("07_compare.ipynb", nb07),
             "08": ("08_story.ipynb", nb08)}


def build(key: str) -> None:
    name, cells_fn = NOTEBOOKS[key]
    nb = nbf.v4.new_notebook()
    nb.cells = cells_fn()
    nb.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
    ExecutePreprocessor(timeout=300, kernel_name="python3").preprocess(nb, {"metadata": {"path": str(HERE)}})
    nbf.write(nb, HERE / name)
    print("built", name)


if __name__ == "__main__":
    for k in (sys.argv[1:] or NOTEBOOKS):
        build(k)
