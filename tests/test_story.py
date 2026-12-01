"""Phase 8 story numbers and the public README. No API calls."""

import json
import re
import subprocess

from src.story import ROOT, future_value

README = ROOT / "README.md"


def test_future_value():
    assert future_value(50_000, 0) == 600_000
    v = future_value(50_000, 12)
    assert 600_000 < v < 600_000 * 1.12


def test_keep_up_line_matches_inflation():
    n = json.loads((ROOT / "exports" / "findings_pack" / "numbers.json").read_text(encoding="utf-8"))
    a = n["ada"]
    assert a["keep_up_value"] == round(future_value(50_000, a["inflation"]))
    for o in a["options"]:
        assert o["keeps_up_with_prices"] == (o["after_12_months"] >= a["keep_up_value"])


def test_readme_closes_with_disclaimer_and_never_says_free():
    t = README.read_text(encoding="utf-8")
    assert t.rstrip().endswith("This is a learning project using public posts and public data. "
                               "It is not a survey, and it is not investment or financial advice.")
    assert "free" not in re.sub(r"<!--.*?-->", "", t, flags=re.S).lower().split()


def test_readme_links_and_images_point_at_tracked_files():
    t = README.read_text(encoding="utf-8")
    tracked = set(subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True).stdout.split())
    targets = [m for m in re.findall(r"\]\(([^)#][^)]*)\)", t) if not m.startswith("http")]
    assert targets
    for path in targets:
        p = path.rstrip("/")
        assert p in tracked or any(f.startswith(p + "/") for f in tracked), path


def test_readme_anchors_exist():
    t = README.read_text(encoding="utf-8")
    heads = {re.sub(r"[^\w\- ]", "", h.strip().lower()).replace(" ", "-") for h in re.findall(r"^#{2,3} (.+)$", t, flags=re.M)}
    for a in re.findall(r"\]\(#([^)]+)\)", t):
        assert a in heads, a
