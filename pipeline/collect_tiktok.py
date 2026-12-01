"""TikTok collection.

Phase 2: video lists for every search word (tiktokSearchKeyword, since/until sent,
region=NG as a preference only). Comments and transcripts come in phase 3.
"""

from __future__ import annotations

from pipeline.collect_common import paginate, period_window, video_search_words


def _next(body: dict) -> dict | None:
    if body.get("has_more") and body.get("cursor") not in (None, "") and body.get("search_id"):
        return {"cursor": body["cursor"], "search_id": body["search_id"]}
    return None


def collect_search(client, settings: dict, words: dict) -> list:
    since, until = period_window(settings)
    results = []
    for group, word in video_search_words(words):
        base = {"query": word, "region": "NG", "since": since, "until": until}
        results += paginate(client, "tiktokSearchKeyword", base, target=word,
                            note=f"search group={group}", next_params=_next)
    return results


def collect_rewords(client, settings: dict, words: dict) -> list:
    """Second pass: reworded searches, each tagged with the group of the word it replaces."""
    since, until = period_window(settings)
    group_of = {w: g for g, w in video_search_words(words)}
    results = []
    for kind, mapping in words["tiktok_rewords"].items():
        for old, new_words in mapping.items():
            for new in ([new_words] if isinstance(new_words, str) else new_words):
                base = {"query": new, "region": "NG", "since": since, "until": until}
                results += paginate(client, "tiktokSearchKeyword", base, target=new,
                                    note=f"search group={group_of.get(old, 'other')}; reword={kind} of '{old}'",
                                    next_params=_next)
    return results


# ---- phase 3: comments and transcripts of the selected videos -----------------

def _tiktok_links() -> dict[str, str]:
    """video id -> full TikTok link. The link holds the creator's username, so it is
    built here from raw files and sent only to the API and the raw file."""
    import json
    from pipeline.client import RAW_DIR
    links = {}
    for p in (RAW_DIR / "tiktok").glob("*_tiktokSearchKeyword_*.json"):
        body = json.loads(p.read_text(encoding="utf-8")).get("body") or {}
        for it in body.get("item_list") or []:
            user = (it.get("author") or {}).get("uniqueId")
            if user:
                links[str(it["id"])] = f"https://www.tiktok.com/@{user}/video/{it['id']}"
    return links


def _clean_link(video_id: str) -> str:
    return f"https://www.tiktok.com/video/{video_id}"


def _next_comments(body: dict) -> dict | None:
    if body.get("has_more") and body.get("cursor") not in (None, ""):
        return {"cursor": body["cursor"]}
    return None


def collect_comments(client, settings: dict, selected) -> list:
    since, until = period_window(settings)
    links = _tiktok_links()
    results = []
    for row in selected[selected["channel"] == "tiktok"].itertuples():
        vid = str(row.item_id)
        url = links.get(vid, _clean_link(vid))
        results += paginate(client, "tiktokVideoComments",
                            {"url": url, "since": since, "until": until}, target=vid,
                            note=f"top10 month={row.month} rank={row.rank}",
                            next_params=_next_comments,
                            log_base={"url": _clean_link(vid), "since": since, "until": until})
    return results


def collect_transcripts(client, settings: dict, selected) -> list:
    links = _tiktok_links()
    results = []
    for row in selected[selected["channel"] == "tiktok"].itertuples():
        vid = str(row.item_id)
        results += paginate(client, "tiktokVideoTranscript",
                            {"url": links.get(vid, _clean_link(vid))}, target=vid,
                            note=f"top10 month={row.month} rank={row.rank}",
                            next_params=lambda b: None, max_pages=1,
                            log_base={"url": _clean_link(vid)})
    return results
