"""Build the Trentino Hikes KG from the Karma models and check it against the teleology.

For every model `mapping/<table>-model.ttl` this script
  1. finds `<table>.csv` in the Phase 2 cleaned data or the Phase 3 linked data,
  2. applies the model to it with Karma's batch tool (karma-offline, OfflineRdfGenerator),
  3. writes the result, sorted and with prefixes, to `kg/<table>.ttl`;
then it merges all `kg/<table>.ttl` into `kg/trentino_hikes_kg.ttl` and checks the merged KG
against the teleology of Phase 3 (classes, properties, domains, ranges, datatypes,
functional properties, IRIs). Errors make the script exit with status 1.

Usage, from the repository root:
    python "Phase 4 - Entity Definition/build_kg.py"                 # all models
    python "Phase 4 - Entity Definition/build_kg.py" difficulty_level  # only these tables, then merge + check
    python "Phase 4 - Entity Definition/build_kg.py" --skip-karma    # only merge + check the kg/ files

Java is looked for in this order: the KARMA_JAVA environment variable (path of the java
executable), `/usr/libexec/java_home -v 1.8` on macOS, JAVA_HOME, `java`. Building Karma
needs Java 8; the batch tool also ran on Java 21 (see README).
The karma-offline jar is taken from KARMA_OFFLINE_JAR, by default
~/Web-Karma/karma-offline/target/karma-offline-0.0.1-SNAPSHOT-shaded.jar (see README).
"""

import argparse
import csv
import os
import platform
import re
import subprocess
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

from rdflib import RDF, RDFS, OWL, XSD, Graph, Literal, Namespace
from rdflib.collection import Collection

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
MAPPING = HERE / "mapping"
KG = HERE / "kg"
MERGED = KG / "trentino_hikes_kg.ttl"
TELEOLOGY = ROOT / "Phase 3 - Knowledge Definition" / "knowledge" / "trentino_hikes_kg_teleology.owl"
DATA_DIRS = [
    ROOT / "Phase 2 - Language Definition" / "data" / "cleaned",
    ROOT / "Phase 3 - Knowledge Definition" / "data" / "linked",
]

ETYPE = Namespace("http://knowdive.disi.unitn.it/etype#")
ENTITY = Namespace("http://knowdive.disi.unitn.it/entity#")
LOCAL_NAME_CHARS = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_")
MODEL_SUFFIX = "-model.ttl"

DEFAULT_JAR = Path.home() / "Web-Karma" / "karma-offline" / "target" / "karma-offline-0.0.1-SNAPSHOT-shaded.jar"


# ---------------------------------------------------------------- Karma

def find_java():
    if os.environ.get("KARMA_JAVA"):
        return os.environ["KARMA_JAVA"]
    if platform.system() == "Darwin":
        try:
            home = subprocess.run(["/usr/libexec/java_home", "-v", "1.8"], capture_output=True,
                                  text=True, check=True).stdout.strip()
            return str(Path(home) / "bin" / "java")
        except (OSError, subprocess.CalledProcessError):
            pass
    if os.environ.get("JAVA_HOME"):
        return str(Path(os.environ["JAVA_HOME"]) / "bin" / "java")
    return "java"


def find_csv(table):
    found = [d / f"{table}.csv" for d in DATA_DIRS if (d / f"{table}.csv").exists()]
    if len(found) != 1:
        where = ", ".join(str(d.relative_to(ROOT)) for d in DATA_DIRS)
        sys.exit(f"{table}.csv: expected in exactly one of {where}, found {len(found)}")
    return found[0]


def run_karma(table, java, jar):
    model = MAPPING / f"{table}{MODEL_SUFFIX}"
    source = find_csv(table)
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / f"{table}.nt"
        cmd = [java, "-cp", str(jar), "edu.isi.karma.rdf.OfflineRdfGenerator",
               "--sourcetype", "CSV", "--filepath", str(source), "--modelfilepath", str(model),
               "--sourcename", table, "--encoding", "UTF-8", "--outputfile", str(out)]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0 or not out.exists():
            print(result.stdout[-3000:], result.stderr[-3000:], sep="\n")
            sys.exit(f"{table}: karma-offline failed (exit {result.returncode})")
        g = Graph()
        g.parse(out, format="turtle")  # Karma writes N-Triples, a subset of Turtle
    write_turtle(g, KG / f"{table}.ttl")
    return g, source


def write_turtle(g, path):
    g.bind("thkg", ETYPE)
    g.bind("entity", ENTITY)
    g.bind("xsd", XSD)
    path.parent.mkdir(parents=True, exist_ok=True)
    # rdflib sorts subjects and predicates, so the file only changes when the triples change
    # "\n" line ends on every system, so a run on Windows does not change the files in git
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(g.serialize(format="turtle"))


def all_tables():
    return sorted(p.stem for d in DATA_DIRS for p in d.glob("*.csv"))


def table_name(cls):
    """File name of an etype: PointOfInterest -> point_of_interest."""
    return re.sub(r"(?<!^)(?=[A-Z])", "_", str(cls).split("#")[-1]).lower()


def csv_rows(path):
    with open(path, newline="", encoding="utf-8") as f:
        return sum(1 for _ in csv.DictReader(f))


# ---------------------------------------------------------------- teleology

def load_teleology():
    t = Graph().parse(TELEOLOGY)
    classes = set(t.subjects(RDF.type, OWL.Class)) - {OWL.Thing}
    obj_props = set(t.subjects(RDF.type, OWL.ObjectProperty))
    data_props = set(t.subjects(RDF.type, OWL.DatatypeProperty))
    functional = set(t.subjects(RDF.type, OWL.FunctionalProperty))

    def classes_of(node):
        union = t.value(node, OWL.unionOf)
        return set(Collection(t, union)) if union is not None else {node}

    domain = {p: set().union(*(classes_of(d) for d in t.objects(p, RDFS.domain)))
              for p in obj_props | data_props}
    rng = {p: t.value(p, RDFS.range) for p in obj_props | data_props}
    return classes, obj_props, data_props, functional, domain, rng


# ---------------------------------------------------------------- check

def created_entities(classes):
    """The entities each etype table creates: those of its class in kg/<etype>.ttl. Link files
    also type both ends of a link (the nodes of a Karma model have a class), so a type alone does
    not show that an entity exists. Returns {entity: table} and the etype tables in kg/."""
    created, mapped = {}, set()
    for cls in classes:
        table = table_name(cls)
        part = KG / f"{table}.ttl"
        if part.exists():
            mapped.add(table)
            for e in Graph().parse(part, format="turtle").subjects(RDF.type, cls):
                created[e] = table
    return created, mapped


def check(g, created, mapped):
    """Check the merged KG. created, mapped: from created_entities(). Every subject and object
    of an object property must be created by its own etype table: an error if that table is
    mapped (a wrong IRI, or a row missing in the table), a warning while it is not."""
    classes, obj_props, data_props, functional, domain, rng = load_teleology()
    errors, warnings = [], []
    not_created = defaultdict(set)  # etype table -> IRIs used in links that it does not create
    types = defaultdict(set)
    for s, o in g.subject_objects(RDF.type):
        types[s].add(o)

    # IRIs and types of the entities
    for s in set(g.subjects()):
        if not str(s).startswith(str(ENTITY)):
            errors.append(f"subject outside the entity namespace: {s}")
        elif not set(str(s)[len(ENTITY):]) <= LOCAL_NAME_CHARS:
            errors.append(f"local name with characters other than letters, digits, - and _: {s}")
        if len(types[s]) > 1:
            errors.append(f"{s} has {len(types[s])} types: {sorted(map(str, types[s]))}")
    for s, cs in types.items():
        for c in cs - classes:
            errors.append(f"{s}: type {c} is not a class of the teleology")

    # properties
    per_subject = Counter()
    for s, p, o in g:
        if p == RDF.type:
            continue
        per_subject[(s, p)] += 1
        if p in data_props:
            if not isinstance(o, Literal):
                errors.append(f"{s} {p}: data property with a non-literal value {o}")
                continue
            datatype = o.datatype or XSD.string  # a plain literal is an xsd:string (RDF 1.1)
            if datatype != rng[p]:
                errors.append(f"{s} {p} {o!r}: datatype {datatype}, teleology range {rng[p]}")
            elif o.ill_typed:
                errors.append(f"{s} {p} {o!r}: not a valid {datatype.split('#')[-1]}")
            if str(o) == "":
                errors.append(f"{s} {p}: empty literal (an empty cell must give no triple)")
        elif p in obj_props:
            if isinstance(o, Literal) or not str(o).startswith(str(ENTITY)):
                errors.append(f"{s} {p}: object property with value {o!r} outside the entity namespace")
                continue
            if types[o] and rng[p] not in types[o]:
                errors.append(f"{s} {p} {o}: object of type {sorted(map(str, types[o]))}, range {rng[p]}")
            prefix = str(ENTITY) + table_name(rng[p]) + "_"
            if not str(o).startswith(prefix):
                errors.append(f"{s} {p} {o}: a link IRI takes the prefix of the target etype, {prefix}")
            if o not in created:
                not_created[table_name(rng[p])].add((o, f"object of {p.split('#')[-1]}"))
        else:
            errors.append(f"{s}: property {p} is not in the teleology")
            continue
        if types[s] and not types[s] & domain[p]:
            errors.append(f"{s} {p}: subject of type {sorted(map(str, types[s]))}, not in the domain")
        if p in obj_props and s not in created:
            owner = sorted(table_name(c) for c in types[s]) or [str(s)[len(ENTITY):].rsplit("_", 1)[0]]
            not_created[owner[0]].add((s, f"subject of {p.split('#')[-1]}"))
    for (s, p), n in per_subject.items():
        if p in functional and n > 1:
            errors.append(f"{s} {p}: {n} values for a functional property")
    for table, iris in sorted(not_created.items()):
        if table in mapped:
            for e, role in sorted(iris):
                errors.append(f"{e} ({role}) is not created by kg/{table}.ttl: wrong IRI or missing row?")
        else:
            example = min(str(e) for e, _ in iris)
            warnings.append(f"{len({e for e, _ in iris})} entities used in links wait for the "
                            f"etype table {table} (not mapped yet), e.g. {example}")
    return errors, warnings


def check_counts(classes):
    """Each etype table gives one entity per CSV row, with the prefix of its etype: fewer
    entities mean that two identifiers became the same IRI (or an identifier is empty)."""
    errors = []
    for cls in sorted(classes):
        table = table_name(cls)
        part = KG / f"{table}.ttl"
        if not part.exists():
            continue
        g = Graph().parse(part, format="turtle")
        entities = set(g.subjects(RDF.type, cls))
        rows = csv_rows(find_csv(table))
        if len(entities) != rows:
            errors.append(f"{table}: {len(entities)} entities of {cls.split('#')[-1]} for {rows} rows "
                          f"(identifiers that give the same IRI, or empty identifiers?)")
        prefix = str(ENTITY) + table + "_"
        wrong = sorted(str(e) for e in entities if not str(e).startswith(prefix))
        if wrong:
            errors.append(f"{table}: {len(wrong)} IRIs without the prefix {prefix}, e.g. {wrong[0]}")
    return errors


def summarise(messages, limit=15):
    """The first messages, to keep the output short."""
    out = []
    for m in messages[:limit]:
        out.append("  " + m)
    if len(messages) > limit:
        out.append(f"  ... and {len(messages) - limit} more")
    return out


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("tables", nargs="*", help="tables to run through Karma (default: all models)")
    ap.add_argument("--skip-karma", action="store_true", help="only merge and check the files in kg/")
    args = ap.parse_args()

    models = sorted(p.name[:-len(MODEL_SUFFIX)] for p in MAPPING.glob(f"*{MODEL_SUFFIX}"))
    unknown = set(args.tables) - set(models)
    if unknown:
        sys.exit(f"no model in mapping/ for: {', '.join(sorted(unknown))}")

    if not args.skip_karma:
        jar = Path(os.environ.get("KARMA_OFFLINE_JAR", DEFAULT_JAR))
        if not jar.exists():
            sys.exit(f"karma-offline jar not found: {jar} (set KARMA_OFFLINE_JAR, see README)")
        java = find_java()
        print(f"{'table':45} {'rows':>7} {'typed IRIs':>10} {'triples':>8}")
        for table in args.tables or models:
            g, source = run_karma(table, java, jar)
            entities = len(set(g.subjects(RDF.type)))
            print(f"{table:45} {csv_rows(source):7} {entities:10} {len(g):8}")

    merged = Graph()
    parts = sorted(p for p in KG.glob("*.ttl") if p != MERGED)
    for part in parts:
        merged.parse(part, format="turtle")
    write_turtle(merged, MERGED)
    print(f"\nmerged {len(parts)} files into {MERGED.relative_to(ROOT)}: {len(merged)} triples, "
          f"{len(set(merged.subjects(RDF.type)))} typed entities")
    missing = sorted(set(models) - {p.stem for p in parts})
    if missing:
        print(f"models without output in kg/ (run without --skip-karma): {', '.join(missing)}")
    unmapped = sorted(set(all_tables()) - {p.stem for p in parts})
    if unmapped:
        print(f"{len(unmapped)} tables not mapped yet: {', '.join(unmapped)}")

    classes = load_teleology()[0]
    created, mapped = created_entities(classes)
    errors, warnings = check(merged, created, mapped)
    errors += check_counts(classes)
    print(f"\ncheck against {TELEOLOGY.relative_to(ROOT)}: {len(errors)} errors, {len(warnings)} warnings")
    if warnings:
        print("warnings:", *summarise(sorted(set(warnings))), sep="\n")
    if errors:
        print("errors:", *summarise(errors), sep="\n")
        sys.exit(1)


if __name__ == "__main__":
    main()
