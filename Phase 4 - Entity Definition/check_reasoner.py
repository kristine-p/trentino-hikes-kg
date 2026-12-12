"""Check the consistency of the KG together with the teleology with the HermiT reasoner.

1. Combines the Phase 3 teleology and kg/trentino_hikes_kg.ttl (build_kg.py) into one ontology,
   reasoner/trentino_hikes_kg_with_teleology.ttl (not committed, see .gitignore). Because the
   property declarations of the teleology are in the same file, the values and links of the KG
   are read as data and object property assertions, also when the file is opened in Protégé.
2. Runs HermiT on it (the HermiT jar that comes with the owlready2 package) and reports whether
   the ontology is consistent. Exit status 1 if it is not.

HermiT supports only the datatypes of the OWL 2 datatype map; ranges outside it (xsd:date) are
ignored by HermiT and listed in the output. build_kg.py checks those values instead.

With --test the script also adds a second value of a functional data property to one entity,
in a temporary copy, and checks that HermiT then finds the ontology inconsistent.

Usage, from the repository root, after build_kg.py:
    python "Phase 4 - Entity Definition/check_reasoner.py"
    python "Phase 4 - Entity Definition/check_reasoner.py" --test
    python "Phase 4 - Entity Definition/check_reasoner.py" --memory 6000

Java is looked for like in build_kg.py (KARMA_JAVA, JAVA_HOME, java); HermiT runs on Java 8
or later.
"""

import argparse
import importlib.util
import os
import subprocess
import sys
import tempfile
import time
from decimal import Decimal
from pathlib import Path

from rdflib import RDF, RDFS, OWL, XSD, Graph, Literal, URIRef

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_kg import HERE, MERGED, TELEOLOGY, find_java  # noqa: E402

OUT_DIR = HERE / "reasoner"
COMBINED = OUT_DIR / "trentino_hikes_kg_with_teleology.ttl"
KG_ONTOLOGY = URIRef("http://knowdive.disi.unitn.it/kg")

# Datatypes of the OWL 2 datatype map (OWL 2 Structural Specification, section 4) used by XSD.
OWL2_XSD = {"decimal", "integer", "nonNegativeInteger", "nonPositiveInteger", "positiveInteger",
            "negativeInteger", "long", "int", "short", "byte", "unsignedLong", "unsignedInt",
            "unsignedShort", "unsignedByte", "double", "float", "string", "normalizedString",
            "token", "language", "Name", "NCName", "NMTOKEN", "boolean", "hexBinary",
            "base64Binary", "anyURI", "dateTime", "dateTimeStamp"}


def hermit_classpath():
    spec = importlib.util.find_spec("owlready2")
    if spec is None:
        sys.exit("owlready2 is not installed: pip install -r requirements.txt")
    hermit = Path(spec.submodule_search_locations[0]) / "hermit"
    return os.pathsep.join([str(hermit), str(hermit / "HermiT.jar")])


def combine():
    teleology = Graph().parse(TELEOLOGY)
    old_header = set(teleology.subjects(RDF.type, OWL.Ontology))
    g = Graph()
    for prefix, ns in teleology.namespaces():
        g.bind(prefix, ns)
    for s, p, o in teleology:
        if s not in old_header and o not in old_header:
            g.add((s, p, o))
    g.add((KG_ONTOLOGY, RDF.type, OWL.Ontology))
    g.add((KG_ONTOLOGY, RDFS.comment, Literal(
        "Trentino Hikes KG: the Phase 3 teleology and kg/trentino_hikes_kg.ttl in one file, "
        "written by check_reasoner.py for the reasoner")))
    g.parse(MERGED)
    return g, teleology


def unsupported_ranges(teleology, nm):
    out = {}
    for p, r in teleology.subject_objects(RDFS.range):
        if str(r).startswith(str(XSD)) and str(r)[len(str(XSD)):] not in OWL2_XSD:
            out.setdefault(r.n3(nm), []).append(p.n3(nm))
    return out


def hermit(java, classpath, path, memory):
    cmd = [java, f"-Xmx{memory}M", "-cp", classpath, "org.semanticweb.HermiT.cli.CommandLine",
           "-k", "--ignoreUnsupportedDatatypes", path.resolve().as_uri()]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True)
    except OSError as e:
        sys.exit(f"cannot run Java ({java}): {e}. Set KARMA_JAVA to the java executable (README).")
    if result.returncode == 0 and "is satisfiable" in result.stdout:
        return True
    if "InconsistentOntologyException" in result.stderr:
        return False
    lines = [line for line in result.stderr.splitlines() if not line.startswith("Picked up")]
    sys.exit("HermiT failed:\n" + "\n".join(lines[:15]))


def other_value(value):
    """A different literal of the same datatype, for the test."""
    dt = value.datatype
    if dt == XSD.boolean:
        return Literal(not value.toPython(), datatype=dt)
    if dt in (XSD.integer, XSD.decimal):
        return Literal(str(Decimal(str(value)) + 1), datatype=dt)
    if dt in (None, XSD.string):
        return Literal(str(value) + " (test)", datatype=dt)
    return None


def test_case(g, teleology):
    """First (sorted) functional data property with a supported range, and its first subject."""
    functional = set(teleology.subjects(RDF.type, OWL.FunctionalProperty))
    data_props = set(teleology.subjects(RDF.type, OWL.DatatypeProperty))
    for p in sorted(functional & data_props):
        for s, v in sorted(g.subject_objects(p)):
            new = other_value(v)
            if new is not None:
                return s, p, new
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--test", action="store_true",
                    help="also check that a second value of a functional property is found")
    ap.add_argument("--memory", type=int, default=4000, help="Java heap for HermiT in MB")
    args = ap.parse_args()

    if not MERGED.exists():
        sys.exit(f"{MERGED.relative_to(HERE.parent)} not found: run build_kg.py first")
    java, classpath = find_java(), hermit_classpath()

    g, teleology = combine()
    OUT_DIR.mkdir(exist_ok=True)
    g.serialize(COMBINED, format="turtle", encoding="utf-8")
    print(f"combined teleology + KG: {len(g)} triples -> {COMBINED.relative_to(HERE.parent)}")
    for dt, props in sorted(unsupported_ranges(teleology, g.namespace_manager).items()):
        print(f"not supported by HermiT, ignored: {dt} (range of {', '.join(sorted(props))}); "
              f"its values are checked by build_kg.py")

    start = time.time()
    consistent = hermit(java, classpath, COMBINED, args.memory)
    print(f"HermiT: {'consistent' if consistent else 'INCONSISTENT'} ({time.time() - start:.1f} s)")

    if args.test:
        case = test_case(g, teleology)
        if case is None:
            sys.exit("test: no functional data property with a value to change")
        s, p, new = case
        g.add((s, p, new))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.nt"
            g.serialize(path, format="nt", encoding="utf-8")
            found = not hermit(java, classpath, path, args.memory)
        print(f"test: second value {new.n3()} of functional {p.n3(g.namespace_manager)} "
              f"on {s.n3(g.namespace_manager)}: {'inconsistent, as expected' if found else 'NOT FOUND'}")
        if not found:
            sys.exit(1)

    if not consistent:
        sys.exit(1)


if __name__ == "__main__":
    main()
