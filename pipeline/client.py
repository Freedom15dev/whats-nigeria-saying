"""Scrape Atlas client. The ONLY module in this project that calls the API.

Rules it enforces (CLAUDE.md section 4.1):
- reads SCRAPEATLAS_API_KEY from .env and never prints, logs or saves it;
- before every request: checks the per-run request cap, the total credit budget
  (credits already in docs/pull_log.csv + this call) and the page limit;
- one request at a time (plain blocking calls, no threads);
- retries a failed request ONCE at most, only for transient failures, after
  waiting the `retry-after` seconds the API gives. Never loops;
- saves every raw response under data/raw/<channel>/ (never overwrites one);
- writes one docs/pull_log.csv row per HTTP request, retries included.

Dry-run mode builds the same plan (same cap and budget checks) but makes no
request, needs no key, and writes nothing.

REST details come from https://scrapeatlas.com/docs (read 30 Nov 2026).
"""

from __future__ import annotations

import csv
import json
import os
import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Mapping

ROOT = Path(__file__).resolve().parents[1]
SETTINGS_PATH = ROOT / "config" / "settings.json"
PULL_LOG_PATH = ROOT / "docs" / "pull_log.csv"
RAW_DIR = ROOT / "data" / "raw"
ENV_PATH = ROOT / ".env"

PULL_LOG_COLUMNS = [
    "date_utc", "channel", "endpoint", "query_or_target", "params", "status",
    "items", "credits", "credits_left", "raw_file", "note",
]


@dataclass(frozen=True)
class Endpoint:
    name: str      # the MCP tool name, used everywhere in this project
    channel: str
    path: str      # REST path on api.scrapeatlas.com
    credits: int   # expected cost of a successful call (used for budget checks)


# X (twitterSearchPosts) is deliberately absent: it is out of scope (CLAUDE.md 2).
ENDPOINTS: dict[str, Endpoint] = {e.name: e for e in [
    Endpoint("tiktokSearchKeyword", "tiktok", "/v1/tiktok/search/keyword", 1),
    Endpoint("tiktokVideoComments", "tiktok", "/v1/tiktok/video/comments", 1),
    Endpoint("tiktokVideoTranscript", "tiktok", "/v1/tiktok/video/transcript", 1),
    Endpoint("youtubeSearch", "youtube", "/v1/youtube/search", 1),
    Endpoint("youtubeVideoComments", "youtube", "/v1/youtube/video/comments", 1),
    Endpoint("youtubeVideoTranscript", "youtube", "/v1/youtube/video/transcript", 1),
    Endpoint("youtubeVideo", "youtube", "/v1/youtube/video", 1),
    Endpoint("redditPosts", "reddit", "/v1/reddit/subreddit", 1),
    Endpoint("redditSubredditSearch", "reddit", "/v1/reddit/subreddit/search", 1),
    Endpoint("redditGetComments", "reddit", "/v1/reddit/post/comments", 1),
]}

# Failures worth one retry. Everything else (400, 401, 402, 403, 404) is final.
TRANSIENT_HTTP = {429, 500, 502, 503, 504}
TRANSIENT_CODES = {"upstream_rate_limited", "upstream_challenged", "upstream_error",
                   "timeout", "busy", "network_error"}
# Failure codes that say the page itself can't be fetched: never retried, and
# counted as finished so later runs skip them, whatever the HTTP status.
PERMANENT_CODES = {"unsupported_page", "restricted_page", "not_found", "invalid_request"}


class ClientStop(RuntimeError):
    """A safety limit stopped the run. No request was made."""


class RequestCapReached(ClientStop):
    pass


class BudgetExceeded(ClientStop):
    pass


class PageLimitReached(ClientStop):
    pass


@dataclass
class CallResult:
    endpoint: str
    target: str
    params: dict
    http_status: int | None
    status: str                 # body.status: success / partial / failed
    coverage: Any
    items: int
    credits: int
    credits_left: str
    raw_file: str
    attempts: int
    body: Any = field(repr=False, default=None)
    retry_after: Any = None     # from the retry-after header, if the API sent one

    @property
    def ok(self) -> bool:
        return self.status in ("success", "partial")


def load_settings(path: Path = SETTINGS_PATH) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _load_api_key() -> str | None:
    """Read the key without printing it, and without touching os.environ."""
    from dotenv import dotenv_values

    if ENV_PATH.exists():
        value = dotenv_values(ENV_PATH).get("SCRAPEATLAS_API_KEY")
        if value:
            return value
    return os.environ.get("SCRAPEATLAS_API_KEY") or None


def slugify(text: str, max_len: int = 60) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", str(text).lower()).strip("-")
    return slug[:max_len].strip("-") or "item"


def format_params(params: Mapping[str, Any]) -> str:
    parts = []
    for k, v in params.items():
        v = str(v)
        if len(v) > 40:
            v = v[:37] + "..."
        parts.append(f"{k}={v}")
    return " ".join(parts)


def count_items(body: Any) -> int:
    """How many items a response holds: transcript = 1, else the top-level lists."""
    if not isinstance(body, dict):
        return 0
    if "transcript" in body:
        return 1 if body.get("transcript") else 0
    return sum(len(v) for v in body.values()
               if isinstance(v, list) and (not v or isinstance(v[0], dict)))


PHASE_NOTE = re.compile(r"^phase (\d+)\b")


def read_credits_used(pull_log_path: Path = PULL_LOG_PATH, phase: int | None = None) -> int:
    """Credits in the pull log; with `phase`, only rows whose note starts 'phase <n>'."""
    if not Path(pull_log_path).exists():
        return 0
    total = 0
    with open(pull_log_path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if phase is not None:
                m = PHASE_NOTE.match(row.get("note") or "")
                if not m or int(m.group(1)) != phase:
                    continue
            try:
                total += int(float(row.get("credits") or 0))
            except ValueError:
                pass
    return total


class ScrapeAtlasClient:
    def __init__(
        self,
        *,
        dry_run: bool = False,
        settings_path: Path = SETTINGS_PATH,
        pull_log_path: Path = PULL_LOG_PATH,
        raw_dir: Path = RAW_DIR,
        api_key: str | None = None,
        session: Any = None,
        sleep: Callable[[float], None] = time.sleep,
        now: Callable[[], datetime] | None = None,
        endpoints: Mapping[str, Endpoint] = ENDPOINTS,
        phase: int | None = None,
    ):
        self.settings = load_settings(settings_path)
        self.dry_run = dry_run
        self.pull_log_path = Path(pull_log_path)
        self.raw_dir = Path(raw_dir)
        self.sleep = sleep
        self.now = now or (lambda: datetime.now(timezone.utc))
        self.endpoints = dict(endpoints)

        self.max_requests = int(self.settings["max_requests_per_run"])
        self.max_pages = int(self.settings["max_pages_per_target"])
        self.budget = int(self.settings["total_credit_budget"])
        self.phase = phase
        phase_budgets = self.settings.get("phase_budgets", {})
        self.phase_budget = (int(phase_budgets[str(phase)])
                             if phase is not None and str(phase) in phase_budgets else None)
        api = self.settings["api"]
        self.base_url = api["base_url"].rstrip("/")
        self.auth_header = api.get("auth_header", "x-api-key")
        self.timeout = float(api.get("request_timeout_seconds", 60))
        self.default_wait = float(api.get("default_retry_wait_seconds", 10))
        self.max_wait = float(api.get("max_retry_wait_seconds", 120))

        self.requests_made = 0
        self.history: list[CallResult] = []   # every live attempt this run, retries included
        self.planned: list[dict] = []
        self._planned_credits = 0

        if dry_run:
            self._api_key = None
            self.session = None
        else:
            self._api_key = api_key or _load_api_key()
            if not self._api_key:
                raise ClientStop("SCRAPEATLAS_API_KEY is missing from .env")
            if session is None:
                import requests
                session = requests.Session()
            self.session = session

    def __repr__(self) -> str:  # never show the key
        mode = "dry-run" if self.dry_run else "live"
        return f"<ScrapeAtlasClient {mode} requests_made={self.requests_made}>"

    # ---- resuming -----------------------------------------------------------
    def is_done(self, endpoint: str, target: str) -> bool:
        """True when the pull log already holds this endpoint + target as finished:
        a success/partial, or a permanent refusal (HTTP 4xx other than 429).
        Lets a run stopped by the request cap be run again without repeating calls."""
        if not self.pull_log_path.exists():
            return False
        with open(self.pull_log_path, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                if row.get("endpoint") != endpoint or row.get("query_or_target") != target:
                    continue
                if (row.get("note") or "").startswith("[30 Nov test"):
                    continue   # the MCP tests don't count as collected
                if row.get("status") in ("success", "partial"):
                    return True
                m = re.search(r"http=(\d+)", row.get("note") or "")
                if m and 400 <= int(m.group(1)) < 500 and int(m.group(1)) != 429:
                    return True
                f = re.search(r"failure=(\w+)", row.get("note") or "")
                if f and f.group(1) in PERMANENT_CODES:
                    return True
        return False

    # ---- limits -------------------------------------------------------------
    def credits_used(self) -> int:
        """Credits in the pull log (all runs so far) plus anything planned in a dry run."""
        return read_credits_used(self.pull_log_path) + self._planned_credits

    def _check_limits(self, ep: Endpoint) -> None:
        if self.requests_made >= self.max_requests:
            raise RequestCapReached(
                f"Request cap reached: {self.requests_made} of max_requests_per_run="
                f"{self.max_requests}. Stopping before {ep.name}.")
        used = self.credits_used()
        if used + ep.credits > self.budget:
            raise BudgetExceeded(
                f"Credit budget: {used} used + {ep.credits} for {ep.name} would pass "
                f"total_credit_budget={self.budget}. Stopping.")
        if self.phase_budget is not None:
            used_phase = read_credits_used(self.pull_log_path, self.phase) + self._planned_credits
            if used_phase + ep.credits > self.phase_budget:
                raise BudgetExceeded(
                    f"Phase {self.phase} budget: {used_phase} used + {ep.credits} for {ep.name} "
                    f"would pass {self.phase_budget}. Stopping.")

    # ---- the one public call --------------------------------------------------
    def call(self, endpoint: str, params: Mapping[str, Any], *, target: str,
             page: int = 1, note: str = "", slug: str | None = None,
             log_params: Mapping[str, Any] | None = None) -> CallResult | dict:
        """Make one capped, logged call.

        `log_params`: what the pull log (and dry-run plan) shows instead of `params`.
        Used when a parameter holds a username, e.g. a TikTok link
        tiktok.com/@name/video/123: the real link goes to the API and the raw file
        (never committed); the committed pull log gets the cleaned version.
        """
        if endpoint not in self.endpoints:
            raise ValueError(f"Unknown or out-of-scope endpoint: {endpoint}")
        ep = self.endpoints[endpoint]
        params = dict(params)
        self._log_params = dict(log_params) if log_params is not None else None
        if page > self.max_pages:
            raise PageLimitReached(
                f"Page {page} for {target} is past max_pages_per_target={self.max_pages}.")
        self._check_limits(ep)

        if self.dry_run:
            self.requests_made += 1
            self._planned_credits += ep.credits
            plan = {"n": self.requests_made, "channel": ep.channel, "endpoint": ep.name,
                    "method": "GET", "path": ep.path, "target": target, "page": page,
                    "params": format_params(self._log_params or params), "credits": ep.credits}
            self.planned.append(plan)
            return plan

        result = self._attempt(ep, params, target, page, note, slug, attempt=1)
        if result.status == "failed" and self._is_transient(result):
            wait = self._retry_wait(result)
            if wait is None:
                return result  # API asked for a longer wait than we allow: don't chase it
            self.sleep(wait)
            self._check_limits(ep)  # the retry is a request too
            result = self._attempt(ep, params, target, page, note, slug, attempt=2)
        return result

    def plan_table(self) -> str:
        lines = [f"{'#':>3}  {'channel':<8} {'endpoint':<24} {'credits':>7}  target / params"]
        for p in self.planned:
            lines.append(f"{p['n']:>3}  {p['channel']:<8} {p['endpoint']:<24} {p['credits']:>7}  "
                         f"{p['target']} | GET {p['path']} {p['params']}")
        total = sum(p["credits"] for p in self.planned)
        logged = read_credits_used(self.pull_log_path)
        lines.append(f"Planned: {len(self.planned)} calls, {total} credits (worst case). "
                     f"Already used (pull log): {logged}. After this run: {logged + total} "
                     f"of {self.budget}.")
        if self.phase_budget is not None:
            used_phase = read_credits_used(self.pull_log_path, self.phase)
            lines.append(f"Phase {self.phase}: {used_phase} used so far + {total} planned = "
                         f"{used_phase + total} of the phase budget {self.phase_budget}.")
        return "\n".join(lines)

    # ---- internals ----------------------------------------------------------
    def _redact(self, text: str) -> str:
        if self._api_key and isinstance(text, str):
            return text.replace(self._api_key, "[redacted]")
        return text

    @staticmethod
    def _is_transient(r: CallResult) -> bool:
        code = ((r.body or {}).get("failure") or {}).get("code") if isinstance(r.body, dict) else None
        if code in PERMANENT_CODES:
            return False
        return r.http_status is None or r.http_status in TRANSIENT_HTTP or code in TRANSIENT_CODES

    def _retry_wait(self, r: CallResult) -> float | None:
        raw = r.retry_after
        try:
            wait = float(raw) if raw not in (None, "") else self.default_wait
        except (TypeError, ValueError):
            wait = self.default_wait
        wait = max(wait, 0.0)
        return None if wait > self.max_wait else wait

    def _attempt(self, ep: Endpoint, params: dict, target: str, page: int,
                 note: str, slug: str | None, attempt: int) -> CallResult:
        self.requests_made += 1
        url = self.base_url + ep.path
        headers: dict[str, str] = {}
        try:
            resp = self.session.get(
                url, params=params,
                headers={self.auth_header: self._api_key, "accept": "application/json"},
                timeout=self.timeout)
            http_status = int(resp.status_code)
            headers = {str(k).lower(): str(v) for k, v in dict(resp.headers or {}).items()}
            try:
                body = resp.json()
            except ValueError:
                body = {"status": "failed", "failure": {
                    "code": "invalid_json", "message": self._redact(str(resp.text)[:500])}}
        except Exception as exc:  # network error, timeout: no response at all
            http_status = None
            body = {"status": "failed", "failure": {
                "code": "network_error",
                "message": self._redact(f"{type(exc).__name__}: {exc}")[:500]}}

        if not isinstance(body, dict):
            body = {"status": "success" if http_status == 200 else "failed", "data": body}
        status = body.get("status") or ("success" if http_status == 200 else "failed")
        if http_status is not None and http_status >= 400:
            status = "failed"
        coverage = body.get("coverage")
        items = count_items(body)

        charged = headers.get("x-credits-charged", body.get("creditsCharged"))
        if charged not in (None, ""):
            credits = int(float(charged))
        else:  # no header: assume the full cost on success so the budget stays safe
            credits = ep.credits if status in ("success", "partial") else 0
        credits_left = str(headers.get("x-credits-remaining", body.get("creditsRemaining", "")) or "")
        retry_after = headers.get("retry-after", body.get("retryAfter"))

        stamp = self.now()
        raw_path = self._save_raw(ep, target, page, slug, attempt, stamp, {
            "httpStatus": http_status,
            "endpoint": ep.name,
            "path": ep.path,
            "params": params,
            "target": target,
            "page": page,
            "attempt": attempt,
            "fetched_at_utc": stamp.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "creditsCharged": credits,
            "creditsRemaining": credits_left,
            "retryAfter": retry_after,
            "body": body,
        })

        note_parts = [f"phase {self.phase}"] if self.phase is not None else []
        if note:
            note_parts.append(note)
        note_parts.append(f"http={http_status}")
        if isinstance(coverage, dict):
            note_parts.append(f"coverage.complete={coverage.get('complete')}")
            if coverage.get("warnings"):
                note_parts.append(f"warnings={coverage.get('warnings')}")
        elif coverage is not None:
            note_parts.append(f"coverage={coverage}")
        failure = body.get("failure")
        if isinstance(failure, dict) and failure.get("code"):
            note_parts.append(f"failure={failure.get('code')}")
        if page > 1:
            note_parts.append(f"page={page}")
        if attempt > 1:
            note_parts.append("retry 1 of 1")

        self._write_log_row({
            "date_utc": stamp.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "channel": ep.channel,
            "endpoint": ep.name,
            "query_or_target": target,
            "params": format_params(getattr(self, "_log_params", None) or params),
            "status": status,
            "items": items,
            "credits": credits,
            "credits_left": credits_left,
            "raw_file": raw_path.relative_to(self.raw_dir.parent.parent).as_posix()
                        if self.raw_dir.parent.parent in raw_path.parents else str(raw_path),
            "note": "; ".join(str(p) for p in note_parts),
        })

        result = CallResult(endpoint=ep.name, target=target, params=params,
                          http_status=http_status, status=status, coverage=coverage,
                          items=items, credits=credits, credits_left=credits_left,
                          raw_file=str(raw_path), attempts=attempt, body=body,
                          retry_after=retry_after)
        self.history.append(result)
        return result

    def _save_raw(self, ep: Endpoint, target: str, page: int, slug: str | None,
                  attempt: int, stamp: datetime, payload: dict) -> Path:
        folder = self.raw_dir / ep.channel
        folder.mkdir(parents=True, exist_ok=True)
        stem = f"{stamp:%Y-%m-%d}_{ep.name}_{slugify(slug or target)}"
        if page > 1:
            stem += f"_p{page}"
        if attempt > 1:
            stem += "_retry"
        path = folder / f"{stem}.json"
        n = 2
        while path.exists():  # raw files are never overwritten
            path = folder / f"{stem}_{n}.json"
            n += 1
        text = self._redact(json.dumps(payload, ensure_ascii=False, indent=2))
        path.write_text(text, encoding="utf-8")
        return path

    def _write_log_row(self, row: dict) -> None:
        self.pull_log_path.parent.mkdir(parents=True, exist_ok=True)
        new = not self.pull_log_path.exists() or self.pull_log_path.stat().st_size == 0
        row = {k: self._redact(str(v)) for k, v in row.items()}
        with open(self.pull_log_path, "a", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=PULL_LOG_COLUMNS)
            if new:
                w.writeheader()
            w.writerow(row)
