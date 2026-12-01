"""Run the pipeline. Dry run by default: real calls need --live.

    python pipeline/run_all.py --dry-run                         # phase 1 plan
    python pipeline/run_all.py --phase 2 --channel tiktok        # phase 2 plan, one channel
    python pipeline/run_all.py --phase 2 --channel tiktok --live # real calls (when Freedom says so)
    python pipeline/run_all.py --phase 2 --coverage              # rebuild coverage tables, no calls
    python pipeline/run_all.py --build                           # phases 4-8 from raw files, no calls

Phase 1 = foundations test: one call per channel.
Phase 2 = video and thread lists for every search word. One channel per run so
          each run stays under max_requests_per_run.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Running "python pipeline/run_all.py" puts pipeline/ first on the import path, so a
# module there could shadow the standard library (it happened with select.py).
# Import project code only as pipeline.<module>, from the project root.
sys.path[:] = [p for p in sys.path if Path(p or ".").resolve() != Path(__file__).resolve().parent]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pipeline.client import ClientStop, ScrapeAtlasClient, load_settings  # noqa: E402
from pipeline.collect_common import load_search_words, period_window  # noqa: E402


def phase1(client, settings, words, channel, part=None):
    since, until = period_window(settings)
    calls = [
        ("tiktokSearchKeyword", "naira don fall",
         {"query": "naira don fall", "region": "NG", "since": since, "until": until}),
        ("youtubeSearch", "naira dollar savings",
         {"query": "naira dollar savings", "type": "videos", "region": "NG",
          "since": since, "until": until}),
        ("redditPosts", "r/Nigeria top",
         {"subreddit": "Nigeria", "sort": "top", "timeframe": "year",
          "since": since, "until": until}),
    ]
    return [client.call(ep, params, target=t, note="foundations test") for ep, t, params in calls]


def phase2(client, settings, words, channel, part=None):
    from pipeline import collect_reddit, collect_tiktok, collect_youtube
    run = {("tiktok", None): collect_tiktok.collect_search,
           ("tiktok", "rewords"): collect_tiktok.collect_rewords,
           ("youtube", None): collect_youtube.collect_search,
           ("reddit", None): collect_reddit.collect_threads}
    if (channel, part) not in run:
        raise SystemExit("Phase 2 runs one channel at a time: --channel tiktok|youtube|reddit "
                         "(TikTok second pass: --channel tiktok --part rewords)")
    return run[(channel, part)](client, settings, words)


def phase3(client, settings, words, channel, part=None):
    """Comments and transcripts of the top 10 items per channel per month.

    Order: --channel youtube --part dates   (exact dates for YouTube candidates)
           --part select                    (writes data/processed/phase3_selected.csv, no calls)
           --channel X --part comments|transcripts
    Each live run stops at max_requests_per_run; run it again to continue.
    """
    import pandas as pd
    from pipeline import collect_reddit, collect_tiktok, collect_youtube
    from pipeline import selection as select

    if part == "select":
        select.main()
        return []
    if part == "topup":   # replace picks that lost their signal (the Japan fix), no calls
        select.main_topup()
        return []
    if part == "topup-dates" and channel == "youtube":   # dates for months still short after topup
        return collect_youtube.collect_dates(client, settings, select.topup_date_candidates())
    if part == "dates" and channel == "youtube":
        return collect_youtube.collect_dates(client, settings, select.youtube_candidates())
    fns = {("tiktok", "comments"): collect_tiktok.collect_comments,
           ("tiktok", "transcripts"): collect_tiktok.collect_transcripts,
           ("youtube", "comments"): collect_youtube.collect_comments,
           ("youtube", "transcripts"): collect_youtube.collect_transcripts,
           ("reddit", "comments"): collect_reddit.collect_comments}
    if (channel, part) not in fns:
        raise SystemExit("Phase 3: --part select | --channel youtube --part dates | "
                         "--channel tiktok|youtube|reddit --part comments | "
                         "--channel tiktok|youtube --part transcripts")
    if not select.OUT.exists():
        raise SystemExit("Run --phase 3 --part select first.")
    selected = pd.read_csv(select.OUT, dtype={"item_id": str})
    return fns[(channel, part)](client, settings, selected)


PHASES = {1: phase1, 2: phase2, 3: phase3}


BUILD_STEPS = ["pipeline.clean", "pipeline.label", "pipeline.claims", "pipeline.economy", "pipeline.compare",
               "pipeline.explore", "pipeline.platforms", "pipeline.findings", "src.story", "pipeline.validate"]


def build() -> int:
    """Rebuild everything after collection, in order. Each step reads files and writes
    files; none calls Scrape Atlas. Stops at the first step that fails."""
    import runpy
    for step in BUILD_STEPS:
        print(f"== {step}")
        argv, sys.argv = sys.argv, [step]
        try:
            runpy.run_module(step, run_name="__main__")
        except SystemExit as e:
            if e.code not in (0, None):
                print(f"STOPPED at {step} (exit {e.code})")
                return int(e.code) if isinstance(e.code, int) else 1
        finally:
            sys.argv = argv
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="list calls and cost (default)")
    mode.add_argument("--live", action="store_true", help="make real, credit-costing calls")
    mode.add_argument("--coverage", action="store_true", help="rebuild phase 2 tables, no calls")
    mode.add_argument("--build", action="store_true", help="phases 4-8 from the raw files: clean, label, claims, "
                      "economy, compare, explore, platforms, findings, story, validate. No API calls")
    ap.add_argument("--phase", type=int, default=1, choices=sorted(PHASES))
    ap.add_argument("--channel", choices=["tiktok", "youtube", "reddit"])
    ap.add_argument("--part", help="a sub-step of a phase, e.g. rewords (phase 2) or dates (phase 3)")
    args = ap.parse_args(argv)

    if args.coverage:
        from pipeline import coverage
        coverage.main()
        return 0
    if args.build:
        return build()

    live = args.live
    settings = load_settings()
    words = load_search_words()
    client = ScrapeAtlasClient(dry_run=not live, phase=args.phase)
    if not live:
        # Show the whole plan and its cost; live runs still stop at the cap and resume.
        client.max_requests = 10**6
    print(f"Phase {args.phase}{' ' + args.channel if args.channel else ''}"
          f"{' ' + args.part if args.part else ''} - "
          f"{'LIVE' if live else 'DRY RUN (no calls made; per-run cap not applied to the plan)'}")

    stopped = None
    try:
        PHASES[args.phase](client, settings, words, args.channel, args.part)
    except ClientStop as stop:
        stopped = stop
        print(f"STOPPED: {stop}")

    if live:
        h = client.history
        ok = sum(r.ok for r in h)
        print(f"Requests: {len(h)} | succeeded: {ok} | failed: {len(h) - ok} | "
              f"items: {sum(r.items for r in h)} | credits this run: {sum(r.credits for r in h)}")
    else:
        print(client.plan_table())
    return 1 if (stopped and live) else 0


if __name__ == "__main__":
    sys.exit(main())
