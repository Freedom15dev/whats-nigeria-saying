"""Client tests. The API is mocked: these make no network calls and use no credits."""

from __future__ import annotations

import csv
import json
import logging
from datetime import datetime, timezone
from pathlib import Path

import pytest

from pipeline import client as client_mod
from pipeline.client import (
    PULL_LOG_COLUMNS, BudgetExceeded, PageLimitReached, RequestCapReached,
    ScrapeAtlasClient, read_credits_used,
)

FAKE_KEY = "sa_live_TEST_SECRET_8f3k2j"
NOW = datetime(2026, 12, 1, 9, 0, 0, tzinfo=timezone.utc)


class FakeResponse:
    def __init__(self, status_code=200, body=None, headers=None, text=None):
        self.status_code = status_code
        self._body = body
        self.headers = headers or {}
        self.text = text if text is not None else json.dumps(body)

    def json(self):
        if self._body is None:
            raise ValueError("no json")
        return self._body


class FakeSession:
    """Returns queued responses in order and records every request."""

    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def get(self, url, params=None, headers=None, timeout=None):
        self.calls.append({"url": url, "params": params, "headers": headers})
        r = self.responses.pop(0) if len(self.responses) > 1 else self.responses[0]
        if isinstance(r, Exception):
            raise r
        return r


def ok_response(n_items=3, charged="1", left="50000"):
    body = {"success": True, "status": "success",
            "coverage": {"complete": True, "warnings": []},
            "item_list": [{"id": str(i), "desc": "naira"} for i in range(n_items)],
            "cursor": 10, "has_more": True}
    return FakeResponse(200, body, {"x-credits-charged": charged, "x-credits-remaining": left})


def rate_limited(retry_after="7"):
    body = {"success": False, "status": "failed",
            "failure": {"code": "upstream_rate_limited", "message": "slow down"}}
    return FakeResponse(429, body, {"retry-after": retry_after, "x-credits-charged": "0"})


@pytest.fixture
def env(tmp_path):
    """A throwaway project: settings, a seeded pull log (18 credits) and a raw dir."""
    settings = {
        "period": {"start": "2026-05-29", "end": "2026-11-29"},
        "max_requests_per_run": 100, "max_pages_per_target": 3, "total_credit_budget": 3000,
        "api": {"base_url": "https://api.example.test", "auth_header": "x-api-key",
                "request_timeout_seconds": 5, "default_retry_wait_seconds": 10,
                "max_retry_wait_seconds": 120},
    }
    log = tmp_path / "docs" / "pull_log.csv"
    log.parent.mkdir()
    with open(log, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=PULL_LOG_COLUMNS)
        w.writeheader()
        for _ in range(16):
            w.writerow({"date_utc": "2026-11-30", "channel": "tiktok", "credits": 1})
        # two X calls cost 2 each in the real seed: 14*1 + 2*2 = 18
    rows = list(csv.DictReader(open(log, encoding="utf-8")))
    rows[-1]["credits"] = 2
    rows[-2]["credits"] = 2
    with open(log, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=PULL_LOG_COLUMNS)
        w.writeheader()
        w.writerows(rows)

    def make(responses=None, sleep=None, **overrides):
        s = json.loads(json.dumps(settings))
        s.update(overrides)
        sp = tmp_path / "settings.json"
        sp.write_text(json.dumps(s), encoding="utf-8")
        dry = responses is None
        session = None if dry else FakeSession(responses)
        c = ScrapeAtlasClient(
            dry_run=dry, settings_path=sp, pull_log_path=log,
            raw_dir=tmp_path / "data" / "raw", api_key=None if dry else FAKE_KEY,
            session=session, sleep=sleep or (lambda s: None), now=lambda: NOW)
        return c, session

    make.log = log
    make.root = tmp_path
    return make


def log_rows(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


PARAMS = {"query": "naira don fall", "region": "NG"}


# ---- seed log ---------------------------------------------------------------

def test_real_seed_pull_log_has_16_test_calls_and_18_credits():
    rows = log_rows(client_mod.PULL_LOG_PATH)
    assert list(rows[0].keys()) == PULL_LOG_COLUMNS
    test_rows = [r for r in rows if r["date_utc"] == "2026-11-30"]
    assert len(test_rows) == 16
    assert sum(int(r["credits"]) for r in test_rows) == 18


# ---- the request cap ----------------------------------------------------------

def test_request_cap_stops_the_run(env):
    c, session = env([ok_response()], max_requests_per_run=2)
    c.call("tiktokSearchKeyword", PARAMS, target="a")
    c.call("tiktokSearchKeyword", PARAMS, target="b")
    with pytest.raises(RequestCapReached):
        c.call("tiktokSearchKeyword", PARAMS, target="c")
    assert len(session.calls) == 2           # the third request never left
    assert len(log_rows(env.log)) == 16 + 2


def test_request_cap_also_stops_dry_run(env):
    c, _ = env(max_requests_per_run=1)
    c.call("youtubeSearch", PARAMS, target="a")
    with pytest.raises(RequestCapReached):
        c.call("youtubeSearch", PARAMS, target="b")


# ---- the credit budget --------------------------------------------------------

def test_budget_stops_the_run(env):
    # 18 already used; budget 20 allows exactly two more 1-credit calls.
    c, session = env([ok_response()], total_credit_budget=20)
    c.call("tiktokSearchKeyword", PARAMS, target="a")
    c.call("tiktokSearchKeyword", PARAMS, target="b")
    assert read_credits_used(env.log) == 20
    with pytest.raises(BudgetExceeded):
        c.call("tiktokSearchKeyword", PARAMS, target="c")
    assert len(session.calls) == 2


def test_budget_counts_planned_credits_in_dry_run(env):
    c, _ = env(total_credit_budget=19)
    c.call("redditPosts", {"subreddit": "Nigeria"}, target="r/Nigeria")
    with pytest.raises(BudgetExceeded):
        c.call("redditPosts", {"subreddit": "Nigeria"}, target="r/Nigeria")


def test_budget_assumes_full_cost_when_credit_header_missing(env):
    resp = ok_response()
    resp.headers = {}
    c, _ = env([resp])
    r = c.call("youtubeSearch", PARAMS, target="a")
    assert r.credits == 1


# ---- retries ------------------------------------------------------------------

def test_failure_is_retried_once_and_never_again(env):
    waits = []
    c, session = env([rate_limited("7")], sleep=waits.append)  # fails every time
    r = c.call("tiktokSearchKeyword", PARAMS, target="naira don fall")
    assert len(session.calls) == 2           # first try + exactly one retry
    assert waits == [7.0]                    # waited the retry-after seconds, once
    assert r.status == "failed" and r.attempts == 2
    new = log_rows(env.log)[16:]
    assert len(new) == 2                     # both attempts logged
    assert all(row["status"] == "failed" and row["credits"] == "0" for row in new)
    assert "retry 1 of 1" in new[1]["note"]


def test_retry_that_succeeds(env):
    c, session = env([rate_limited("3"), ok_response(5)])
    r = c.call("youtubeSearch", PARAMS, target="a")
    assert r.ok and r.items == 5 and len(session.calls) == 2


def test_permanent_failure_is_not_retried(env):
    body = {"status": "failed", "failure": {"code": "not_found", "message": "gone"}}
    c, session = env([FakeResponse(404, body)])
    r = c.call("tiktokVideoComments", {"url": "x"}, target="123")
    assert len(session.calls) == 1 and r.status == "failed"


def test_network_error_retried_once(env):
    c, session = env([ConnectionError("boom")])
    r = c.call("redditGetComments", {"url": "https://reddit.com/x"}, target="x")
    assert len(session.calls) == 2 and r.status == "failed"


def test_too_long_retry_after_is_not_chased(env):
    waits = []
    c, session = env([rate_limited("3600")], sleep=waits.append)
    c.call("tiktokSearchKeyword", PARAMS, target="a")
    assert len(session.calls) == 1 and waits == []


def test_retry_respects_the_request_cap(env):
    c, session = env([rate_limited("1")], max_requests_per_run=1)
    with pytest.raises(RequestCapReached):
        c.call("tiktokSearchKeyword", PARAMS, target="a")
    assert len(session.calls) == 1


# ---- the API key never leaks --------------------------------------------------

def test_key_never_appears_in_logs_raw_files_or_output(env, capsys, caplog):
    caplog.set_level(logging.DEBUG)
    leaky = FakeResponse(503, None, {}, text=f"bad gateway, key={FAKE_KEY}")
    c, session = env([ok_response(), leaky, ConnectionError(f"failed with header {FAKE_KEY}")])
    c.call("tiktokSearchKeyword", PARAMS, target="a")
    c.call("youtubeSearch", PARAMS, target="b")   # leaky body, then leaky exception
    print(repr(c), c.__dict__.get("settings"))

    assert session.calls[0]["headers"]["x-api-key"] == FAKE_KEY   # it is sent...
    out = capsys.readouterr()
    assert FAKE_KEY not in out.out + out.err                       # ...never shown
    assert FAKE_KEY not in caplog.text
    assert FAKE_KEY not in env.log.read_text(encoding="utf-8")
    for p in (env.root / "data" / "raw").rglob("*.json"):
        assert FAKE_KEY not in p.read_text(encoding="utf-8")
    assert FAKE_KEY not in repr(c)


def test_key_is_never_in_the_url_or_params(env):
    c, session = env([ok_response()])
    c.call("tiktokSearchKeyword", PARAMS, target="a")
    assert FAKE_KEY not in session.calls[0]["url"]
    assert FAKE_KEY not in json.dumps(session.calls[0]["params"])


# ---- raw files, pull log, pages, dry run -------------------------------------

def test_raw_file_saved_and_never_overwritten(env):
    c, _ = env([ok_response()])
    r1 = c.call("tiktokSearchKeyword", PARAMS, target="naira don fall")
    r2 = c.call("tiktokSearchKeyword", PARAMS, target="naira don fall")
    p1, p2 = Path(r1.raw_file), Path(r2.raw_file)
    assert p1 != p2 and p1.exists() and p2.exists()
    assert p1.parent.name == "tiktok"
    assert p1.name == "2026-12-01_tiktokSearchKeyword_naira-don-fall.json"
    saved = json.loads(p1.read_text(encoding="utf-8"))
    assert saved["httpStatus"] == 200 and saved["body"]["status"] == "success"


def test_pull_log_row_has_every_column(env):
    c, _ = env([ok_response(4, charged="1", left="49999")])
    c.call("tiktokSearchKeyword", PARAMS, target="naira don fall", note="test")
    row = log_rows(env.log)[-1]
    assert list(row.keys()) == PULL_LOG_COLUMNS
    assert row["status"] == "success" and row["items"] == "4"
    assert row["credits"] == "1" and row["credits_left"] == "49999"
    assert row["raw_file"].endswith(".json")
    assert "coverage.complete=True" in row["note"]


def test_partial_status_is_kept(env):
    resp = ok_response()
    resp._body["status"] = "partial"
    resp._body["coverage"] = {"complete": False, "warnings": ["page cut short"]}
    c, _ = env([resp])
    r = c.call("youtubeSearch", PARAMS, target="a")
    row = log_rows(env.log)[-1]
    assert r.status == "partial" and row["status"] == "partial"
    assert "coverage.complete=False" in row["note"]


def test_page_limit(env):
    c, session = env([ok_response()])
    c.call("tiktokVideoComments", {"url": "u", "cursor": 100}, target="v", page=3)
    with pytest.raises(PageLimitReached):
        c.call("tiktokVideoComments", {"url": "u", "cursor": 150}, target="v", page=4)
    assert len(session.calls) == 1


def test_dry_run_makes_no_calls_and_writes_nothing(env, monkeypatch):
    monkeypatch.setattr(client_mod, "_load_api_key",
                        lambda: pytest.fail("dry run must not read the key"))
    before = env.log.read_text(encoding="utf-8")
    c, session = env()
    plan = c.call("tiktokSearchKeyword", PARAMS, target="a")
    assert session is None and c.session is None
    assert plan["credits"] == 1 and plan["path"] == "/v1/tiktok/search/keyword"
    assert env.log.read_text(encoding="utf-8") == before
    assert not (env.root / "data" / "raw").exists()
    assert "Planned: 1 calls, 1 credits" in c.plan_table()


def test_x_is_out_of_scope(env):
    c, _ = env()
    with pytest.raises(ValueError):
        c.call("twitterSearchPosts", {"query": "piggyvest"}, target="x")


# ---- phase budget -------------------------------------------------------------

def test_phase_budget_stops_the_run(env):
    c, session = env([ok_response()], phase_budgets={"2": 2})
    c.phase, c.phase_budget = 2, 2
    c.call("youtubeSearch", PARAMS, target="a")
    c.call("youtubeSearch", PARAMS, target="b")
    with pytest.raises(BudgetExceeded, match="Phase 2 budget"):
        c.call("youtubeSearch", PARAMS, target="c")
    assert len(session.calls) == 2
    assert read_credits_used(env.log, phase=2) == 2
    assert all(r["note"].startswith("phase 2") for r in log_rows(env.log)[16:])


def test_phase_budget_ignores_other_phases(env):
    # The 18 seed credits carry no phase note, so they don't count against phase 2.
    c, _ = env(phase_budgets={"2": 1})
    c.phase, c.phase_budget = 2, 1
    c.call("youtubeSearch", PARAMS, target="a")
    with pytest.raises(BudgetExceeded):
        c.call("youtubeSearch", PARAMS, target="b")


def test_unsupported_page_is_permanent_even_with_502(env):
    body = {"status": "failed", "failure": {"code": "unsupported_page", "message": "no"}}
    c, session = env([FakeResponse(502, body)])
    c.call("tiktokVideoComments", {"url": "x"}, target="v1")
    assert len(session.calls) == 1                 # not retried
    assert c.is_done("tiktokVideoComments", "v1")  # skipped by later runs
