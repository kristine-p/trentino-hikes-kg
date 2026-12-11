"""Load the teleology and the merged KG into a GraphDB repository.

Creates the repository if it does not exist (ruleset RDFS-Plus optimized) and replaces two named
graphs, so it can be run again after every build:
    http://knowdive.disi.unitn.it/graph/teleology   Phase 3 teleology (OWL)
    http://knowdive.disi.unitn.it/graph/kg          kg/trentino_hikes_kg.ttl (build_kg.py)

Usage, from the repository root, with GraphDB running (README "Load into GraphDB"):
    python "Phase 4 - Entity Definition/load_graphdb.py"
    python "Phase 4 - Entity Definition/load_graphdb.py" --url http://localhost:7200 --repository trentino-hikes-kg
"""

import argparse
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
TELEOLOGY = ROOT / "Phase 3 - Knowledge Definition" / "knowledge" / "trentino_hikes_kg_teleology.owl"
MERGED = HERE / "kg" / "trentino_hikes_kg.ttl"
GRAPHS = "http://knowdive.disi.unitn.it/graph/"

REPOSITORY_CONFIG = """\
@prefix rep: <http://www.openrdf.org/config/repository#> .
@prefix sr: <http://www.openrdf.org/config/repository/sail#> .
@prefix sail: <http://www.openrdf.org/config/sail#> .
@prefix graphdb: <http://www.ontotext.com/config/graphdb#> .
<#{id}> a rep:Repository ;
  rep:repositoryID "{id}" ;
  <http://www.w3.org/2000/01/rdf-schema#label> "Trentino hikes KG" ;
  rep:repositoryImpl [ rep:repositoryType "graphdb:SailRepository" ;
    sr:sailImpl [ sail:sailType "graphdb:Sail" ; graphdb:ruleset "rdfsplus-optimized" ] ] .
"""


def request(method, url, data=None, headers=None):
    req = urllib.request.Request(url, data=data, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(req) as r:
            return r.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        sys.exit(f"{method} {url}: {e.code} {e.read().decode('utf-8', 'replace')[:300]}")
    except urllib.error.URLError as e:
        sys.exit(f"GraphDB not reachable at {url} ({e.reason}): is it running?")


def create_repository(url, repo):
    existing = json.loads(request("GET", f"{url}/rest/repositories", headers={"Accept": "application/json"}))
    if any(r["id"] == repo for r in existing):
        return False
    boundary = uuid.uuid4().hex
    body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"config\"; filename=\"config.ttl\"\r\n"
            f"Content-Type: text/turtle\r\n\r\n{REPOSITORY_CONFIG.format(id=repo)}\r\n--{boundary}--\r\n")
    request("POST", f"{url}/rest/repositories", body.encode("utf-8"),
            {"Content-Type": f"multipart/form-data; boundary={boundary}"})
    return True


def replace_graph(url, repo, graph, path, content_type):
    service = f"{url}/repositories/{repo}/rdf-graphs/service?graph={urllib.parse.quote(GRAPHS + graph, safe='')}"
    request("PUT", service, path.read_bytes(), {"Content-Type": content_type})


def count(url, repo, query):
    q = urllib.parse.urlencode({"query": query}).encode("utf-8")
    out = request("POST", f"{url}/repositories/{repo}", q,
                  {"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/sparql-results+json"})
    return int(json.loads(out)["results"]["bindings"][0]["n"]["value"])


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--url", default="http://localhost:7200", help="GraphDB address")
    ap.add_argument("--repository", default="trentino-hikes-kg", help="repository id")
    args = ap.parse_args()
    url, repo = args.url.rstrip("/"), args.repository

    if not MERGED.exists():
        sys.exit(f"{MERGED.relative_to(ROOT)} not found: run build_kg.py first")
    print(f"repository {repo}: {'created' if create_repository(url, repo) else 'exists'}")
    replace_graph(url, repo, "teleology", TELEOLOGY, "application/rdf+xml")
    replace_graph(url, repo, "kg", MERGED, "text/turtle")
    for graph in ("teleology", "kg"):
        n = count(url, repo, f"SELECT (COUNT(*) AS ?n) WHERE {{ GRAPH <{GRAPHS}{graph}> {{ ?s ?p ?o }} }}")
        print(f"graph {GRAPHS}{graph}: {n} triples")
    print(f"open {url}, choose the repository {repo}, then SPARQL or Explore")


if __name__ == "__main__":
    main()
