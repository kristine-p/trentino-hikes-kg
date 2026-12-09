"""Build the Language Teleontology (OWL, RDF/XML) from language_resource_table.csv and terms.csv.

Run from the repository root:
    python "Phase 2 - Language Definition/language/build_language_teleontology.py" [version]
The optional version (default: today) goes into owl:versionInfo. The input files are found next to
this script, and the output is written there as trentino_hikes_kg_language_teleontology.owl, in the
layout Protégé writes, sorted by name and with LF line endings, so a rebuild gives a clean diff.

The language teleontology has no domains, ranges or units: they are added in Phase 3 (knowledge
teleontology, see Phase 3 - Knowledge Definition/knowledge/build_knowledge_teleontology.py).
"""
import collections
import csv
import datetime
import sys
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

LANG_DIR = Path(__file__).resolve().parent
OUT = LANG_DIR / "trentino_hikes_kg_language_teleontology.owl"
NS = "http://knowdive.disi.unitn.it/etype#"
VERSION = sys.argv[1] if len(sys.argv) > 1 else datetime.date.today().isoformat()


def read_csv(name):
    with open(LANG_DIR / name, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


terms = [r for r in read_csv("terms.csv") if r["final_term"]]
lrt = read_csv("language_resource_table.csv")

# Consistency of the two files: every term has a row, and the etypes that use it are the same.
domains = collections.defaultdict(set)
for r in terms:
    if r["kind"] != "etype":
        domains[r["iri_local_name"]].add(r["domain"])
for r in lrt:
    if r["kind"] != "etype":
        n = r["iri_local_name"]
        used_by = {d.strip() for d in r["used_by"].split(",")}
        assert used_by == domains[n], f"{n}: used_by {sorted(used_by)} in the table, {sorted(domains[n])} in terms.csv"


def lit(tag, text, lang=True):
    l = ' xml:lang="en"' if lang else ""
    return f"        <{tag}{l}>{escape(text)}</{tag}>"


lines = ['<?xml version="1.0" encoding="utf-8"?>',
    '<rdf:RDF xmlns="http://knowdive.disi.unitn.it/etype#"',
    '     xml:base="http://knowdive.disi.unitn.it/etype"',
    '     xmlns:thkg="http://knowdive.disi.unitn.it/etype#"',
    '     xmlns:owl="http://www.w3.org/2002/07/owl#"',
    '     xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"',
    '     xmlns:xml="http://www.w3.org/XML/1998/namespace"',
    '     xmlns:xsd="http://www.w3.org/2001/XMLSchema#"',
    '     xmlns:rdfs="http://www.w3.org/2000/01/rdf-schema#">',
    '    <owl:Ontology rdf:about="http://knowdive.disi.unitn.it/etype">',
    lit("rdfs:label", "Trentino Hikes KG - Language Teleontology"),
    lit("rdfs:comment", "Language teleontology (LTLO) of the Trentino Hikes KG (iTelos Phase 2, Language Definition): "
        "the words used for the entity types, object properties and data properties, each with its gloss and "
        "concept ID (UKC, reference vocabulary or custom THKG26-nn). Generated from "
        "language/language_resource_table.csv."),
    lit("owl:versionInfo", VERSION, lang=False),
    '    </owl:Ontology>', ""]


def section(title):
    lines.extend(["", "    <!-- " + "/" * 90 + "\n    //\n    // " + title + "\n    //\n    " + "/" * 90 + " -->", ""])


ann = {
    "concept_id": "Concept ID of the term: a UKC concept (UKC-n), a reference vocabulary term (full URI) or a custom ID (THKG26-nn, N8).",
    "broader_concept_id": "For a custom term: the existing concept it is a kind of, i.e. its place in the concept hierarchy.",
    "alignment_status": "UKC (aligned to a UKC concept), external (aligned to a reference vocabulary term) or custom (custom ID).",
    "alignment_note": "The UKC sense chosen where the word has several, or why the term could not be aligned.",
}
section("Annotation properties")
for n, c in ann.items():
    lines += [f'    <!-- {NS}{n} -->', "",
              f'    <owl:AnnotationProperty rdf:about="{NS}{n}">',
              lit("rdfs:label", n), lit("rdfs:comment", c), "    </owl:AnnotationProperty>", ""]

tag = {"etype": "owl:Class", "object property": "owl:ObjectProperty", "data property": "owl:DatatypeProperty"}
titles = {"object property": "Object Properties", "data property": "Data properties", "etype": "Classes"}
seen = set()
for kind in ["object property", "data property", "etype"]:
    section(titles[kind])
    for r in sorted((r for r in lrt if r["kind"] == kind), key=lambda r: r["iri_local_name"]):
        n = r["iri_local_name"]
        assert n not in seen, f"{n} has more than one row in the table"
        seen.add(n)
        body = [f'    <!-- {NS}{n} -->', "", f'    <{tag[kind]} rdf:about="{NS}{n}">',
                lit("rdfs:label", r["word"]),
                lit("rdfs:comment", f'{r["gloss_en"]} ({r["concept_id"]})'),
                lit("thkg:concept_id", r["concept_id"], lang=False),
                lit("thkg:alignment_status", r["status"], lang=False)]
        if r["broader_concept_id"]:
            body.append(lit("thkg:broader_concept_id", r["broader_concept_id"], lang=False))
        if r["note"]:
            body.append(lit("thkg:alignment_note", r["note"]))
        if r["concept_id"].startswith("http"):
            body.append(f'        <rdfs:seeAlso rdf:resource={quoteattr(r["concept_id"])}/>')
        lines += body + [f"    </{tag[kind]}>", ""]

lines.append("</rdf:RDF>")
missing = {r["iri_local_name"] for r in terms} - seen
assert not missing, f"terms of terms.csv without a row in the table: {sorted(missing)}"
with open(OUT, "w", encoding="utf-8", newline="\n") as f:
    f.write("\n".join(lines) + "\n")
counts = collections.Counter(r["kind"] for r in lrt)
print(dict(counts), "terms:", len(lrt), "->", OUT.name)
