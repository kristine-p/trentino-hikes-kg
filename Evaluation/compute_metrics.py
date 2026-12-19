"""Compute the evaluation metrics of the KG and write them to Evaluation/metrics/.

Reads only files of the repository and computes every number from them:
  - KG statistics: etypes, properties, entities per etype, triples, links per object property
    (teleology of Phase 3, merged KG of Phase 4);
  - purpose coverage: CQs vs dataset and dataset vs CQs, for etypes and properties
    (PFsheet of Phase 1 = what the CQs need; Evaluation/source_fields.csv = the fields of the raw
    source datasets and what each one became in the KG);
  - language coverage: share of the etype, object and data property terms aligned to the UKC or a
    reference vocabulary (Language Resource Table of Phase 2);
  - knowledge coverage: share of the knowledge atoms required by the CQs (PFsheet) that are in the
    teleology;
  - data layer: connectivity matrix, entity and property connectivity per etype and of the KG, with
    the formulas of the course (counts) and as ratios between 0 and 1, and sparsity.

Usage, from the repository root:
    python Evaluation/compute_metrics.py
"""

import csv
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import openpyxl
from rdflib import Graph, Namespace, OWL, RDF, RDFS

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PFSHEET = ROOT / "Phase 1 - Purpose Definition" / "PFsheet.xlsx"
LRT = ROOT / "Phase 2 - Language Definition" / "language" / "language_resource_table.csv"
TELEOLOGY = ROOT / "Phase 3 - Knowledge Definition" / "knowledge" / "trentino_hikes_kg_teleology.owl"
KG = ROOT / "Phase 4 - Entity Definition" / "kg" / "trentino_hikes_kg.ttl"
SOURCE_FIELDS = HERE / "source_fields.csv"
OUT = HERE / "metrics"

THKG = Namespace("http://knowdive.disi.unitn.it/etype#")
ALIGNED = {"UKC", "external"}          # LRT status of a term aligned to the UKC or a reference vocabulary
USES = {"property", "filter", "link input", "unused"}


def local(iri):
    return str(iri).split("#")[-1]


def term(prop_iri):
    """has_start_point -> start_point"""
    name = local(prop_iri)
    return name[4:] if name.startswith("has_") else name


def write(name, header, rows):
    OUT.mkdir(exist_ok=True)
    with open(OUT / name, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def ratio(a, b):
    return round(a / b, 3) if b else ""


# ------------------------------------------------------------------ inputs

def read_teleology():
    """Etypes, and for each object/data property the etypes of its domain (and range etypes)."""
    g = Graph().parse(TELEOLOGY)
    etypes = {local(c) for c in g.subjects(RDF.type, OWL.Class) if str(c).startswith(str(THKG))}

    def domain_of(p):
        out = set()
        for d in g.objects(p, RDFS.domain):
            if (d, OWL.unionOf, None) in g:
                lst = g.value(d, OWL.unionOf)
                while lst and lst != RDF.nil:
                    out.add(local(g.value(lst, RDF.first)))
                    lst = g.value(lst, RDF.rest)
            else:
                out.add(local(d))
        return out & etypes

    obj = {term(p): domain_of(p) for p in g.subjects(RDF.type, OWL.ObjectProperty) if str(p).startswith(str(THKG))}
    dat = {term(p): domain_of(p) for p in g.subjects(RDF.type, OWL.DatatypeProperty) if str(p).startswith(str(THKG))}
    return etypes, obj, dat


def read_pfsheet():
    """What the CQs need: etypes and (etype, property, kind) from the Properties sheet."""
    ws = openpyxl.load_workbook(PFSHEET, read_only=True)["Properties"]
    rows = list(ws.iter_rows(values_only=True))
    head = [str(h).strip() for h in rows[0]]
    i_et, i_p, i_k = head.index("Entity type"), head.index("Property"), head.index("Kind")
    etypes, props = set(), []
    for r in rows[1:]:
        if not r[i_et]:
            continue
        et = str(r[i_et]).strip()
        etypes.add(et)
        raw = str(r[i_p]).strip()
        is_rel = "→" in raw
        name = raw.split("→")[0].strip() if is_rel else raw
        name = re.sub(r"\s*\(.*$", "", name).strip()          # drop "(km)", "(with ...)", "(e.g. ...)"
        if name.startswith("has_"):
            name = name[4:]
        props.append((et, name, "object" if is_rel else "data"))
    return etypes, props


def read_source_fields():
    with open(SOURCE_FIELDS, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    bad = [r for r in rows if r["use"] not in USES]
    if bad:
        sys.exit(f"{SOURCE_FIELDS.name}: unknown use {sorted({r['use'] for r in bad})}")
    return rows


# ------------------------------------------------------------------ metrics

def kg_statistics(kg, etypes, obj, dat):
    typed = defaultdict(set)
    for s, o in kg.subject_objects(RDF.type):
        if str(o).startswith(str(THKG)):
            typed[local(o)].add(s)
    entities = sum(len(v) for v in typed.values())
    write("kg_statistics.csv", ["etype", "entities", "object_properties", "data_properties"],
          [[e, len(typed[e]), sum(e in d for d in obj.values()), sum(e in d for d in dat.values())]
           for e in sorted(etypes)])
    links = {p: sum(1 for _ in kg.triples((None, THKG["has_" + p], None))) for p in obj}
    write("object_property_links.csv", ["object_property", "domain", "links"],
          [[p, " | ".join(sorted(obj[p])), links[p]] for p in sorted(obj)])
    summary = [["etypes", len(etypes)], ["object properties", len(obj)], ["data properties", len(dat)],
               ["entities", entities], ["triples", len(kg)], ["links (object property triples)", sum(links.values())]]
    return typed, summary


def purpose_coverage(cq_etypes, cq_props, sources):
    """Lecture formulas: Cov^CQ = |CQ ∩ DS| / |CQ|, Cov^DS = |CQ ∩ DS| / |DS|."""
    # etypes: a record type of a source corresponds to an etype of the KG (record_etype)
    record_types = {(r["dataset"], r["record_type"]) for r in sources}
    ds_etypes = {r["record_etype"] for r in sources if r["record_etype"]}
    used_records = {(r["dataset"], r["record_type"]) for r in sources if r["use"] != "unused"}
    # properties: the distinct fields of the record types
    fields = {(r["dataset"], r["record_type"], r["field"]) for r in sources if r["field"]}
    used_fields = {(r["dataset"], r["record_type"], r["field"]) for r in sources if r["field"] and r["use"] != "unused"}
    given = defaultdict(list)                                   # (etype, property) -> source fields
    for r in sources:
        if r["use"] == "property":
            given[(r["etype"], r["property"])].append(f"{r['dataset']}: {r['record_type']}.{r['field']}")

    cq_pairs = sorted({(e, p) for e, p, _ in cq_props})
    provided = [pp for pp in cq_pairs if pp in given]
    write("purpose_coverage_details.csv", ["etype", "property", "kind", "given_by_source", "source_fields"],
          [[e, p, k, "yes" if (e, p) in given else "no", " | ".join(sorted(set(given.get((e, p), []))))]
           for e, p, k in sorted(set(cq_props))])
    unknown = sorted(set(given) - set(cq_pairs))
    if unknown:
        print(f"note: source fields mapped to properties the CQs do not list: {unknown}")
    return [
        ["purpose", "CQs vs dataset", "etypes", len(cq_etypes & ds_etypes), len(cq_etypes)],
        ["purpose", "dataset vs CQs", "etypes (record types used)", len(used_records), len(record_types)],
        ["purpose", "CQs vs dataset", "properties", len(provided), len(cq_pairs)],
        ["purpose", "dataset vs CQs", "properties (fields used)", len(used_fields), len(fields)],
    ]


def language_coverage():
    with open(LRT, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    out = []
    for kind, label in (("etype", "etype terms"), ("object property", "object property terms"),
                        ("data property", "data property terms")):
        terms = [r for r in rows if r["kind"] == kind]
        out.append(["language", "final terms vs LTLO (UKC, reference vocabularies)", label,
                    sum(r["status"] in ALIGNED for r in terms), len(terms)])
    return out


def knowledge_coverage(cq_etypes, cq_props, etypes, obj, dat):
    """KATOMs = the etypes and properties the CQs need (PFsheet); T = the teleology."""
    def in_t(e, p, kind):
        props = obj if kind == "object" else dat
        return p in props and e in props[p]
    pairs = sorted(set(cq_props))
    missing = [(e, p, k) for e, p, k in pairs if not in_t(e, p, k)]
    write("knowledge_coverage_missing.csv", ["etype", "property", "kind"], missing)
    rows = [["knowledge", "KATOMs vs teleology", "etypes", len(cq_etypes & etypes), len(cq_etypes)]]
    for kind in ("object", "data"):
        sel = [x for x in pairs if x[2] == kind]
        rows.append(["knowledge", "KATOMs vs teleology", f"{kind} properties",
                     sum(in_t(*x) for x in sel), len(sel)])
    return rows


def connectivity(kg, etypes, obj, dat, typed):
    type_of = {}
    for e, ents in typed.items():
        for s in ents:
            type_of[s] = e
    matrix = defaultdict(Counter)                        # matrix[X][Y]
    filled_obj, filled_dat = Counter(), Counter()        # (entity, property) pairs with a value, per etype
    seen_obj, seen_dat = set(), set()
    for s, p, o in kg:
        if p == RDF.type or s not in type_of:
            continue
        x, name = type_of[s], term(p)
        if name in obj and o in type_of:
            matrix[x][type_of[o]] += 1
            if (s, name) not in seen_obj:
                seen_obj.add((s, name))
                filled_obj[x] += 1
        elif name in dat:
            matrix[x][x] += 1
            if (s, name) not in seen_dat:
                seen_dat.add((s, name))
                filled_dat[x] += 1
    order = sorted(etypes)
    write("connectivity_matrix.csv", ["etype"] + order, [[x] + [matrix[x][y] for y in order] for x in order])

    rows, tot = [], Counter()
    for x in order:
        n = len(typed[x])
        op = sum(x in d for d in obj.values())
        dp = sum(x in d for d in dat.values())
        links = sum(v for y, v in matrix[x].items() if y != x)
        values = matrix[x][x]
        ec, pc = ratio(links, op), ratio(values, dp)                       # course formulas (counts)
        ec_r, pc_r = ratio(filled_obj[x], n * op), ratio(filled_dat[x], n * dp)   # ratios 0..1
        rows.append([x, n, op, dp, links, ec, filled_obj[x], ec_r, values, pc, filled_dat[x], pc_r,
                     round(1 - pc_r, 3) if pc_r != "" else ""])
        tot.update(entities=n, links=links, values=values, fo=filled_obj[x], fd=filled_dat[x],
                   po=n * op, pd=n * dp)
        tot["ec"] += ec or 0
        tot["pc"] += pc or 0
    kg_row = ["KG", tot["entities"], len(obj), len(dat), tot["links"], round(tot["ec"], 3), tot["fo"],
              ratio(tot["fo"], tot["po"]), tot["values"], round(tot["pc"], 3), tot["fd"],
              ratio(tot["fd"], tot["pd"]), round(1 - tot["fd"] / tot["pd"], 3)]
    write("connectivity.csv",
          ["etype", "entities", "OP", "DP", "links", "EC (course)", "filled entity-OP pairs", "EC ratio",
           "data values", "PC (course)", "filled entity-DP pairs", "PC ratio", "sparsity"],
          rows + [kg_row])
    return kg_row


def main():
    etypes, obj, dat = read_teleology()
    cq_etypes, cq_props = read_pfsheet()
    sources = read_source_fields()
    kg = Graph().parse(KG, format="turtle")

    typed, summary = kg_statistics(kg, etypes, obj, dat)
    coverage = (purpose_coverage(cq_etypes, cq_props, sources) + language_coverage()
                + knowledge_coverage(cq_etypes, cq_props, etypes, obj, dat))
    write("coverage.csv", ["layer", "metric", "level", "numerator", "denominator", "coverage"],
          [r + [ratio(r[3], r[4])] for r in coverage])
    kg_row = connectivity(kg, etypes, obj, dat, typed)

    for k, v in summary:
        print(f"{k:32} {v:>9,}")
    print()
    for r in coverage:
        print(f"{r[0]:9} {r[1]:48} {r[2]:28} {r[3]:>4}/{r[4]:<4} = {ratio(r[3], r[4])}")
    print(f"\nKG: EC ratio {kg_row[7]}, PC ratio {kg_row[11]}, sparsity {kg_row[12]}"
          f" (course formulas: EC {kg_row[5]}, PC {kg_row[9]})")
    print(f"written to {OUT.relative_to(ROOT)}/")


if __name__ == "__main__":
    main()
