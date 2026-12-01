"""Nigerian signals in text (CLAUDE.md 5.2 rule 2).

A row is Nigerian when it, or its parent video or thread, shows one of these:
the naira (word or ₦), Nigeria / Naija, a Nigerian place, bank or money app,
Nigerian Pidgin, or a Nigerian subreddit. The matched signal is stored in
`nigeria_signal`, so every keep/drop decision can be traced.
"""

from __future__ import annotations

import re

from pipeline.language import pidgin_markers

_PLACES = (r"lagos|abuja|port harcourt|ibadan|kano|kaduna|enugu|benin city|warri|owerri|"
           r"calabar|\buyo\b|\bjos\b|ilorin|abeokuta|onitsha|asaba|lekki|ikeja|\byaba\b|"
           r"surulere|ajah|ikorodu|festac|victoria island|gwarinpa|\bwuse\b|maitama")
# Words that are also everyday English or foreign brands are left out on purpose
# (carbon, bamboo, trove, fidelity, union bank): too many false matches.
_BANKS_APPS = (r"piggyvest|piggy vest|cowrywise|\bkuda\b|\bopay\b|palmpay|moniepoint|fairmoney|"
               r"risevest|gtbank|\bgtco\b|access bank|zenith bank|first bank|\buba\b|"
               r"stanbic|\bwema\b|sterling bank|ecobank|providus|\bfcmb\b|\bngx\b|\bcbn\b|"
               r"\bndic\b|\bbvn\b|\bfgn\b|dangote")
_CORE = r"naira|₦|\bngn\b|nigeria|naija|\b9ja\b|\bkobo\b"

NIGERIA_SIGNAL = re.compile(rf"{_CORE}|{_PLACES}|{_BANKS_APPS}|\bjapa\b", re.I)

NIGERIAN_SUBREDDITS = {"nigeria", "investnaira"}


def nigeria_signal(text) -> str:
    """The first signal found in the text ('pidgin' for Pidgin markers), or ''."""
    t = str(text or "")
    m = NIGERIA_SIGNAL.search(t)
    if m:
        return m.group(0).lower()
    if pidgin_markers(t) >= 2:   # one marker can be a coincidence; two is Pidgin
        return "pidgin"
    return ""
