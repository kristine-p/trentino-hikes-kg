"""Rebuild the whole project from the sources: run every script of every phase, in order.

You do not need this to use the KG: the KG in the repository is ready to query (README, "Using
the KG"). But it is a snapshot of 6 Dec 2026: the observations of the 7 days before and the
forecasts for 6-11 Dec. To plan a real hike, rebuild it: the data is downloaded today, so the KG
has the observations of the last 7 days and the forecasts for today and the next 5 days.

I want to ...                                          run (from the repository root)
  see the steps without running anything               python run_pipeline.py --list
  rebuild everything, ready to query, no questions     python run_pipeline.py --auto
    (start GraphDB first: README, "Using the KG")
  the same, next to the KG of the report in GraphDB    python run_pipeline.py --auto --repository <name>
  rebuild the KG only (load it into GraphDB later)     python run_pipeline.py
  go on after a step that failed                       python run_pipeline.py --from <step>

Options, combinable with the commands above:
  --auto       everything needed to query, with no questions: --yes and --graphdb; checks first
               that GraphDB is running
  --repository <name>   load the new KG into this GraphDB repository (default: trentino-hikes-kg,
               the KG of the report, which the rebuild replaces)
  --yes        do not ask before starting; adds no steps
  --graphdb    also load the new KG into GraphDB and run the queries (GraphDB running)
  --reasoner   also check the KG for contradictions with HermiT (Java, a few minutes);
               a check for developers, not needed to query the KG
  --force-osm  also download the OpenStreetMap data again (the weather, forecasts and public
               transport are always downloaded again)

Steps (names for --from, --to and --only):
  download   Phase 1  download_data.py, profile_data.py   (internet; ~10-20 min)
  clean      Phase 2  the ten cleaning scripts
  link       Phase 3  the three linking scripts             (internet once: municipality boundaries)
  build      Phase 4  make_link_models.py, build_kg.py      (Karma, see the Phase 4 README)
  reasoner   Phase 4  check_reasoner.py                     (only with --reasoner)
  graphdb    Phase 4  load_graphdb.py                       (only with --graphdb)
  queries    Phase 5  run_queries.py                        (only with --graphdb)
  metrics    Phase 5  compute_metrics.py
  metadata   Phase 5  build_metadata.py

Each script is run with the Python of this environment, from the repository root; the pipeline
stops at the first script that fails. A rebuild replaces the files of the repository (raw
downloads, cleaned and linked tables, KG, metrics, metadata) with those of today, while the report
describes the snapshot of 6 Dec 2026: rebuild in a separate clone, or do not commit the result
(`git checkout -- .` restores it). The day of the hike is set in the VALUES lines of the queries
(Evaluation/queries/README.md): change it to a day the new forecasts cover.
"""

import argparse
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
P1 = "Phase 1 - Purpose Definition/information_gathering"
P2 = "Phase 2 - Language Definition/cleaning"
P3 = "Phase 3 - Knowledge Definition/linking"
P4 = "Phase 4 - Entity Definition"

# (step, script, arguments); the order is the order of the READMEs of the phases
STEPS = [
    ("download", f"{P1}/download_data.py", []),
    ("download", f"{P1}/profile_data.py", []),
    ("clean", f"{P2}/clean_trails.py", []),
    ("clean", f"{P2}/clean_points_of_interest.py", []),
    ("clean", f"{P2}/clean_municipalities.py", []),
    ("clean", f"{P2}/clean_car_parks.py", []),
    ("clean", f"{P2}/clean_lifts.py", []),
    ("clean", f"{P2}/clean_transport.py", []),
    ("clean", f"{P2}/clean_weather.py", []),
    ("clean", f"{P2}/clean_forecasts.py", []),
    ("clean", f"{P2}/clean_elevation.py", []),
    ("clean", f"{P2}/clean_rules.py", []),
    ("link", f"{P3}/link_trails.py", []),
    ("link", f"{P3}/link_trailheads_lifts.py", []),
    ("link", f"{P3}/link_municipalities.py", []),
    ("build", f"{P4}/make_link_models.py", []),
    ("build", f"{P4}/build_kg.py", []),
    ("reasoner", f"{P4}/check_reasoner.py", []),
    ("graphdb", f"{P4}/load_graphdb.py", []),
    ("queries", "Evaluation/run_queries.py", []),
    ("metrics", "Evaluation/compute_metrics.py", []),
    ("metadata", "Metadata/build_metadata.py", []),
]
NAMES = list(dict.fromkeys(s for s, _, _ in STEPS))
OPTIONAL = {"reasoner": "reasoner", "graphdb": "graphdb", "queries": "graphdb"}   # step -> option


GRAPHDB = "http://localhost:7200"


def graphdb_running():
    try:
        with urllib.request.urlopen(f"{GRAPHDB}/rest/repositories", timeout=5):
            return True
    except (urllib.error.URLError, OSError):
        return False


def selected(args):
    names = NAMES
    if args.only:
        names = [n for n in NAMES if n in args.only]
    else:
        start = NAMES.index(args.start) if args.start else 0
        end = NAMES.index(args.end) + 1 if args.end else len(NAMES)
        names = NAMES[start:end]
        # optional steps run with their option, or when named in --from / --to
        names = [n for n in names if n not in OPTIONAL or getattr(args, OPTIONAL[n]) or n in (args.start, args.end)]
    steps = []
    for name, script, extra in STEPS:
        if name not in names:
            continue
        extra = list(extra)
        if name == "download" and script.endswith("download_data.py") and args.force_osm:
            extra.append("--force")
        if script.endswith("build_kg.py") and args.skip_karma:
            extra.append("--skip-karma")
        if name in ("graphdb", "queries") and args.repository:
            extra += ["--repository", args.repository]
        steps.append((name, script, extra))
    return steps


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog="\n".join(__doc__.split("\n")[2:]))
    ap.add_argument("--list", action="store_true", help="show the steps and commands, run nothing")
    ap.add_argument("--from", dest="start", choices=NAMES, help="first step")
    ap.add_argument("--to", dest="end", choices=NAMES, help="last step")
    ap.add_argument("--only", nargs="+", choices=NAMES, metavar="STEP", help="run only these steps")
    ap.add_argument("--graphdb", action="store_true", help="also load the new KG into GraphDB and run the queries (GraphDB running); needed to query it")
    ap.add_argument("--reasoner", action="store_true", help="also check the KG with HermiT (a check for developers, not needed to query)")
    ap.add_argument("--force-osm", action="store_true", help="download the OpenStreetMap files again too")
    ap.add_argument("--skip-karma", action="store_true", help="build: only merge and check the files in kg/")
    ap.add_argument("--yes", action="store_true", help="do not ask before starting; adds no steps")
    ap.add_argument("--auto", action="store_true",
                    help="everything for querying, with no questions: --yes and --graphdb (checks first that GraphDB is running)")
    ap.add_argument("--repository", help="GraphDB repository for the new KG (default: trentino-hikes-kg, the KG of the report)")
    args = ap.parse_args()
    if args.auto:
        args.yes = args.graphdb = True

    steps = selected(args)
    if not steps:
        sys.exit("no step selected")
    for name, script, extra in steps:
        if not (ROOT / script).exists():
            sys.exit(f"script not found: {script}")
    if args.list:
        for name, script, extra in steps:
            print(f"{name:9} python \"{script}\" {' '.join(extra)}".rstrip())
        return

    if {n for n, _, _ in steps} & {"graphdb", "queries"} and not graphdb_running():
        sys.exit(f"GraphDB is not reachable at {GRAPHDB}: start it first (README, \"Using the KG\")")

    replaces = {n for n, _, _ in steps} & {"download", "clean", "link", "build"}
    if replaces and not args.yes:
        print("This replaces the data snapshot in the repository (steps: " + ", ".join(
            n for n in NAMES if n in replaces) + ").\nDo not commit the result unless you mean to "
            "replace the snapshot of the report; `git checkout -- .` restores it.")
        if input("Continue? [y/N] ").strip().lower() not in ("y", "yes"):
            sys.exit("stopped")

    total = time.time()
    for i, (name, script, extra) in enumerate(steps, 1):
        print(f"\n=== [{i}/{len(steps)}] {name}: {script} {' '.join(extra)}".rstrip(), flush=True)
        start = time.time()
        result = subprocess.run([sys.executable, str(ROOT / script)] + extra, cwd=ROOT)
        if result.returncode != 0:
            sys.exit(f"\nstopped: {script} failed (exit status {result.returncode}); fix it and go on "
                     f"with --from {name}")
        print(f"=== {script}: done in {time.time() - start:.0f} s", flush=True)
    print(f"\nall {len(steps)} scripts done in {(time.time() - total) / 60:.1f} min")
    if {n for n, _, _ in steps} & {"graphdb"}:
        print(f"The KG is in GraphDB, repository {args.repository or 'trentino-hikes-kg'}: open {GRAPHDB}, choose the "
              "repository, paste a query of Evaluation/queries and set the day of your hike in its VALUES lines.")


if __name__ == "__main__":
    main()
