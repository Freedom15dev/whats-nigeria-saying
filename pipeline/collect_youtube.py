"""YouTube collection.

Phase 2: video lists for every search word (youtubeSearch, type=videos, since/until).
Dates are derived from "x months ago", so they are month-level only.
Comments and transcripts come in phase 3.
"""

from __future__ import annotations

from pipeline.collect_common import paginate, period_window, video_search_words


def _next(body: dict) -> dict | None:
    tok = body.get("continuationToken")
    return {"continuationToken": tok} if tok else None


def collect_search(client, settings: dict, words: dict) -> list:
    since, until = period_window(settings)
    results = []
    for group, word in video_search_words(words):
        base = {"query": word, "type": "videos", "region": "NG", "since": since, "until": until}
        results += paginate(client, "youtubeSearch", base, target=word,
                            note=f"search group={group}", next_params=_next)
    return results


# ---- phase 3: exact dates, comments and transcripts ------------------------------

def _watch(video_id: str) -> str:
    return f"https://www.youtube.com/watch?v={video_id}"


def collect_dates(client, settings: dict, candidates) -> list:
    """Exact publish dates (youtubeVideo) for the selection candidates."""
    results = []
    for row in candidates.itertuples():
        results += paginate(client, "youtubeVideo", {"url": _watch(row.item_id)},
                            target=str(row.item_id),
                            note=f"exact date; approx month={row.month}",
                            next_params=lambda b: None, max_pages=1)
    return results


def collect_comments(client, settings: dict, selected) -> list:
    since, until = period_window(settings)
    results = []
    for row in selected[selected["channel"] == "youtube"].itertuples():
        results += paginate(client, "youtubeVideoComments",
                            {"url": _watch(row.item_id), "order": "top",
                             "since": since, "until": until},
                            target=str(row.item_id),
                            note=f"top10 month={row.month} rank={row.rank}", next_params=_next)
    return results


def collect_transcripts(client, settings: dict, selected) -> list:
    results = []
    for row in selected[selected["channel"] == "youtube"].itertuples():
        results += paginate(client, "youtubeVideoTranscript", {"url": _watch(row.item_id)},
                            target=str(row.item_id),
                            note=f"top10 month={row.month} rank={row.rank}",
                            next_params=lambda b: None, max_pages=1)
    return results
