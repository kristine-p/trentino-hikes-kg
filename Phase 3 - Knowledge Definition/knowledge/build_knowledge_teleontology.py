"""Build the Knowledge Teleontology (OWL, RDF/XML) of the Trentino Hikes KG.

Run from the repository root:
    python "Phase 3 - Knowledge Definition/knowledge/build_knowledge_teleontology.py" [version]
The optional version (default: today) goes into owl:versionInfo.

Input   knowledge/alignment_table.csv     parent, relation, domain, range, functional per term
        knowledge/reference_entities.csv  the classes and properties of the reference ontologies
                                          that the alignment table uses (label, comment, parent)
        Phase 2 language/terms.csv, language/language_resource_table.csv
                                          labels, glosses, concept IDs, units, users of each term
Output  knowledge/trentino_hikes_kg_knowledge_teleontology.owl (Protégé layout, sorted, LF)

What the file contains:
- our 17 etypes, each rdfs:subClassOf its parent (a KTLO class, a class of another reference
  ontology, or owl:Thing for our own etypes);
- the reference classes we use, with their original IRIs and, for KTLO, their parents up to
  openstreetmap_place, so that a domain on a KTLO class covers our etypes below it (the
  reference ontologies are not imported);
- object and data properties with domain (one class, a union, or a KTLO class), range,
  owl:FunctionalProperty where the table says so, and rdfs:subPropertyOf the reference
  property (relation subPropertyOf) or skos:closeMatch to it (relation annotation: same or
  related meaning, no logical consequence);
- the annotations of the language teleontology (label, gloss + concept ID, concept ID,
  alignment status, broader concept, note, unit) plus thkg:knowledge_note (the reason column).

Checks (the script stops with a message): the alignment table has exactly the terms of the
Language Resource Table with the same kind and range; union domains list exactly the etypes
that use the property; a KTLO-class domain is a parent of every etype that uses the property;
every prefixed IRI is in reference_entities.csv.

Optional check against the reference files themselves: put any of KTLO-KG.owl,
Geospatial2017.owl, GTFSOWL2017Nov.owl into knowledge/reference/ (git-ignored, see README).
The script then checks that each entity of reference_entities.csv exists there with the
same kind and, for classes, the same parent. Needs rdflib only in that case.
"""
import collections
import csv
import datetime
import sys
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

HERE = Path(__file__).resolve().parent
LANG_DIR = HERE.parent.parent / "Phase 2 - Language Definition" / "language"
REF_DIR = HERE / "reference"
OUT = HERE / "trentino_hikes_kg_knowledge_teleontology.owl"
VERSION = sys.argv[1] if len(sys.argv) > 1 else datetime.date.today().isoformat()

NS = "http://knowdive.disi.unitn.it/etype#"
ONTOLOGY_IRI = "http://knowdive.disi.unitn.it/etype/knowledge-teleontology"
XSD = "http://www.w3.org/2001/XMLSchema#"
OWL_THING = "http://www.w3.org/2002/07/owl#Thing"
SKOS_CLOSE_MATCH = "http://www.w3.org/2004/02/skos/core#closeMatch"
# prefix -> (namespace, ontology IRI, reference file that may be put into knowledge/reference/)
PREFIXES = {
    "ktlo": ("http://www.semanticweb.org/lixiaoyue/ontologies/2023/2/untitled-ontology-26#",
             "http://www.semanticweb.org/lixiaoyue/ontologies/2023/2/untitled-ontology-26", "KTLO-KG.owl"),
    "geospatial": ("http://www.semanticweb.org/subhashis/ontologies/2015/8/untitled-ontology-2#",
                   "http://www.semanticweb.org/subhashis/ontologies/2015/8/untitled-ontology-2", "Geospatial2017.owl"),
    "gtfs": ("http://www.semanticweb.org/subhashis/ontologies/2016/4/untitled-ontology-156#",
             "http://www.semanticweb.org/subhashis/ontologies/2016/4/untitled-ontology-156", "GTFSOWL2017Nov.owl"),
    "sosa": ("http://www.w3.org/ns/sosa/", "http://www.w3.org/ns/sosa/", None),
}
KIND_TAG = {"etype": "owl:Class", "class": "owl:Class", "object_property": "owl:ObjectProperty",
            "data_property": "owl:DatatypeProperty"}
LRT_KIND = {"etype": "etype", "object property": "object_property", "data property": "data_property"}


def read_csv(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def fail(msg):
    sys.exit(f"ERROR: {msg}")


def expand(prefixed):
    """ktlo:roads -> full IRI; a plain name is one of ours (thkg)."""
    if ":" not in prefixed:
        return NS + prefixed
    p, local = prefixed.split(":", 1)
    if p not in PREFIXES:
        fail(f"unknown prefix in {prefixed} (known: {', '.join(PREFIXES)})")
    return PREFIXES[p][0] + local


# ------------------------------------------------------------------ read and check the inputs
table = read_csv(HERE / "alignment_table.csv")
refs = {r["iri"]: r for r in read_csv(HERE / "reference_entities.csv")}
lrt = {r["iri_local_name"]: r for r in read_csv(LANG_DIR / "language_resource_table.csv")}
terms = [r for r in read_csv(LANG_DIR / "terms.csv") if r["final_term"]]

rows = {}
for r in table:
    if r["term"] in rows:
        fail(f"{r['term']} appears twice in alignment_table.csv")
    rows[r["term"]] = r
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
    if r["relation"] not in {"subClassOf", "subPropertyOf", "annotation", "free"}:
        fail(f"{n}: unknown relation {r['relation']!r}")
    if (r["relation"] == "free") != (r["parent"] == ""):
        fail(f"{n}: a parent needs a relation other than free, and free needs no parent")
    if r["parent"] and r["parent"] not in refs:
        fail(f"{n}: parent {r['parent']} is not in reference_entities.csv")
    if r["kind"] != "etype" and r["range"] != ranges[n]:
        fail(f"{n}: range {r['range']} in the table, {ranges[n]} in terms.csv")
    if r["kind"] != "etype" and r["functional"] not in {"yes", "no"}:
        fail(f"{n}: functional must be yes or no")
for iri, r in refs.items():
    if r["parent"] and r["parent"] not in refs:
        fail(f"reference {iri}: parent {r['parent']} is not in reference_entities.csv")


def ancestors(cls):
    """All classes above an etype or a reference class (prefixed / plain names)."""
    out, p = [], rows[cls]["parent"] if cls in rows else refs[cls]["parent"]
    while p:
        out.append(p)
        p = refs[p]["parent"]
    return out


for n, r in rows.items():
    if r["kind"] == "etype":
        continue
    used_by = {d.strip() for d in lrt[n]["used_by"].split(",")}
    dom = r["domain"]
    if ":" in dom:
        missing = [e for e in sorted(used_by) if dom not in ancestors(e)]
        if missing:
            fail(f"{n}: domain {dom} is not a parent of {missing}")
    elif set(dom.split("|")) != used_by:
        fail(f"{n}: domain {dom} differs from the etypes that use it: {sorted(used_by)}")
    if r["kind"] == "object_property" and r["range"] not in etypes:
        fail(f"{n}: range {r['range']} is not an etype")
    if r["kind"] == "data_property" and not r["range"].startswith("xsd:"):
        fail(f"{n}: range {r['range']} is not an xsd datatype")


# ------------------------------------------------- optional check against the reference files
def check_reference_files():
    present = {p: REF_DIR / f for p, (_, _, f) in PREFIXES.items() if f and (REF_DIR / f).exists()}
    if not present:
        print(f"   reference check skipped: no reference file in {REF_DIR.name}/")
        return
    try:
        import rdflib
        from rdflib.namespace import OWL, RDF, RDFS
    except ImportError:
        fail("rdflib is needed to check the reference files (pip install -r requirements.txt)")
    rdf_kind = {"class": OWL.Class, "object_property": OWL.ObjectProperty, "data_property": OWL.DatatypeProperty}
    for p, path in present.items():
        g = rdflib.Graph()
        g.parse(path, format="xml")
        n = 0
        for iri, r in refs.items():
            if not iri.startswith(p + ":"):
                continue
            s = rdflib.URIRef(expand(iri))
            if (s, RDF.type, rdf_kind[r["kind"]]) not in g:
                fail(f"{iri} is not a {r['kind']} in {path.name}")
            if r["parent"] and (s, RDFS.subClassOf, rdflib.URIRef(expand(r["parent"]))) not in g:
                fail(f"{iri}: parent {r['parent']} not found in {path.name}")
            n += 1
        print(f"   reference check: {n} entities found in {path.name}")


check_reference_files()


# ------------------------------------------------------------------------------ write the OWL
def lit(tag, text, lang=True):
    lng = ' xml:lang="en"' if lang else ""
    return f"        <{tag}{lng}>{escape(text)}</{tag}>"


def res(tag, iri):
    return f"        <{tag} rdf:resource={quoteattr(iri)}/>"


def header(title):
    lines.extend(["", "    <!-- " + "/" * 90 + "\n    //\n    // " + title + "\n    //\n    " + "/" * 90 + " -->", ""])


def domain_xml(dom):
    if ":" in dom or "|" not in dom:
        return [res("rdfs:domain", expand(dom))]
    out = ["        <rdfs:domain>", "            <owl:Class>", '                <owl:unionOf rdf:parseType="Collection">']
    out += [f"                    <rdf:Description rdf:about={quoteattr(expand(c))}/>" for c in sorted(dom.split("|"))]
    return out + ["                </owl:unionOf>", "            </owl:Class>", "        </rdfs:domain>"]


lines = ['<?xml version="1.0" encoding="utf-8"?>',
         f'<rdf:RDF xmlns="{NS}"',
         f'     xml:base="{ONTOLOGY_IRI}"',
         f'     xmlns:thkg="{NS}"']
lines += [f'     xmlns:{p}="{ns}"' for p, (ns, _, _) in PREFIXES.items()]
lines += ['     xmlns:skos="http://www.w3.org/2004/02/skos/core#"',
          '     xmlns:owl="http://www.w3.org/2002/07/owl#"',
          '     xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"',
          '     xmlns:xml="http://www.w3.org/XML/1998/namespace"',
          '     xmlns:xsd="http://www.w3.org/2001/XMLSchema#"',
          '     xmlns:rdfs="http://www.w3.org/2000/01/rdf-schema#">',
          f'    <owl:Ontology rdf:about="{ONTOLOGY_IRI}">',
          lit("rdfs:label", "Trentino Hikes KG - Knowledge Teleontology"),
          lit("rdfs:comment", "Knowledge teleontology of the Trentino Hikes KG (iTelos Phase 3, Knowledge Definition): "
              "our etypes placed under the course Knowledge Teleontology (KTLO-KG.owl) or other reference ontologies, "
              "with domains, ranges, functional properties and the alignment of the properties. Generated from "
              "knowledge/alignment_table.csv, knowledge/reference_entities.csv and the Phase 2 language files."),
          lit("owl:versionInfo", VERSION, lang=False),
          "    </owl:Ontology>"]

ann = {
    "concept_id": "Concept ID of the term: a UKC concept (UKC-n), a reference vocabulary term (full URI) or a custom ID (THKG26-nn, N8).",
    "broader_concept_id": "For a custom term: the existing concept it is a kind of, i.e. its place in the concept hierarchy.",
    "alignment_status": "UKC (aligned to a UKC concept), external (aligned to a reference vocabulary term) or custom (custom ID).",
    "alignment_note": "The UKC sense chosen where the word has several, or why the term could not be aligned.",
    "unit": "The one fixed unit of the values of a data property (N4).",
    "knowledge_note": "Why the term has this parent (or none), this domain and whether it is functional (Phase 3 alignment table).",
}
header("Annotation properties")
for n in sorted(ann):
    lines += [f"    <!-- {NS}{n} -->", "", f'    <owl:AnnotationProperty rdf:about="{NS}{n}">',
              lit("rdfs:label", n), lit("rdfs:comment", ann[n]), "    </owl:AnnotationProperty>", ""]
lines += [f"    <!-- {SKOS_CLOSE_MATCH} -->", "", f'    <owl:AnnotationProperty rdf:about="{SKOS_CLOSE_MATCH}"/>', ""]


def our_entity(n):
    r, l = rows[n], lrt[n]
    body = [f"    <!-- {NS}{n} -->", "", f'    <{KIND_TAG[r["kind"]]} rdf:about="{NS}{n}">']
    if r["kind"] == "etype":
        body.append(res("rdfs:subClassOf", expand(r["parent"]) if r["parent"] else OWL_THING))
    else:
        if r["functional"] == "yes":
            body.append(res("rdf:type", "http://www.w3.org/2002/07/owl#FunctionalProperty"))
        if r["relation"] == "subPropertyOf":
            body.append(res("rdfs:subPropertyOf", expand(r["parent"])))
        body += domain_xml(r["domain"])
        rg = r["range"]
        body.append(res("rdfs:range", XSD + rg[4:] if rg.startswith("xsd:") else expand(rg)))
    if r["relation"] == "annotation":
        body.append(res("skos:closeMatch", expand(r["parent"])))
    body += [lit("rdfs:label", l["word"]), lit("rdfs:comment", f'{l["gloss_en"]} ({l["concept_id"]})'),
             lit("thkg:concept_id", l["concept_id"], lang=False),
             lit("thkg:alignment_status", l["status"], lang=False)]
    if l["broader_concept_id"]:
        body.append(lit("thkg:broader_concept_id", l["broader_concept_id"], lang=False))
    if l["note"]:
        body.append(lit("thkg:alignment_note", l["note"]))
    body.append(lit("thkg:knowledge_note", r["reason"]))
    for u in sorted(units[n]):
        body.append(lit("thkg:unit", u))
    if l["concept_id"].startswith("http"):
        body.append(res("rdfs:seeAlso", l["concept_id"]))
    return body + [f'    </{KIND_TAG[r["kind"]]}>', ""]


def ref_entity(iri):
    r = refs[iri]
    full = expand(iri)
    body = [f"    <!-- {full} -->", "", f'    <{KIND_TAG[r["kind"]]} rdf:about={quoteattr(full)}>']
    if r["kind"] == "class":
        body.append(res("rdfs:subClassOf", expand(r["parent"]) if r["parent"] else OWL_THING))
    body.append(res("rdfs:isDefinedBy", PREFIXES[iri.split(":")[0]][1]))
    body.append(lit("rdfs:label", r["label"]))
    if r["comment"]:
        body.append(lit("rdfs:comment", r["comment"]))
    return body + [f'    </{KIND_TAG[r["kind"]]}>', ""]


# the reference entities actually used, with the parents of the classes
used = set()
for r in rows.values():
    if r["parent"]:
        used.add(r["parent"])
    if ":" in r["domain"]:
        used.add(r["domain"])
for iri in list(used):
    if refs[iri]["kind"] == "class":
        used.update(ancestors(iri))

for title, kind in [("Object Properties", "object_property"), ("Data properties", "data_property"), ("Classes", "etype")]:
    header(title)
    entries = [(NS + n, our_entity(n)) for n in rows if rows[n]["kind"] == kind]
    ref_kind = "class" if kind == "etype" else kind
    entries += [(expand(i), ref_entity(i)) for i in used if refs[i]["kind"] == ref_kind]
    for _, body in sorted(entries):
        lines += body
lines.append("</rdf:RDF>")

with open(OUT, "w", encoding="utf-8", newline="\n") as f:
    f.write("\n".join(lines) + "\n")

count = collections.Counter((r["kind"], r["relation"]) for r in rows.values())
print(f"{OUT.name} (version {VERSION})")
for kind in ("etype", "object_property", "data_property"):
    print(f"   {kind}: {sum(v for (k, _), v in count.items() if k == kind)} "
          f"({', '.join(f'{rel} {v}' for (k, rel), v in sorted(count.items()) if k == kind)})")
print(f"   functional: {sum(r['functional'] == 'yes' for r in rows.values())}; "
      f"reference entities declared: {len(used)}")
