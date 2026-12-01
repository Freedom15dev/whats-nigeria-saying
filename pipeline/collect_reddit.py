"""Reddit collection.

Phase 2: find money threads.
- r/Nigeria: single money words, searched in posts, sorted by comment count, in our dates.
- r/investnaira: the subreddit's own posts (new, and top of the year), in our dates.
Whole threads (redditGetComments) come in phase 3.
"""

from __future__ import annotations

from pipeline.collect_common import paginate, period_window


def _next_search(body: dict) -> dict | None:
    cur = body.get("cursor")
    return {"cursor": cur} if cur else None


def _next_posts(body: dict) -> dict | None:
    after = body.get("after")
    return {"after": after} if after else None


def collect_threads(client, settings: dict, words: dict) -> list:
    since, until = period_window(settings)
    cfg = words["reddit"]
    results = []
    sub = cfg["search_subreddit"]
    for word in cfg["search_words"]:
        base = {"subreddit": sub, "query": word, "sections": "posts", "sort": "comments",
                "timeframe": "year", "since": since, "until": until}
        results += paginate(client, "redditSubredditSearch", base, target=f"r/{sub} {word}",
                            note="search group=reddit_search", next_params=_next_search)
    for spec in cfg["whole_subreddits"]:
        base = {"subreddit": spec["subreddit"], "sort": spec["sort"], "since": since, "until": until}
        if spec.get("timeframe"):
            base["timeframe"] = spec["timeframe"]
        results += paginate(client, "redditPosts", base,
                            target=f"r/{spec['subreddit']} {spec['sort']}",
                            note="search group=reddit_whole_sub", next_params=_next_posts)
    return results


# ---- phase 3: whole threads of the selected posts ------------------------------

def _next_thread(body: dict) -> dict | None:
    more = body.get("more") or {}
    cur = more.get("cursor") if isinstance(more, dict) else None
    return {"cursor": cur} if cur and more.get("has_more", True) else None


def collect_comments(client, settings: dict, selected) -> list:
    results = []
    for row in selected[selected["channel"] == "reddit"].itertuples():
        url = f"https://www.reddit.com{row.permalink}"
        results += paginate(client, "redditGetComments", {"url": url, "sort": "top"},
                            target=str(row.item_id),
                            note=f"top10 month={row.month} rank={row.rank}",
                            next_params=_next_thread)
    return results
