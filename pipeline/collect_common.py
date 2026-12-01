"""Shared helpers for the collectors: search words, the period, and capped paging.

Collectors never call the API directly: every request goes through client.call().
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

import yaml

ROOT = Path(__file__).resolve().parents[1]
SEARCH_WORDS_PATH = ROOT / "config" / "search_words.yaml"


def load_search_words(path: Path = SEARCH_WORDS_PATH) -> dict:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def video_search_words(words: dict) -> list[tuple[str, str]]:
    """(group, word) pairs for TikTok and YouTube: every group except 'reddit'."""
    out = []
    for group, forms in words.items():
        if group in ("reddit", "tiktok_rewords") or not isinstance(forms, dict):
            continue
        for lang in ("english", "pidgin"):
            for w in forms.get(lang) or []:
                out.append((group, w))
    return out


def period_window(settings: dict) -> tuple[str, str]:
    return (f"{settings['period']['start']}T00:00:00Z",
            f"{settings['period']['end']}T23:59:59Z")


def paginate(client, endpoint: str, base_params: dict, *, target: str, note: str,
             next_params: Callable[[Any], dict | None], slug: str | None = None,
             log_base: dict | None = None, max_pages: int | None = None) -> list:
    """Call page 1, then follow the API's own cursor up to max_pages_per_target.

    Stops early when a page fails, comes back empty or has no next cursor.
    In a dry run there is no response, so it plans the worst case (all pages).
    Skips a target already finished in an earlier run, and stops the run before
    starting a target whose pages might not fit under the request cap (so no
    target is left half-collected). `log_base` replaces `base_params` in the pull
    log when a parameter holds a username.
    """
    from pipeline.client import RequestCapReached

    results = []
    pages = min(max_pages or client.max_pages, client.max_pages)
    if client.is_done(endpoint, target):   # already collected in an earlier run
        return results
    if not client.dry_run and client.requests_made + pages > client.max_requests:
        raise RequestCapReached(
            f"Stopping before {target}: {pages} more pages might not fit under "
            f"max_requests_per_run={client.max_requests}. Run again to continue.")
    params = dict(base_params)
    logp = dict(log_base) if log_base is not None else None
    for page in range(1, pages + 1):
        r = client.call(endpoint, params, target=target, page=page, note=note, slug=slug,
                        log_params=logp)
        results.append(r)
        if client.dry_run:
            nxt = {"cursor": f"<from page {page}>"}
        else:
            if not r.ok or r.items == 0:
                break
            nxt = next_params(r.body)
        if not nxt:
            break
        params = {**base_params, **nxt}
        if logp is not None:
            logp = {**log_base, **nxt}
    return results
