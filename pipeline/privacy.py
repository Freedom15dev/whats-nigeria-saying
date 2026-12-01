"""Keep usernames out of everything past data/raw/ (CLAUDE.md 5.2 rule 3).

Two layers:
1. @mentions become "@user".
2. Every author/channel name seen in the raw files (TikTok uniqueId and nickname,
   YouTube channel name and handle, Reddit author) is replaced with "[creator]"
   wherever it appears: hashtags like #myhandle, credits like "via myhandle", and
   TikTok's suggested searches that name a creator.

Names that are also app names or topic words (config/privacy_allowlist.yaml, plus
every search word) are left alone, so "piggyvest" stays analysable.
Names shorter than 5 characters are not scrubbed: too many would erase real words.
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
ALLOWLIST = ROOT / "config" / "privacy_allowlist.yaml"
SEARCH_WORDS = ROOT / "config" / "search_words.yaml"

MENTION = re.compile(r"@[\w.]+")
MIN_LEN = 5


def _names_in_body(body: dict, include_comments: bool = False) -> set[str]:
    """Creator-level names (video creators, channels, thread authors).

    Commenter names are only included on request: thousands of commenters use plain
    words or first names as usernames ("black", "victoria"), and scrubbing those
    from titles broke real text ("black market" -> "[creator] market"). Comment text
    needs its own rule, built in phase 4.
    """
    names = set()
    if body.get("post") and isinstance(body["post"], dict):   # Reddit thread author
        a = body["post"].get("author")
        names.add(a.get("name") if isinstance(a, dict) else a)
    for it in body.get("item_list") or []:          # TikTok search
        a = it.get("author") or {}
        names |= {a.get("uniqueId"), a.get("nickname")}
    for v in body.get("videos") or []:              # YouTube search
        c = v.get("channel") or {}
        if isinstance(c, dict):
            names |= {c.get("title"), c.get("name"), c.get("handle")}
    for p in body.get("posts") or []:               # Reddit
        a = p.get("author")
        names.add(a.get("name") if isinstance(a, dict) else a)
    for c in (body.get("comments") or []) if include_comments else []:   # commenters
        if isinstance(c, dict):
            for k in ("author", "uniqueId", "nickname", "authorName", "author_name"):
                v = c.get(k)
                names.add(v.get("name") if isinstance(v, dict) else v)
            u = c.get("user") or {}
            if isinstance(u, dict):
                names |= {u.get("unique_id"), u.get("uniqueId"), u.get("nickname")}
    return {n for n in names if isinstance(n, str)}


def raw_author_names(raw_dir: Path = RAW_DIR, include_comments: bool = False) -> set[str]:
    names = set()
    for p in Path(raw_dir).rglob("*.json"):
        body = json.loads(p.read_text(encoding="utf-8")).get("body")
        if isinstance(body, dict):
            names |= _names_in_body(body, include_comments)
    return names


def allowed_words() -> set[str]:
    allowed = set()
    if ALLOWLIST.exists():
        for group in (yaml.safe_load(ALLOWLIST.read_text(encoding="utf-8")) or {}).values():
            allowed |= {str(w).lower() for w in group or []}
    if SEARCH_WORDS.exists():
        sw = yaml.safe_load(SEARCH_WORDS.read_text(encoding="utf-8")) or {}
        for forms in sw.values():
            if isinstance(forms, dict):
                for v in forms.values():
                    if isinstance(v, list):
                        allowed |= {str(w).lower() for w in v if isinstance(w, str)}
    return allowed


class Scrubber:
    def __init__(self, names: set[str], allowed: set[str] | None = None):
        allowed = allowed if allowed is not None else allowed_words()
        clean = {n.strip().lstrip("@").lower() for n in names}
        self.names = sorted((n for n in clean if len(n) >= MIN_LEN and n not in allowed),
                            key=len, reverse=True)
        # One alternation, longest first; not part of a longer word.
        self._re = (re.compile(r"(?<![\w])(?:" + "|".join(re.escape(n) for n in self.names)
                               + r")(?![\w])", re.I) if self.names else None)

    def __call__(self, text) -> str:
        if text is None:
            return ""
        text = MENTION.sub("@user", str(text))
        if self._re is not None:
            text = self._re.sub("[creator]", text)
        return text.strip()


@lru_cache(maxsize=1)
def default_scrubber() -> Scrubber:
    return Scrubber(raw_author_names())


# ---- phase 4: author hashes and the commenter-name rule ---------------------------

import hashlib
import os

ENV_PATH = ROOT / ".env"
U_SLASH = re.compile(r"(?<![\w/])u/[\w-]+", re.I)


def load_salt() -> str:
    """AUTHOR_SALT from .env (never printed)."""
    from dotenv import dotenv_values
    salt = (dotenv_values(ENV_PATH).get("AUTHOR_SALT") if ENV_PATH.exists() else None) \
        or os.environ.get("AUTHOR_SALT")
    if not salt:
        raise RuntimeError("AUTHOR_SALT is missing from .env")
    return salt


def author_hash(channel: str, username, salt: str) -> str:
    """SHA-256 of channel + username + salt. '' for missing or deleted authors."""
    u = str(username or "").strip().lstrip("@").lower()
    if not u or u in ("[deleted]", "[removed]"):
        return ""
    return hashlib.sha256(f"{channel}:{u}{salt}".encode("utf-8")).hexdigest()


def handle_like(name: str) -> bool:
    """Looks like an account handle rather than a word: has a digit, _ or ., or is long."""
    n = name.strip().lstrip("@")
    return len(n) >= 5 and (bool(re.search(r"[\d_.]", n)) or (len(n) >= 8 and " " not in n))


def post_scrubber(commenter_names: set[str], common_words: set[str]) -> Scrubber:
    """Creator names + handle-like commenter names, minus common words.

    `common_words`: words that at least 3 OTHER people use in their posts (built in
    clean.py). "grace" or "prosperity" used by many people stays; a handle a creator
    tags in their own captions ("#myhandle") is still removed.
    """
    commenters = {n for n in commenter_names if handle_like(n)}
    names = {n for n in raw_author_names() | commenters
             if n.strip().lstrip("@").lower() not in common_words}
    return Scrubber(names)


EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
# Nigerian mobile numbers (+234 / 234 / 0, then 7-9, 0-1, 8 digits), spaces or dashes allowed.
# "[phone]" keeps the promoter signal (CLAUDE.md 5.5) without the number.
PHONE = re.compile(r"(?<!\d)(?:\+?234[\s-]?|0)[789][01](?:[\s-]?\d){8}(?!\d)")


def scrub_post(text, scrubber: Scrubber) -> str:
    """Emails -> [email], phone numbers -> [phone], u/name -> u/user,
    @mentions -> @user, then known names -> [creator]."""
    t = EMAIL.sub("[email]", str(text or ""))
    t = PHONE.sub("[phone]", t)
    return scrubber(U_SLASH.sub("u/user", t))
