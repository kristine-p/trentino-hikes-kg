"""Build the Language Teleontology (OWL, RDF/XML) from terms.csv and language_resource_table.csv.

Usage: python build_language_teleontology.py <language_dir> <output.owl> [version]
The output is RDF/XML in the layout Protégé writes, sorted by name, so a rebuild gives a clean diff.
"""
import csv, sys, collections, datetime
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

lang_dir, out = Path(sys.argv[1]), Path(sys.argv[2])
NS = "http://knowdive.disi.unitn.it/etype#"
VERSION = sys.argv[3] if len(sys.argv) > 3 else datetime.date.today().isoformat()

terms = [r for r in csv.DictReader(open(lang_dir / "terms.csv", encoding="utf-8")) if r["final_term"]]
lrt = list(csv.DictReader(open(lang_dir / "language_resource_table.csv", encoding="utf-8")))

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
    lit("rdfs:label", "Trentino Hikes KG - Language Teleontology"),
    lit("rdfs:comment", "Language teleontology (LTLO) of the Trentino Hikes KG (iTelos Phase 2, Language Definition): "
        "the words used for the entity types, object properties and data properties, each with its concept ID "
        "(UKC, reference vocabulary or custom THKG26-nn) and gloss. Generated from language/terms.csv and "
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
        body += [lit("rdfs:label", r["word"]), lit("rdfs:comment", r["gloss_en"]),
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
out.write_text("\n".join(lines) + "\n", encoding="utf-8")
counts = collections.Counter(r["kind"] for r in lrt)
print(dict(counts), "terms:", len(lrt))
