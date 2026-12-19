"""Run the SPARQL queries of the evaluation on GraphDB and save their results.

Runs every query in queries/ (the competency questions cqNN.rq, then the example on hand-set
values conditions_example.rq) on the repository loaded by load_graphdb.py (Phase 4), writes the
result to results/<name>.csv and prints the number of rows and the time of each query.

Usage, from the repository root, with GraphDB running:
    python Evaluation/run_queries.py
    python Evaluation/run_queries.py cq05 conditions_example    # only these queries
"""

import argparse
import csv
import io
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
QUERIES = HERE / "queries"
RESULTS = HERE / "results"


def run(url, repo, query):
    data = urllib.parse.urlencode({"query": query}).encode("utf-8")
    req = urllib.request.Request(f"{url}/repositories/{repo}", data,
                                 {"Accept": "text/csv", "Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            return r.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        sys.exit(f"query failed: {e.code} {e.read().decode('utf-8', 'replace')[:300]}")
    except urllib.error.URLError as e:
        sys.exit(f"GraphDB not reachable at {url} ({e.reason}): is it running?")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("queries", nargs="*", help="query names, e.g. cq01 or conditions_example (default: all)")
    ap.add_argument("--url", default="http://localhost:7200", help="GraphDB address")
    ap.add_argument("--repository", default="trentino-hikes-kg", help="repository id")
    args = ap.parse_args()

    # the CQs first, in order, then the other queries
    files = sorted(QUERIES.glob("*.rq"), key=lambda f: (not f.stem.startswith("cq"), f.stem))
    if args.queries:
        files = [f for f in files if f.stem in args.queries]
    RESULTS.mkdir(exist_ok=True)
    width = max([len(f.stem) for f in files] + [5])
    print(f"{'query':{width}} {'rows':>5} {'seconds':>8}  question")
    for f in files:
        text = f.read_text(encoding="utf-8")
        question = text.splitlines()[0].lstrip("# ").split("  ", 1)[-1]
        start = time.time()
        out = run(args.url.rstrip("/"), args.repository, text)
        seconds = time.time() - start
        rows = list(csv.reader(io.StringIO(out)))
        with open(RESULTS / f"{f.stem}.csv", "w", encoding="utf-8", newline="") as w:
            csv.writer(w, lineterminator="\n").writerows(rows)
        print(f"{f.stem:{width}} {len(rows) - 1:5} {seconds:8.2f}  {question[:70]}")


if __name__ == "__main__":
    main()
