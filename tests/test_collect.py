"""Paging tests: the API is mocked, no calls are made."""

from pipeline.collect_common import paginate, video_search_words
from tests.test_client import FakeResponse, env, ok_response  # noqa: F401  (fixture)

PARAMS = {"query": "naira", "region": "NG"}


def tiktok_page(has_more=1, n=3):
    r = ok_response(n)
    r._body.update({"has_more": has_more, "cursor": 12, "search_id": "abc"})
    return r


def nxt(body):
    if body.get("has_more"):
        return {"cursor": body["cursor"], "search_id": body["search_id"]}
    return None


def test_paging_stops_at_max_pages(env):
    c, session = env([tiktok_page(1)])          # always says "more"
    res = paginate(c, "tiktokSearchKeyword", PARAMS, target="naira", note="", next_params=nxt)
    assert len(res) == 3 == len(session.calls)  # max_pages_per_target = 3
    assert session.calls[1]["params"]["cursor"] == 12
    assert session.calls[1]["params"]["search_id"] == "abc"


def test_paging_stops_when_no_more(env):
    c, session = env([tiktok_page(0)])
    paginate(c, "tiktokSearchKeyword", PARAMS, target="naira", note="", next_params=nxt)
    assert len(session.calls) == 1


def test_paging_stops_on_empty_page(env):
    c, session = env([tiktok_page(1, n=0)])
    paginate(c, "tiktokSearchKeyword", PARAMS, target="naira", note="", next_params=nxt)
    assert len(session.calls) == 1


def test_paging_stops_on_failure(env):
    body = {"status": "failed", "failure": {"code": "not_found"}}
    c, session = env([FakeResponse(404, body)])
    paginate(c, "tiktokSearchKeyword", PARAMS, target="naira", note="", next_params=nxt)
    assert len(session.calls) == 1


def test_dry_run_plans_worst_case(env):
    c, _ = env()
    paginate(c, "tiktokSearchKeyword", PARAMS, target="naira", note="", next_params=nxt)
    assert [p["page"] for p in c.planned] == [1, 2, 3]


def test_reddit_group_is_not_a_video_search_word():
    words = {"saving": {"english": ["a"], "pidgin": ["b"]},
             "reddit": {"search_words": ["naira"]}}
    assert video_search_words(words) == [("saving", "a"), ("saving", "b")]


# ---- privacy scrubber ----------------------------------------------------------

def test_scrubber_removes_handles_hashtags_and_mentions():
    from pipeline.privacy import Scrubber
    s = Scrubber({"lagosgirldiaries", "Ada Saves", "piggyvest", "abc"},
                 allowed={"piggyvest"})
    out = s("Saving tips #lagosgirldiaries via Ada Saves, ask @someone.else about PiggyVest abc")
    assert "lagosgirldiaries" not in out and "Ada Saves" not in out
    assert "someone.else" not in out and "@user" in out
    assert "PiggyVest" in out            # allowlisted app name stays
    assert "abc" in out                  # too short to scrub safely
    assert out.count("[creator]") == 2


def test_scrubber_does_not_cut_inside_words():
    from pipeline.privacy import Scrubber
    s = Scrubber({"saver"}, allowed=set())
    assert s("lifesavers and saver") == "lifesavers and [creator]"


# ---- phase 3 safety: usernames in links, resuming, the cap ---------------------

def test_username_in_link_stays_out_of_pull_log(env):
    from tests.test_client import log_rows
    c, session = env([ok_response()])
    real = {"url": "https://www.tiktok.com/@some.creator/video/123"}
    clean = {"url": "https://www.tiktok.com/video/123"}
    c.call("tiktokVideoComments", real, target="123", log_params=clean)
    assert session.calls[0]["params"]["url"] == real["url"]      # the API gets the real link
    row = log_rows(env.log)[-1]
    assert "some.creator" not in row["params"] and "video/123" in row["params"]


def test_finished_target_is_skipped_on_rerun(env):
    c, session = env([tiktok_page(0)])
    paginate(c, "tiktokSearchKeyword", PARAMS, target="naira", note="", next_params=nxt)
    c2, session2 = env([tiktok_page(0)])
    assert c2.is_done("tiktokSearchKeyword", "naira")
    paginate(c2, "tiktokSearchKeyword", PARAMS, target="naira", note="", next_params=nxt)
    assert len(session2.calls) == 0


def test_permanent_refusal_counts_as_done(env):
    body = {"status": "failed", "failure": {"code": "restricted_page"}}
    c, _ = env([FakeResponse(403, body)])
    paginate(c, "tiktokSearchKeyword", PARAMS, target="ponzi", note="", next_params=nxt)
    assert c.is_done("tiktokSearchKeyword", "ponzi")


def test_run_stops_before_a_target_that_might_not_fit(env):
    import pytest
    from pipeline.client import RequestCapReached
    c, session = env([tiktok_page(0)], max_requests_per_run=3)
    paginate(c, "tiktokSearchKeyword", PARAMS, target="a", note="", next_params=nxt)  # 1 request
    with pytest.raises(RequestCapReached, match="Run again"):
        paginate(c, "tiktokSearchKeyword", PARAMS, target="b", note="", next_params=nxt)
    assert len(session.calls) == 1


# ---- phase 4 top-up (the Japan fix) ------------------------------------------------

def test_top_up_replaces_only_picks_without_a_signal():
    import pandas as pd
    from pipeline.selection import top_up
    row = lambda i, text, views, money=True: {"channel": "youtube", "month": "2026-07", "item_id": i,
                                               "text": text, "views": views, "nigeria_signal": "x",
                                               "money_in_title": money}
    old = pd.DataFrame([row("a", "Saving money in Japan", 900),
                        row("b", "Naira savings tips", 100)])
    fresh = pd.DataFrame([row("c", "Lagos rent prices", 500),
                          row("d", "Lagos street food vlog", 800, money=False),
                          row("b", "Naira savings tips", 100)])
    import pipeline.selection as s
    keep, s.TOP_N = s.TOP_N, 2
    try:
        sel, changes = top_up(old, fresh)
    finally:
        s.TOP_N = keep
    assert set(sel["item_id"]) == {"b", "c"}          # Japan out, money word required, b kept
    assert set(changes["item_id"]) == {"a", "c"}
