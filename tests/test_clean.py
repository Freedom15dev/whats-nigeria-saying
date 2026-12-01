"""Phase 4 rules: language, Pidgin fixes, signals, privacy and validation. No API calls."""

import pandas as pd
import pytest

from pipeline.clean import pidgin_fix, vtt_text
from pipeline.language import detect
from pipeline.privacy import EMAIL, PHONE, Scrubber, author_hash, scrub_post
from pipeline.signals import nigeria_signal
from pipeline.validate import check_posts


# ---- language ----------------------------------------------------------------------

@pytest.mark.parametrize("text, lang", [
    ("Abeg wetin dey happen to naira?", "pidgin"),
    ("Omo, this app don show me pepper", "pidgin"),
    ("I saved 200k in Piggyvest and the interest is small", "english"),
    ("😂😂😂", "other"),
    ("Ọmọ mi, ẹ ṣeun", "other"),
    ("Ang ganda naman po ng savings ko sa bank", "other"),
    ("यह बहुत अच्छा है", "other"),
])
def test_language(text, lang):
    assert detect(text)[0] == lang


def test_everyday_english_is_not_pidgin():
    assert detect("I go to work and I chop vegetables")[0] == "english"


# ---- Pidgin fixes --------------------------------------------------------------------

def test_pidgin_fix_and_caption_misread_in_money_context():
    assert pidgin_fix("Naira don fall again") == "Naira has fallen again"
    assert "has fallen" in pidgin_fix("the naira don't fall like this before")
    assert pidgin_fix("I don't fall asleep") == "I don't fall asleep"   # no money context


def test_negation_survives():
    assert "is not" in pidgin_fix("Dollar no be safe place")


# ---- signals ---------------------------------------------------------------------

@pytest.mark.parametrize("text, has", [
    ("Japa savings plan", True),
    ("Moving to Japan next year", False),          # the phase 3 bug
    ("₦50,000 a month", True),
    ("Black market rate in Lagos", True),
    ("Carbon emissions and bamboo", False),
    ("Abeg wetin dey sup, una dey feel am?", True),  # Pidgin
])
def test_nigeria_signal(text, has):
    assert bool(nigeria_signal(text)) is has


# ---- privacy -------------------------------------------------------------------------

def test_author_hash_is_salted_and_stable():
    a = author_hash("tiktok", "Some.User", "salt1")
    assert a == author_hash("tiktok", "@some.user", "salt1") and len(a) == 64
    assert a != author_hash("tiktok", "some.user", "salt2")
    assert author_hash("reddit", "[deleted]", "s") == ""


def test_scrub_post_removes_contacts_and_handles():
    s = Scrubber({"lagosgirldiaries"}, allowed=set())
    out = scrub_post("DM 0803 123 4567 or +2348031234567, mail me a.b@gmail.com, "
                     "ask u/someone or @them #lagosgirldiaries. I made ₦4,000,000", s)
    assert "[phone]" in out and "803" not in out
    assert "[email]" in out and "gmail" not in out
    assert "u/user" in out and "@user" in out and "[creator]" in out
    assert "₦4,000,000" in out      # money amounts are not phone numbers


def test_vtt_text_drops_timestamps():
    vtt = "WEBVTT\n\n00:00:00.000 --> 00:00:02.000\nNaira don fall\n\n00:00:02.001 --> 00:00:03.000\nNaira don fall\nfor real"
    assert vtt_text(vtt) == "Naira don fall for real"


# ---- validation fails when it should ---------------------------------------------

def _good():
    months = ["2026-05", "2026-06", "2026-07", "2026-08", "2026-09", "2026-10", "2026-11"]
    return pd.DataFrame({
        "post_id": [f"p{i}" for i in range(7)], "channel": "reddit", "month": months,
        "created_at": pd.to_datetime([f"{m}-{'29' if m == '2026-05' else '15'}" for m in months], utc=True),
        "text": "naira talk", "author_hash": "a" * 64})


def test_validate_passes_clean_rows():
    assert check_posts(_good()) == []


@pytest.mark.parametrize("change, expect", [
    (lambda d: d.assign(created_at=d["created_at"].where(d.index != 0, pd.Timestamp("2026-05-01", tz="UTC"))), "outside the period"),
    (lambda d: d.assign(text=d["text"].where(d.index != 0, "thanks @realperson")), "@mention"),
    (lambda d: d.assign(text=d["text"].where(d.index != 0, "call 08031234567")), "phone"),
    (lambda d: d.assign(author="x"), "column 'author'"),
    (lambda d: d[d["month"] != "2026-08"], "2026-08 has no rows"),
    (lambda d: pd.concat([d, d.iloc[[0]]]), "repeated channel + post_id"),
])
def test_validate_catches(change, expect):
    errors = check_posts(change(_good()))
    assert any(expect in e for e in errors), errors


# ---- publish check (CLAUDE.md 14) -------------------------------------------------

def test_publish_check_patterns(tmp_path):
    from pipeline.validate import BANNED_COLUMNS, HANDLE_PATTERNS, _columns
    f = tmp_path / "t.csv"
    f.write_text("month,post_id,text\n2026-06,1,hi\n", encoding="utf-8")
    assert _columns(f) & BANNED_COLUMNS == {"post_id", "text"}
    handle = HANDLE_PATTERNS[0][1]
    assert handle.search("thanks @realperson") and not handle.search("thanks @user")
    assert any(p.search("https://www.tiktok.com/@someone/video/1") for _, p in HANDLE_PATTERNS[1:])
