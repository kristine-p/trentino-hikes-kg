"""Build the Teleology (OWL, RDF/XML) of the Trentino Hikes KG: the flat schema the data is mapped onto.

Run from the repository root:
    python "Phase 3 - Knowledge Definition/knowledge/build_teleology.py" [version]
The optional version (default: today) goes into owl:versionInfo.

Input   knowledge/alignment_table.csv     range and functional flag of every property
        Phase 2 language/terms.csv, language/language_resource_table.csv
                                          labels, glosses, concept IDs, units, users of each term
Output  knowledge/trentino_hikes_kg_teleology.owl (Protégé layout, sorted, LF)

The teleology is the knowledge teleontology without the reference ontologies (L19): only our 17
etypes, all directly under owl:Thing; no KTLO or other reference classes, no rdfs:subPropertyOf or
skos:closeMatch; the domain of every property is the etype that uses it, or the union of the
etypes that use it (a domain on a KTLO class, such as openstreetmap_place, is replaced by these
etypes). Ranges and owl:FunctionalProperty are as in the knowledge teleontology. The annotations
of the language teleontology are kept (label, gloss + concept ID, concept ID, alignment status,
broader concept, note, unit).

Checks (the script stops with a message): the alignment table has exactly the terms of the
Language Resource Table with the same kind and range, and every range of an object property is
one of our etypes.
"""
import collections
import csv
import datetime
import sys
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

HERE = Path(__file__).resolve().parent
LANG_DIR = HERE.parent.parent / "Phase 2 - Language Definition" / "language"
OUT = HERE / "trentino_hikes_kg_teleology.owl"
VERSION = sys.argv[1] if len(sys.argv) > 1 else datetime.date.today().isoformat()

NS = "http://knowdive.disi.unitn.it/etype#"
ONTOLOGY_IRI = "http://knowdive.disi.unitn.it/etype/teleology"
XSD = "http://www.w3.org/2001/XMLSchema#"
OWL_THING = "http://www.w3.org/2002/07/owl#Thing"
KIND_TAG = {"etype": "owl:Class", "object_property": "owl:ObjectProperty", "data_property": "owl:DatatypeProperty"}
LRT_KIND = {"etype": "etype", "object property": "object_property", "data property": "data_property"}


def read_csv(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def fail(msg):
    sys.exit(f"ERROR: {msg}")


# ------------------------------------------------------------------ read and check the inputs
rows = {r["term"]: r for r in read_csv(HERE / "alignment_table.csv")}
lrt = {r["iri_local_name"]: r for r in read_csv(LANG_DIR / "language_resource_table.csv")}
terms = [r for r in read_csv(LANG_DIR / "terms.csv") if r["final_term"]]

if set(rows) != set(lrt):
    fail(f"alignment table and Language Resource Table differ: only in the table {sorted(set(rows) - set(lrt))}, "
         f"only in the LRT {sorted(set(lrt) - set(rows))}")
ranges, units = {}, collections.defaultdict(set)
for t in terms:
    if t["kind"] != "etype":
        ranges[t["iri_local_name"]] = t["range"]
        if t["unit"]:
            units[t["iri_local_name"]].add(t["unit"])
etypes = {n for n, r in rows.items() if r["kind"] == "etype"}
for n, r in rows.items():
    if LRT_KIND[lrt[n]["kind"]] != r["kind"]:
        fail(f"{n}: kind {r['kind']} in the table, {lrt[n]['kind']} in the LRT")
    if r["kind"] == "etype":
        continue
    if r["range"] != ranges[n]:
        fail(f"{n}: range {r['range']} in the table, {ranges[n]} in terms.csv")
    if r["kind"] == "object_property" and r["range"] not in etypes:
        fail(f"{n}: range {r['range']} is not an etype")


def users(n):
    """The etypes that use a property (Language Resource Table), i.e. its teleology domain."""
    return sorted(d.strip() for d in lrt[n]["used_by"].split(","))


# ------------------------------------------------------------------------------ write the OWL
def lit(tag, text, lang=True):
    lng = ' xml:lang="en"' if lang else ""
    return f"        <{tag}{lng}>{escape(text)}</{tag}>"


def res(tag, iri):
    return f"        <{tag} rdf:resource={quoteattr(iri)}/>"


def header(title):
    lines.extend(["", "    <!-- " + "/" * 90 + "\n    //\n    // " + title + "\n    //\n    " + "/" * 90 + " -->", ""])


def domain_xml(classes):
    if len(classes) == 1:
        return [res("rdfs:domain", NS + classes[0])]
    out = ["        <rdfs:domain>", "            <owl:Class>", '                <owl:unionOf rdf:parseType="Collection">']
    out += [f'                    <rdf:Description rdf:about="{NS}{c}"/>' for c in classes]
    return out + ["                </owl:unionOf>", "            </owl:Class>", "        </rdfs:domain>"]


lines = ['<?xml version="1.0" encoding="utf-8"?>',
         f'<rdf:RDF xmlns="{NS}"',
         f'     xml:base="{ONTOLOGY_IRI}"',
         f'     xmlns:thkg="{NS}"',
         '     xmlns:owl="http://www.w3.org/2002/07/owl#"',
         '     xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"',
         '     xmlns:xml="http://www.w3.org/XML/1998/namespace"',
         '     xmlns:xsd="http://www.w3.org/2001/XMLSchema#"',
         '     xmlns:rdfs="http://www.w3.org/2000/01/rdf-schema#">',
         f'    <owl:Ontology rdf:about="{ONTOLOGY_IRI}">',
         lit("rdfs:label", "Trentino Hikes KG - Teleology"),
         lit("rdfs:comment", "Teleology of the Trentino Hikes KG (iTelos Phase 3, Knowledge Definition): the flat schema "
             "of the KG, onto which the data is mapped in Phase 4. Our etypes only, each property with the etypes "
             "that use it as domain. Generated from knowledge/alignment_table.csv and the Phase 2 language files; "
             "the alignment to the reference ontologies is in the knowledge teleontology."),
         lit("owl:versionInfo", VERSION, lang=False),
         "    </owl:Ontology>"]

ann = {
    "concept_id": "Concept ID of the term: a UKC concept (UKC-n), a reference vocabulary term (full URI) or a custom ID (THKG26-nn, N8).",
    "broader_concept_id": "For a custom term: the existing concept it is a kind of, i.e. its place in the concept hierarchy.",
    "alignment_status": "UKC (aligned to a UKC concept), external (aligned to a reference vocabulary term) or custom (custom ID).",
    "alignment_note": "The UKC sense chosen where the word has several, or why the term could not be aligned.",
    "unit": "The one fixed unit of the values of a data property (N4).",
}
header("Annotation properties")
for n in sorted(ann):
    lines += [f"    <!-- {NS}{n} -->", "", f'    <owl:AnnotationProperty rdf:about="{NS}{n}">',
              lit("rdfs:label", n), lit("rdfs:comment", ann[n]), "    </owl:AnnotationProperty>", ""]

for title, kind in [("Object Properties", "object_property"), ("Data properties", "data_property"), ("Classes", "etype")]:
    header(title)
    for n in sorted(x for x in rows if rows[x]["kind"] == kind):
        r, l = rows[n], lrt[n]
        lines += [f"    <!-- {NS}{n} -->", "", f'    <{KIND_TAG[kind]} rdf:about="{NS}{n}">']
        if kind == "etype":
            lines.append(res("rdfs:subClassOf", OWL_THING))
        else:
            if r["functional"] == "yes":
                lines.append(res("rdf:type", "http://www.w3.org/2002/07/owl#FunctionalProperty"))
            lines += domain_xml(users(n))
            rg = r["range"]
            lines.append(res("rdfs:range", XSD + rg[4:] if rg.startswith("xsd:") else NS + rg))
        lines += [lit("rdfs:label", l["word"]), lit("rdfs:comment", f'{l["gloss_en"]} ({l["concept_id"]})'),
                  lit("thkg:concept_id", l["concept_id"], lang=False),
                  lit("thkg:alignment_status", l["status"], lang=False)]
        if l["broader_concept_id"]:
            lines.append(lit("thkg:broader_concept_id", l["broader_concept_id"], lang=False))
        if l["note"]:
            lines.append(lit("thkg:alignment_note", l["note"]))
        for u in sorted(units[n]):
            lines.append(lit("thkg:unit", u))
        if l["concept_id"].startswith("http"):
            lines.append(res("rdfs:seeAlso", l["concept_id"]))
        lines += [f"    </{KIND_TAG[kind]}>", ""]
lines.append("</rdf:RDF>")

with open(OUT, "w", encoding="utf-8", newline="\n") as f:
    f.write("\n".join(lines) + "\n")

count = collections.Counter(r["kind"] for r in rows.values())
union = sum(1 for n, r in rows.items() if r["kind"] != "etype" and len(users(n)) > 1)
print(f"{OUT.name} (version {VERSION})")
print(f"   etypes {count['etype']}, object properties {count['object_property']}, "
      f"data properties {count['data_property']}; union domains {union}; "
      f"functional {sum(r['functional'] == 'yes' for r in rows.values())}")
