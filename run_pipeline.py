"""Rebuild the whole project from the sources: run every script of every phase, in order.

Steps (names for --from, --to and --only):
  download   Phase 1  download_data.py, profile_data.py   (internet; ~10-20 min)
  clean      Phase 2  the ten cleaning scripts
  link       Phase 3  the three linking scripts             (internet once: municipality boundaries)
  build      Phase 4  make_link_models.py, build_kg.py      (Karma, see the Phase 4 README)
  reasoner   Phase 4  check_reasoner.py                     (only with --reasoner; Java, a few minutes)
  graphdb    Phase 4  load_graphdb.py                       (only with --graphdb; GraphDB running)
  queries    Phase 5  run_queries.py                        (only with --graphdb)
  metrics    Phase 5  compute_metrics.py
  metadata   Phase 5  build_metadata.py

Each script is run with the Python of this environment, from the repository root; the pipeline
stops at the first script that fails. A full run replaces the data snapshot of the repository
(raw downloads, cleaned and linked tables, KG, metrics, metadata) with one of today: the report
describes the snapshot of 6 Dec 2026, so do not commit a rebuild unless that is intended
(`git checkout -- .` and `git clean` restore the committed files). The day of the hike in the
queries is set in their VALUES lines (Evaluation/queries/README.md): change it to a day the new
forecasts cover.

Usage, from the repository root:
    python run_pipeline.py --list                 # show the steps and the commands, run nothing
    python run_pipeline.py                        # everything except reasoner and GraphDB
    python run_pipeline.py --graphdb --reasoner   # everything
    python run_pipeline.py --from clean           # from the cleaning on, with the downloads in raw/
    python run_pipeline.py --only metrics metadata
"""

import argparse
import subprocess
import sys
import time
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
        steps.append((name, script, extra))
    return steps


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog="\n".join(__doc__.split("\n")[2:13]))
    ap.add_argument("--list", action="store_true", help="show the steps and commands, run nothing")
    ap.add_argument("--from", dest="start", choices=NAMES, help="first step")
    ap.add_argument("--to", dest="end", choices=NAMES, help="last step")
    ap.add_argument("--only", nargs="+", choices=NAMES, metavar="STEP", help="run only these steps")
    ap.add_argument("--graphdb", action="store_true", help="also load GraphDB and run the queries")
    ap.add_argument("--reasoner", action="store_true", help="also check the KG with HermiT")
    ap.add_argument("--force-osm", action="store_true", help="download the OpenStreetMap files again too")
    ap.add_argument("--skip-karma", action="store_true", help="build: only merge and check the files in kg/")
    ap.add_argument("--yes", action="store_true", help="do not ask before replacing the data snapshot")
    args = ap.parse_args()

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


if __name__ == "__main__":
    main()
