"""Starting point of the Knowledge Teleontology (OWL, RDF/XML): the Phase 2 language teleontology
plus the domains, ranges and units of the Phase 1 model, from terms.csv and language_resource_table.csv.

Copied on 8 Dec 2026 from the first version of the Phase 2 build script, which had the domains and
ranges; they belong to Phase 3, so the Phase 2 file no longer has them. To be revised in Phase 3
(e.g. superclasses, the datatype of date: xsd:date is not in the OWL 2 datatype map, so HermiT
rejects it, while Pellet accepts it).

Run from the repository root:
    python "Phase 3 - Knowledge Definition/build_knowledge_teleontology.py" [version]
It reads the two CSV files in Phase 2 - Language Definition/language/ and writes
trentino_hikes_kg_knowledge_teleontology.owl next to this script, with LF line endings.
"""
import csv, sys, collections, datetime
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

HERE = Path(__file__).resolve().parent
lang_dir = HERE.parent / "Phase 2 - Language Definition" / "language"
out = HERE / "trentino_hikes_kg_knowledge_teleontology.owl"
NS = "http://knowdive.disi.unitn.it/etype#"
VERSION = sys.argv[1] if len(sys.argv) > 1 else datetime.date.today().isoformat()


def read_csv(name):
    with open(lang_dir / name, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


terms = [r for r in read_csv("terms.csv") if r["final_term"]]
lrt = read_csv("language_resource_table.csv")

domains, ranges, units = collections.defaultdict(list), collections.defaultdict(set), collections.defaultdict(set)
for r in terms:
    if r["kind"] == "etype":
        continue
    n = r["iri_local_name"]
    if r["domain"] not in domains[n]:
        domains[n].append(r["domain"])
    ranges[n].add(r["range"])
    if r["unit"]:
        units[n].add(r["unit"])
for n, rg in ranges.items():
    assert len(rg) == 1, f"{n} has several ranges: {rg}"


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
    lit("rdfs:label", "Trentino Hikes KG - Knowledge Teleontology"),
    lit("rdfs:comment", "Knowledge teleontology of the Trentino Hikes KG (iTelos Phase 3, Knowledge Definition), "
        "starting point: the language teleontology of Phase 2 with the domains, ranges and units of the model. "
        "Generated from language/terms.csv and language/language_resource_table.csv."),
    lit("owl:versionInfo", VERSION, lang=False),
    '    </owl:Ontology>', ""]

def section(title):
    lines.extend(["", "    <!-- " + "/" * 90 + "\n    //\n    // " + title + "\n    //\n    " + "/" * 90 + " -->", ""])

ann = {
    "concept_id": "Concept ID of the term: a UKC concept (UKC-n), a reference vocabulary term (full URI) or a custom ID (THKG26-nn, N8).",
    "broader_concept_id": "For a custom term: the existing concept it is a kind of, i.e. its place in the concept hierarchy.",
    "alignment_status": "UKC (aligned to a UKC concept), external (aligned to a reference vocabulary term) or custom (custom ID).",
    "alignment_note": "The UKC sense chosen where the word has several, or why the term could not be aligned.",
    "unit": "The one fixed unit of the values of a data property (N4).",
}
section("Annotation properties")
for n, c in ann.items():
    lines += [f'    <!-- {NS}{n} -->', "",
              f'    <owl:AnnotationProperty rdf:about="{NS}{n}">',
              lit("rdfs:label", n), lit("rdfs:comment", c), "    </owl:AnnotationProperty>", ""]

def domain_xml(classes):
    if len(classes) == 1:
        return [f'        <rdfs:domain rdf:resource="{NS}{classes[0]}"/>']
    out = ["        <rdfs:domain>", "            <owl:Class>", '                <owl:unionOf rdf:parseType="Collection">']
    out += [f'                    <rdf:Description rdf:about="{NS}{c}"/>' for c in classes]
    return out + ["                </owl:unionOf>", "            </owl:Class>", "        </rdfs:domain>"]

tag = {"etype": "owl:Class", "object property": "owl:ObjectProperty", "data property": "owl:DatatypeProperty"}
titles = {"object property": "Object Properties", "data property": "Data properties", "etype": "Classes"}
seen = set()
for kind in ["object property", "data property", "etype"]:
    section(titles[kind])
    for r in sorted((r for r in lrt if r["kind"] == kind), key=lambda r: r["iri_local_name"]):
        n = r["iri_local_name"]
        assert n not in seen, n
        seen.add(n)
        body = [f'    <!-- {NS}{n} -->', "", f'    <{tag[kind]} rdf:about="{NS}{n}">']
        if kind != "etype":
            used_by = [d.strip() for d in r["used_by"].split(",")]
            assert set(used_by) == set(domains[n]), (n, used_by, domains[n])
            body += domain_xml(used_by)
            rg = next(iter(ranges[n]))
            if kind == "object property":
                assert any(x["iri_local_name"] == rg and x["kind"] == "etype" for x in lrt), (n, rg)
                body.append(f'        <rdfs:range rdf:resource="{NS}{rg}"/>')
            else:
                assert rg.startswith("xsd:"), (n, rg)
                body.append(f'        <rdfs:range rdf:resource="http://www.w3.org/2001/XMLSchema#{rg[4:]}"/>')
        body += [lit("rdfs:label", r["word"]), lit("rdfs:comment", f'{r["gloss_en"]} ({r["concept_id"]})'),
                 lit("thkg:concept_id", r["concept_id"], lang=False),
                 lit("thkg:alignment_status", r["status"], lang=False)]
        if r["broader_concept_id"]:
            body.append(lit("thkg:broader_concept_id", r["broader_concept_id"], lang=False))
        if r["note"]:
            body.append(lit("thkg:alignment_note", r["note"]))
        if kind == "data property":
            for u in sorted(units[n]):
                body.append(lit("thkg:unit", u))
        if r["concept_id"].startswith("http"):
            body.append(f'        <rdfs:seeAlso rdf:resource={quoteattr(r["concept_id"])}/>')
        lines += body + [f"    </{tag[kind]}>", ""]

lines.append("</rdf:RDF>")
missing = {r["iri_local_name"] for r in terms} - seen
assert not missing, f"terms without a Language Resource Table row: {missing}"
with open(out, "w", encoding="utf-8", newline="\n") as f:
    f.write("\n".join(lines) + "\n")
counts = collections.Counter(r["kind"] for r in lrt)
print(dict(counts), "terms:", len(lrt), "->", out.name)
