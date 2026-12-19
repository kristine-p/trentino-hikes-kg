"""Build the metadata spreadsheets of the project (iTelos Phase 5, Metadata).

Writes Metadata/metadata.xlsx with four sheets, and the same sheets as CSV files
(Metadata/<sheet>_metadata.csv), following the catalog entries of Lecture 23:

  project    KG project metadata for the LiveData catalog
  language   language metadata for the LiveKnowledge catalog (the language teleontology)
  knowledge  knowledge metadata for the LiveKnowledge catalog (knowledge teleontology, teleology)
  data       data resources: the source datasets, the cleaned and linked tables, the KG files

Counts, versions and dates are read from the files in the repository, so the sheets stay in
step with them; authors and emails are read from Metadata/authors.csv.

    python Metadata/build_metadata.py [--date YYYY-MM-DD]

--date is the publication date written in the project sheet (default: today).
"""

import argparse
import csv
import datetime
import glob
import os
import sys

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from rdflib import OWL, RDF, RDFS, Graph, URIRef

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "Metadata")

P1 = "Phase 1 - Purpose Definition"
P2 = "Phase 2 - Language Definition"
P3 = "Phase 3 - Knowledge Definition"
P4 = "Phase 4 - Entity Definition"
LTLO = f"{P2}/language/trentino_hikes_kg_language_teleontology.owl"
KTLO = f"{P3}/knowledge/trentino_hikes_kg_knowledge_teleontology.owl"
TELEOLOGY = f"{P3}/knowledge/trentino_hikes_kg_teleology.owl"
KG = f"{P4}/kg/trentino_hikes_kg.ttl"
DOWNLOAD_LOG = f"{P1}/information_gathering/raw/download_log.json"

REPO = "https://github.com/kristine-p/trentino-hikes-kg"
SITE = "https://kristine-p.github.io/trentino-hikes-kg/"
BLOB = REPO + "/blob/main/"

ETYPE_NS = "http://knowdive.disi.unitn.it/etype#"
ENTITY_NS = "http://knowdive.disi.unitn.it/entity#"

TITLE = "Trentino Hikes KG"
DESCRIPTION = (
    "A knowledge graph of the SAT hiking trails of Trentino with their trailheads, nearby points "
    "of interest, car parks, lifts and public transport, and the weather: station observations, "
    "snow fields and forecasts, with clothing, equipment and warning rules. Developed by "
    "{authors} for the Knowledge Graphs course (2026) of the master's degree in Computer "
    "Science at the University of Trento, following the iTelos methodology."
)
KEYWORDS = "hiking, trails, Trentino, weather, snow, public transport, knowledge graph, iTelos"
DOMAIN = "Society&Territory"
CATEGORY = "Society&Territory"
PUBLISHER = "University of Trento, Knowledge Graphs course 2026 (KnowDive group)"
LANGUAGE = "en"

# Decision d) of Phase 5: code Apache 2.0, KG and data ODbL (derived from OpenStreetMap),
# teleontologies CC BY 4.0.
LICENCE_CODE = "Apache License 2.0"
LICENCE_DATA = "Open Database License (ODbL) 1.0"
LICENCE_SCHEMA = "Creative Commons Attribution 4.0 (CC BY 4.0)"

# The sources of the data, as in the README (Data sources, credits).
SOURCES = [
    {
        "title": "OpenStreetMap: SAT hiking trails",
        "source": "https://wiki.openstreetmap.org/wiki/Trentino/Sentieri (Overpass API)",
        "credit": "© OpenStreetMap contributors",
        "licence": "ODbL 1.0",
        "files": ["osm_trails_sat", "osm_trail_geometries"],
        "tables": ["trail", "trailhead"],
    },
    {
        "title": "OpenStreetMap: points of interest, car parks, lifts, municipalities",
        "source": "https://www.openstreetmap.org (Overpass API)",
        "credit": "© OpenStreetMap contributors",
        "licence": "ODbL 1.0",
        "files": ["osm_poi", "osm_car_parks", "osm_lifts", "osm_municipalities"],
        "tables": ["point_of_interest", "car_park", "lift", "municipality"],
    },
    {
        "title": "Trentino Trasporti GTFS (urban and extra-urban)",
        "source": "https://www.trentinotrasporti.it/it/opendata-it",
        "credit": "Trentino Trasporti S.p.A.",
        "licence": "CC BY 4.0",
        "files": ["gtfs"],
        "tables": ["transport_stop", "transit_line", "transport_stop_transit_line"],
    },
    {
        "title": "Meteotrentino archive: weather stations, daily rain and temperature",
        "source": "https://archivio.meteotrentino.it",
        "credit": "Provincia Autonoma di Trento – Meteotrentino",
        "licence": "CC BY 4.0",
        "files": ["meteotrentino"],
        "tables": ["weather_station", "daily_observation"],
    },
    {
        "title": "Meteotrentino open data: snow fields",
        "source": "https://dati.trentino.it/dataset/dati-recenti-dei-campi-neve",
        "credit": "Provincia Autonoma di Trento – Meteotrentino",
        "licence": "CC BY 4.0",
        "files": ["snow", "campi_neve"],
        "tables": ["weather_station", "daily_observation"],
    },
    {
        "title": "meteo.report open data: weather forecasts for Trentino",
        "source": "https://meteo.report/open_data/forecasts/trentino.json",
        "credit": "meteo.report open data (Euregio weather services)",
        "licence": "CC BY 4.0",
        "files": ["forecast", "trentino.json"],
        "tables": ["forecast_location", "weather_forecast"],
    },
    {
        "title": "Copernicus DEM GLO-30: altitudes",
        "source": "https://registry.opendata.aws/copernicus-dem/",
        "credit": (
            "Copernicus DEM GLO-30, produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 "
            "and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the "
            "European Union and ESA"
        ),
        "licence": "free, attribution required",
        "files": ["copernicus", "dem"],
        "tables": ["trail", "trailhead", "lift", "point_of_interest"],
    },
    {
        "title": "Rules sources: CAI difficulty scale, Visit Trentino safety advice, Meteotrentino",
        "source": f"{BLOB}{P2.replace(' ', '%20')}/rules/sources.csv",
        "credit": "see rules/sources.csv",
        "licence": "facts and thresholds taken from the sources, written by the authors",
        "files": [],
        "tables": [
            "difficulty_level", "equipment", "experience_level", "hiking_condition",
            "incline_category", "difficulty_level_required_equipment",
            "experience_level_suitable_difficulty_level", "hiking_condition_recommended_equipment",
        ],
    },
]


def path(rel):
    return os.path.join(ROOT, rel)


def link(rel):
    return BLOB + rel.replace(" ", "%20")


def read_authors():
    with open(os.path.join(OUT, "authors.csv"), newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    names = [r["name"].strip() for r in rows]
    emails = [r["email"].strip() or f"(email of {r['name'].strip()} to be added)" for r in rows]
    return names, emails


def ontology_info(rel):
    g = Graph()
    g.parse(path(rel), format="xml")
    onto = next(g.subjects(RDF.type, OWL.Ontology))
    ours = lambda s: isinstance(s, URIRef) and str(s).startswith(ETYPE_NS)
    count = lambda t: sum(1 for s in g.subjects(RDF.type, t) if ours(s))
    used = {str(t) for tr in g for t in tr if isinstance(t, URIRef)}
    skip = ("", "owl", "rdf", "rdfs", "xml", "xsd", "thkg")
    reused = sorted(p for p, ns in g.namespaces()
                    if p not in skip and any(u.startswith(str(ns)) for u in used))
    return {
        "iri": str(onto),
        "label": str(g.value(onto, RDFS.label) or ""),
        "comment": str(g.value(onto, RDFS.comment) or ""),
        "version": str(g.value(onto, OWL.versionInfo) or ""),
        "classes": count(OWL.Class),
        "object_properties": count(OWL.ObjectProperty),
        "data_properties": count(OWL.DatatypeProperty),
        "reference_classes": sum(1 for s in g.subjects(RDF.type, OWL.Class) if isinstance(s, URIRef) and not ours(s)),
        "reused": reused,
        "triples": len(g),
    }


def csv_info(rel):
    with open(path(rel), newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        header = next(reader)
        rows = sum(1 for _ in reader)
    return header, rows


def snapshot_date():
    import json
    try:
        with open(path(DOWNLOAD_LOG), encoding="utf-8") as f:
            log = json.load(f)
    except FileNotFoundError:
        return ""
    dates = sorted(v["downloaded_at"][:10] for v in log.values() if v.get("downloaded_at"))
    return f"{dates[0]} to {dates[-1]}" if dates[0] != dates[-1] else dates[0]


def class_comments():
    g = Graph()
    g.parse(path(LTLO), format="xml")
    out = {}
    for s in g.subjects(RDF.type, OWL.Class):
        if str(s).startswith(ETYPE_NS):
            out[str(s)[len(ETYPE_NS):]] = str(g.value(s, RDFS.comment) or "")
    return out


def camel(table):
    return "".join(w.capitalize() for w in table.split("_"))


def kg_info():
    g = Graph()
    g.parse(path(KG), format="turtle")
    entities = {s for s in g.subjects(RDF.type, None) if str(s).startswith(ENTITY_NS)}
    etypes = {o for o in g.objects(None, RDF.type) if str(o).startswith(ETYPE_NS)}
    return len(g), len(entities), len(etypes)


def project_sheet(names, emails, date, kg):
    triples, entities, etypes = kg
    return [
        ("Field", "Value"),
        ("Title", TITLE),
        ("Description", DESCRIPTION.format(authors=" and ".join(names))),
        ("Resource (project page)", SITE),
        ("Resource (repository)", REPO),
        ("Resource (KG)", link(KG)),
        ("License", f"{LICENCE_DATA} (KG and data); {LICENCE_SCHEMA} (teleontologies); {LICENCE_CODE} (code)"),
        ("Category", CATEGORY),
        ("Maintainer", names[0]),
        ("Maintainer Email", emails[0]),
        ("Author(s)", "\n".join(names)),
        ("Author(s) Email", "\n".join(emails)),
        ("Tags", KEYWORDS.replace(", ", ",")),
        ("Publication Date", date),
        ("Language", LANGUAGE),
        ("Methodology", "iTelos (purpose, language, knowledge, entity definition, evaluation)"),
        ("Size", f"{triples:,} triples, {entities:,} entities of {etypes} etypes"),
        ("Data snapshot", snapshot_date()),
        ("Credits", "; ".join(dict.fromkeys(s["credit"] for s in SOURCES[:7]))),
    ]


def language_sheet(names, ltlo):
    return [
        ("Field", "Value"),
        ("Title", ltlo["label"]),
        ("Description", ltlo["comment"]),
        ("Resource", link(LTLO)),
        ("Version", ltlo["version"]),
        ("Prefix", "thkg"),
        ("Namespace", ETYPE_NS),
        ("Publisher", PUBLISHER),
        ("Annotator", ", ".join(names)),
        ("Owner", ", ".join(names)),
        ("License", LICENCE_SCHEMA),
        ("Other Namespaces Reused", "schema.org, sosa (alignments of terms without a UKC concept)"),
        ("Generation DateTime", ltlo["version"]),
        ("Language", LANGUAGE),
        ("Translators", "none"),
        ("Keywords", KEYWORDS),
        ("DatDomain", DOMAIN),
        ("Validator", "none"),
        ("Reference (Tele)ontology", "UKC (Universal Knowledge Core), Language Teleontology of Lecture 17"),
        ("Reference UKC Version", "UKC website, terms checked on 30 Nov and 6 Dec 2026"),
        ("Project Page", SITE),
        ("Type", "Namespace"),
        ("Content", f"{ltlo['classes']} etypes, {ltlo['object_properties']} object properties, "
                    f"{ltlo['data_properties']} data properties"),
        ("Source tables", f"{link(P2 + '/language/terms.csv')}\n{link(P2 + '/language/language_resource_table.csv')}"),
    ]


def knowledge_sheet(names, ktlo, tlo):
    def col(info, rel, kind, extra):
        return [
            info["label"],
            info["comment"],
            link(rel),
            KEYWORDS,
            PUBLISHER,
            DOMAIN,
            ", ".join(names),
            info["version"],
            LANGUAGE,
            info["version"],
            kind,
            ", ".join(names),
            "Knowledge Level (L3-4)",
            LICENCE_SCHEMA,
            "Schema",
            info["iri"],
            f"{info['classes']} etypes, {info['object_properties']} object properties, "
            f"{info['data_properties']} data properties" + extra,
            ", ".join(info["reused"]) or "none",
        ]

    fields = ["Title", "Description", "Resource", "DatKeyword", "DatPublisher", "DatDomain",
              "DatCreator", "DatPublicationTimeStamp", "DatLanguage", "DatVersion", "LKDatType",
              "DatOwner", "DatLevel", "DatLicense", "Type", "Ontology IRI", "Content",
              "Other Namespaces Reused"]
    a = col(ktlo, KTLO, "Teleontology",
            f"; places them under {ktlo['reference_classes']} classes of the course KTLO and other reference ontologies")
    b = col(tlo, TELEOLOGY, "Teleology", "; the schema onto which the data is mapped")
    return [("Field", "Knowledge teleontology", "Teleology")] + list(zip(fields, a, b))


def data_sheet(comments, kg):
    header = ("Resource", "Kind", "File", "Description", "Source", "Credit", "Licence",
              "Format", "Records", "Fields", "Date")
    rows: list = [header]
    snap = snapshot_date()
    for s in SOURCES[:7]:
        rows.append((s["title"], "source dataset (raw, not committed)", "", "", s["source"],
                     s["credit"], s["licence"], "", "", "", snap))
    by_table = {}
    for s in SOURCES:
        for t in s["tables"]:
            by_table.setdefault(t, []).append(s)
    for f in sorted(glob.glob(path(P2 + "/data/cleaned/*.csv"))):
        t = os.path.basename(f)[:-4]
        rel = f"{P2}/data/cleaned/{t}.csv"
        header_row, n = csv_info(rel)
        srcs = by_table.get(t, [])
        desc = comments.get(camel(t)) or "Links between two etypes, taken from the rules or the GTFS feed"
        rows.append((t, "cleaned table", link(rel), desc,
                     "; ".join(s["title"] for s in srcs), "; ".join(dict.fromkeys(s["credit"] for s in srcs)),
                     LICENCE_DATA, "CSV", n, ", ".join(header_row), ""))
    for f in sorted(glob.glob(path(P3 + "/data/linked/*.csv"))):
        t = os.path.basename(f)[:-4]
        rel = f"{P3}/data/linked/{t}.csv"
        header_row, n = csv_info(rel)
        rows.append((t, "linked table", link(rel),
                     "Links between two etypes computed in Phase 3 (distance, containment or nearest station)",
                     "cleaned tables", "",
                     LICENCE_DATA, "CSV", n, ", ".join(header_row), ""))
    triples, entities, etypes = kg
    rows.append(("Trentino Hikes KG", "knowledge graph", link(KG),
                 f"The merged KG: {entities:,} entities of {etypes} etypes",
                 "cleaned and linked tables, mapped with Karma", "all sources above",
                 LICENCE_DATA, "RDF Turtle", triples, "triples", ""))
    return rows


def write(sheets):
    wb = Workbook()
    wb.remove(wb.active)
    bold = Font(bold=True)
    fill = PatternFill("solid", fgColor="DDEBF7")
    for name, rows in sheets.items():
        ws = wb.create_sheet(name)
        for r in rows:
            ws.append(list(r))
        for c in ws[1]:
            c.font, c.fill = bold, fill
        if name != "data":
            for c in ws["A"]:
                c.font = bold
        for column in ws.columns:
            width = max(len(str(c.value or "").split("\n")[0]) for c in column)
            ws.column_dimensions[column[0].column_letter].width = min(max(12, width + 2), 70)
            for c in column:
                c.alignment = Alignment(wrap_text=True, vertical="top")
        ws.freeze_panes = "B2" if name != "data" else "A2"
        with open(os.path.join(OUT, f"{name}_metadata.csv"), "w", newline="", encoding="utf-8") as f:
            csv.writer(f, lineterminator="\n").writerows(rows)
    xlsx = os.path.join(OUT, "metadata.xlsx")
    wb.save(xlsx)
    return xlsx


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--date", default=datetime.date.today().isoformat(),
                    help="publication date of the project sheet (default: today)")
    args = ap.parse_args()

    names, emails = read_authors()
    ltlo, ktlo, tlo = ontology_info(LTLO), ontology_info(KTLO), ontology_info(TELEOLOGY)
    kg = kg_info()
    sheets = {
        "project": project_sheet(names, emails, args.date, kg),
        "language": language_sheet(names, ltlo),
        "knowledge": knowledge_sheet(names, ktlo, tlo),
        "data": data_sheet(class_comments(), kg),
    }
    xlsx = write(sheets)
    for name, rows in sheets.items():
        print(f"{name:9} {len(rows) - 1:3} rows  Metadata/{name}_metadata.csv")
    print(f"written {os.path.relpath(xlsx, ROOT)}")
    missing = [e for e in emails if e.startswith("(")]
    if missing:
        print("note: " + "; ".join(missing) + " (Metadata/authors.csv)", file=sys.stderr)


if __name__ == "__main__":
    main()
