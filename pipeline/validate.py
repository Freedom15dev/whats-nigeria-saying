"""Stop the run (exit 1) when the processed data breaks a rule (CLAUDE.md 10).

    python -m pipeline.validate

Checks posts_clean.parquet:
 1. every row is inside the period (29 May to 29 Nov 2026)
 2. no usernames: no author column; author_hash is a hash or empty; no @mention
    other than "@user"; no u/name other than "u/user"; no email; no phone number;
    no known creator name in text
 3. every channel/month cell has rows, or a note in config/coverage_notes.yaml
 4. one row per channel + post_id
and money_claims.csv when it exists (phase 6): an implied rate needs an amount,
an interest and a period; and every shared table, export and the README: no
@mention, phone number or email.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
# "python pipeline/validate.py" puts pipeline/ first on the path: import project code as pipeline.<module>
sys.path[:] = [p for p in sys.path if Path(p or ".").resolve() != Path(__file__).resolve().parent]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
POSTS = ROOT / "data" / "processed" / "posts_clean.parquet"
CLAIMS = ROOT / "data" / "processed" / "money_claims.csv"
NOTES = ROOT / "config" / "coverage_notes.yaml"
SETTINGS = ROOT / "config" / "settings.json"

MENTION = re.compile(r"@(?!user\b)[A-Za-z0-9_.]{2,}")
U_NAME = re.compile(r"(?<![\w/])u/(?!user\b)[\w-]+", re.I)
HASH = re.compile(r"^(?:[0-9a-f]{64})?$")


def check_posts(df: pd.DataFrame) -> list[str]:
    from pipeline.privacy import EMAIL, PHONE, Scrubber, raw_author_names

    errors = []
    p = json.loads(SETTINGS.read_text(encoding="utf-8"))["period"]
    start, end = pd.Timestamp(p["start"]).date(), pd.Timestamp(p["end"]).date()
    d = pd.to_datetime(df["created_at"], utc=True).dt.date
    bad = df[df["created_at"].isna() | (d < start) | (d > end)]
    if len(bad):
        errors.append(f"{len(bad)} rows outside the period or without a date")

    for col in ("author", "username", "uniqueId", "unique_id", "channel_name"):
        if col in df.columns:
            errors.append(f"column '{col}' must not exist past data/raw/")
    if (~df["author_hash"].fillna("").str.match(HASH)).any():
        errors.append("author_hash holds something that is not a SHA-256 hash")
    text = df["text"].fillna("")
    for name, pat in (("@mention", MENTION), ("u/name", U_NAME), ("email", EMAIL), ("phone", PHONE)):
        n = text.str.contains(pat).sum()
        if n:
            errors.append(f"{n} rows still contain a {name}")
    # Same exception as clean.py: a word used by 3+ different authors is a word,
    # not a handle. A handle a creator tags in their own posts has one author.
    users_of = {}
    for t, a in zip(text, df["author_hash"].fillna("")):
        for w in {w.lower() for w in re.findall(r"[\w.]{5,}", t)}:
            users_of.setdefault(w, set()).add(a)
    common = {w for w, us in users_of.items() if len(us - {""}) >= 3}
    scrub = Scrubber({n for n in raw_author_names()
                      if n.strip().lstrip("@").lower() not in common})
    if scrub._re is not None:
        hits = text.map(lambda t: bool(scrub._re.search(t)))
        if hits.sum():
            errors.append(f"{int(hits.sum())} rows still contain a known creator name")

    notes = (yaml.safe_load(NOTES.read_text(encoding="utf-8")) or {}) if NOTES.exists() else {}
    months = pd.period_range(start, end, freq="M").strftime("%Y-%m")
    for ch in sorted(df["channel"].unique()):
        have = set(df.loc[df["channel"] == ch, "month"])
        for m in months:
            if m not in have and not (notes.get(ch) or {}).get(m):
                errors.append(f"{ch} {m} has no rows and no note in coverage_notes.yaml")

    dup = df.duplicated(["channel", "post_id"]).sum()
    if dup:
        errors.append(f"{dup} repeated channel + post_id rows")
    return errors


def check_claims(path: Path = CLAIMS) -> list[str]:
    if not path.exists():
        return []
    c = pd.read_csv(path)
    has_rate = c["implied_rate_pa"].notna()
    missing = c[has_rate & (c["amount_naira"].isna() | c["interest_naira"].isna() | c["period"].isna())]
    return [f"{len(missing)} money claims have an implied rate without amount, interest or period"] \
        if len(missing) else []


def check_tables(root: Path = ROOT) -> list[str]:
    """Every shared table (data/processed, data/labels, exports) and the README: no
    @mention, phone number or email (CLAUDE.md 5.2 rule 3, 12)."""
    from pipeline.privacy import EMAIL, PHONE
    files = ([root / "README.md"] + sorted((root / "data" / "processed").glob("*.csv"))
             + sorted((root / "data" / "labels").glob("*.csv"))
             + sorted(f for f in (root / "exports").rglob("*") if f.suffix in (".csv", ".md", ".json")))
    errors = []
    for f in files:
        if not f.exists():
            continue
        t = f.read_text(encoding="utf-8", errors="ignore")
        for name, pat in (("@mention", MENTION), ("phone number", PHONE), ("email", EMAIL)):
            n = len(pat.findall(t))
            if n:
                errors.append(f"{f.relative_to(root)}: {n} {name}(s)")
    return errors


# ---- publish check (CLAUDE.md 14): what may go on GitHub ----------------------------

BANNED_COLUMNS = {"text", "post_id", "author_hash", "permalink", "parent_id"}
COLUMN_ALLOWLIST: set[str] = set()          # tracked files allowed to hold a banned column (none)
HANDLE_PATTERNS = [("@handle", re.compile(r"(?<![\w.])@(?!user\b)[A-Za-z0-9_][A-Za-z0-9_.]{1,}")),
                   ("tiktok.com/@", re.compile(r"tiktok\.com/@", re.I)),
                   ("/u/", re.compile(r"/u/[\w-]", re.I)),
                   ("/user/", re.compile(r"/user/[\w-]", re.I))]
MAX_BYTES = 5 * 1024 * 1024
SAMPLE_POSTS, SNIPPET = 3000, 40


def _git(*args) -> str:
    import subprocess
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8").stdout


def tracked_files() -> list[str]:
    """What the next commit would hold: the index."""
    return [f for f in _git("ls-files").splitlines() if f]


def _is_code(f: str) -> bool:
    """Code and tests may build links and use decorators (@dataclass)."""
    return f.endswith(".py")


def _columns(path: Path) -> set[str]:
    if path.suffix == ".csv":
        with open(path, encoding="utf-8", errors="ignore") as fh:
            return {c.strip().strip('"').lower() for c in fh.readline().split(",")}
    if path.suffix == ".parquet":
        import pyarrow.parquet as pq
        return {c.lower() for c in pq.read_schema(path).names}
    return set()


def _notebook_text(path: Path) -> str:
    nb = json.loads(path.read_text(encoding="utf-8"))
    parts = []
    for c in nb.get("cells", []):
        parts.append("".join(c.get("source", "")))
        for o in c.get("outputs", []):
            parts.append("".join(o.get("text", "")))
            for k, v in (o.get("data") or {}).items():
                if k.startswith("text/"):
                    parts.append("".join(v) if isinstance(v, list) else str(v))
    return "\n".join(parts)


def publish_check(seed: int = 14) -> tuple[list[str], list[str]]:
    """Returns (failures, report lines)."""
    files = tracked_files()
    fails, report = [], [f"{len(files)} tracked files"]

    # 1. banned columns
    bad = []
    for f in files:
        cols = _columns(ROOT / f) & BANNED_COLUMNS if (ROOT / f).exists() else set()
        if cols and f not in COLUMN_ALLOWLIST:
            bad.append(f"{f}: {sorted(cols)}")
    report.append(f"1. banned columns (text, post_id, author_hash, permalink, parent_id): {len(bad)} files")
    fails += [f"banned column: {b}" for b in bad]

    # 2. handles and profile links, outside code and tests
    hits = []
    for f in files:
        path = ROOT / f
        if _is_code(f) or not path.exists() or path.suffix in (".png", ".parquet", ".pdf"):
            continue
        t = _notebook_text(path) if f.endswith(".ipynb") else path.read_text(encoding="utf-8", errors="ignore")
        for name, pat in HANDLE_PATTERNS:
            m = pat.findall(t)
            if m:
                hits.append(f"{f}: {len(m)} {name}")
    report.append(f"2. @handles, tiktok.com/@, /u/, /user/ outside code: {len(hits)} files")
    fails += [f"handle or profile link: {h}" for h in hits]

    # 3. notebook outputs hold no post text
    nbs = [f for f in files if f.endswith(".ipynb")]
    if POSTS.exists():
        posts = pd.read_parquet(POSTS, columns=["text"])["text"].fillna("").str.strip()
        posts = posts[posts.str.len() >= 20]            # shorter texts ('thank you') are not identifying
        sample = posts.sample(min(SAMPLE_POSTS, len(posts)), random_state=seed).str[:SNIPPET]
        texts = {f: _notebook_text(ROOT / f) for f in nbs}
        found = [(f, s) for f, t in texts.items() for s in sample if s in t]
        report.append(f"3. notebook post text: {len(sample):,} random posts' first {SNIPPET} characters "
                      f"searched in {len(nbs)} notebooks: {len(found)} found")
        fails += [f"post text in {f}" for f, _ in found[:10]]
    else:
        report.append("3. notebook post text: SKIPPED (posts_clean.parquet not on this machine)")

    # 4. file size
    big = [f"{f} ({(ROOT / f).stat().st_size / 1e6:.1f} MB)" for f in files
           if (ROOT / f).exists() and (ROOT / f).stat().st_size > MAX_BYTES]
    largest = max(files, key=lambda f: (ROOT / f).stat().st_size if (ROOT / f).exists() else 0)
    report.append(f"4. files over 5 MB: {len(big)} (largest: {largest}, {(ROOT / largest).stat().st_size / 1e6:.1f} MB)")
    fails += [f"over 5 MB: {b}" for b in big]

    # 5. .env never tracked or shown
    env_tracked = ".env" in files
    env_shown = any(l[3:].strip() == ".env" for l in _git("status", "--porcelain").splitlines())
    env_ignored = bool(_git("check-ignore", ".env").strip())
    report.append(f"5. .env: tracked={env_tracked}, in git status={env_shown}, ignored={env_ignored}")
    if env_tracked or env_shown or not env_ignored:
        fails.append(".env is tracked, shown by git status, or not ignored")
    return fails, report


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if "--publish-check" in argv:
        fails, report = publish_check()
        print("PUBLISH CHECK (CLAUDE.md 14)")
        for r in report:
            print(" ", r)
        if fails:
            print("FAIL")
            for f in fails:
                print(" -", f)
            return 1
        print("PASS: safe to commit")
        return 0
    if not POSTS.exists():
        print("FAIL: posts_clean.parquet not found")
        return 1
    df = pd.read_parquet(POSTS)
    errors = check_posts(df) + check_claims() + check_tables()
    if errors:
        print("FAIL")
        for e in errors:
            print(" -", e)
        return 1
    print(f"PASS: {len(df):,} rows, all checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
