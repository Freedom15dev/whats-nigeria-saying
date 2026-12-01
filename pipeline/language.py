"""Language flag: english, pidgin or other (CLAUDE.md 2 and 5.1).

Rules, in order:
1. No letters at all (emoji, numbers, a link)     -> other  (note: no_words)
2. Mostly non-Latin script (Arabic, Devanagari...) -> other  (note: script)
3. Yoruba, Igbo or Hausa letters (ẹ ọ ṣ ị ụ ṅ ƙ ɗ ɓ) -> other (note: ng_language)
4. Nigerian Pidgin markers (wetin, abeg, dey, una, wahala ...): one strong
   marker in a short text, or two anywhere        -> pidgin
5. Clearly another Latin-script language (Tagalog, Malay, Spanish, French,
   Portuguese, Hindi in Latin letters) and few English words -> other (note: foreign)
6. Everything else                                  -> english

These are rules, not a model: they will misread some posts. Phase 5 checks them
against hand labels. TikTok's own comment_language is not used: it tags much
Pidgin as Igbo ("ig").
"""

from __future__ import annotations

import re

PIDGIN_STRONG = [
    "wetin", "abeg", "dey", "una", "wahala", "comot", "sabi", "pikin", "oya", "shey",
    "sef", "jare", "wey", "oga", "ehen", "gbege", "ogbonge", "nawa", "na wa", "haba",
    "nko", "yawa", "japa", "no be", "na so", "na im", "na him", "make we", "e don",
    "don dey", "e go", "how far", "palava", "gbam", "mumu", "sapa", "kuku",
    "abi", "dem", "wan", "sha", "naim", "e be like", "no wahala",
    "wetin dey", "omo", "ehn", "o jare", "wallahi", "walahi", "shebi",
]
# Left out on purpose: "i go", "chop", "ode" (everyday English) and "na" (also Tagalog).
_PIDGIN = re.compile(r"(?<![\w'])(?:" + "|".join(sorted({re.escape(w) for w in PIDGIN_STRONG},
                                                        key=len, reverse=True)) + r")(?![\w'])", re.I)

_FOREIGN = re.compile(r"(?<![\w'])(?:ang|ng|mga|sa|po|ako|ito|yung|naman|talaga|lang|"
                      r"yang|dan|ini|itu|saya|tidak|untuk|dengan|bisa|aku|"
                      r"que|los|las|por|para|pero|muy|est[aá]|"
                      r"le|les|est|pour|avec|je|vous|mais|"
                      r"n[aã]o|voc[eê]|muito|"
                      r"hai|kya|nahi|mein|hain|bhi)(?![\w'])", re.I)
_ENGLISH = re.compile(r"(?<![\w'])(?:the|is|are|and|to|of|in|i|you|my|it|this|that|for|with|"
                      r"have|has|will|not|what|how|be|was|me|your|can|do|on|at|so|if|but|"
                      r"just|money|all|we|they|get|from|about|no|yes)(?![\w'])", re.I)
_NG_LETTERS = re.compile(r"[ẹọṣịụṅƙɗɓẸỌṢỊỤṄƘƊƁ]")
_LATIN = re.compile(r"[A-Za-zÀ-ɏ]")
_LETTER = re.compile(r"[^\W\d_]")


def pidgin_markers(text) -> int:
    return len(_PIDGIN.findall(str(text or "")))


def detect(text) -> tuple[str, str]:
    """(language, note) for one text."""
    t = str(text or "")
    letters = _LETTER.findall(t)
    if not letters:
        return "other", "no_words"
    latin = len(_LATIN.findall(t))
    if latin / len(letters) < 0.5:
        return "other", "script"
    if _NG_LETTERS.search(t):
        return "other", "ng_language"
    words = re.findall(r"[^\W\d_]+", t)
    p = pidgin_markers(t)
    if p >= 2 or (p == 1 and len(words) <= 12):
        return "pidgin", "markers"
    f, e = len(_FOREIGN.findall(t)), len(_ENGLISH.findall(t))
    if f >= 2 and f > e:
        return "other", "foreign"
    return "english", ""
