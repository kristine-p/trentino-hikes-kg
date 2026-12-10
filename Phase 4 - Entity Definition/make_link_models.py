"""Write the Karma models of the link files from one model made in Karma.

Every link file has the same shape: column 1 is the key of the subject, column 2 the key of the
target, and the file name is <subject etype>_<column 2>. Its model is therefore the same as the
one of `difficulty_level_required_equipment`, made in Karma, with other names: table, columns,
IRI prefixes, classes and property. This script copies that model for every link file that has
no model in mapping/ yet, replacing the names and giving the triples maps new identifiers.
The result is a normal Karma model (worksheet history and R2RML): it can be applied in Karma
(Apply R2RML Model) and is run and checked by build_kg.py like the others.

Usage, from the repository root:
    python "Phase 4 - Entity Definition/make_link_models.py"            # missing models only
    python "Phase 4 - Entity Definition/make_link_models.py" --force    # rewrite all generated ones
"""

import argparse
import csv
import sys
import uuid
from pathlib import Path

from rdflib import OWL, RDF, RDFS, Graph

from build_kg import DATA_DIRS, ETYPE, MAPPING, MODEL_SUFFIX, TELEOLOGY, table_name

TEMPLATE_TABLE = "difficulty_level_required_equipment"
# names in the template model -> placeholders (longest first, so that no name is cut in two)
TEMPLATE_NAMES = [
    ("difficulty_level_required_equipment", "{table}"),
    ("has_required_equipment", "{prop}"),
    ("required_equipment", "{target_col}"),
    ("equipment_iri", "target_iri"),
    ("entity#difficulty_level_", "entity#{subject_prefix}_"),
    ("entity#equipment_", "entity#{target_prefix}_"),
    ("cai_code", "{subject_col}"),
    ("DifficultyLevel", "{subject_class}"),
    ("Equipment", "{target_class}"),
]
# models made by hand in Karma: never overwritten
MADE_IN_KARMA = {"difficulty_level_required_equipment", "lift_trailhead_at_top"}


def template():
    text = (MAPPING / f"{TEMPLATE_TABLE}{MODEL_SUFFIX}").read_text(encoding="utf-8")
    text = text.replace("{", "{{").replace("}", "}}")  # literal braces of R2RML templates
    for name, placeholder in TEMPLATE_NAMES:
        text = text.replace(name, placeholder)
    left = [w for w in ("difficulty", "equipment", "cai_code", "Equipment") if w.lower() in text.lower()]
    if left:
        sys.exit(f"template model still contains {left}: update TEMPLATE_NAMES")
    return text


def link_files():
    """(table, subject column, target column) of every CSV whose name is <etype>_<column 2>."""
    teleology = Graph().parse(TELEOLOGY)
    etypes = {table_name(c): c for c in teleology.subjects(RDF.type, OWL.Class) if str(c).startswith(str(ETYPE))}
    out = []
    for d in DATA_DIRS:
        for path in sorted(d.glob("*.csv")):
            with open(path, newline="", encoding="utf-8") as f:
                header = next(csv.reader(f))
            if len(header) == 2 and path.stem.endswith("_" + header[1]) and path.stem[:-len(header[1]) - 1] in etypes:
                out.append((path.stem, header[0], header[1]))
    return out, teleology, etypes


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--force", action="store_true", help="rewrite generated models that exist")
    args = ap.parse_args()

    text = template()
    files, teleology, etypes = link_files()
    print(f"{len(files)} link files")
    for table, subject_col, target_col in files:
        path = MAPPING / f"{table}{MODEL_SUFFIX}"
        if table in MADE_IN_KARMA or (path.exists() and not args.force):
            print(f"  {table}: kept")
            continue
        subject = table[:-len(target_col) - 1]
        prop = ETYPE[f"has_{target_col}"]
        target_class = teleology.value(prop, RDFS.range)
        if target_class is None:
            sys.exit(f"{table}: has_{target_col} is not an object property of the teleology")
        model = text.format(
            table=table, prop=f"has_{target_col}", target_col=target_col, subject_col=subject_col,
            subject_prefix=subject, target_prefix=table_name(target_class),
            subject_class=str(etypes[subject]).split("#")[-1],
            target_class=str(target_class).split("#")[-1])
        # new identifiers for the triples maps, object maps and predicate-object maps
        for kind in ("TriplesMap_", "PredicateObjectMap_", "RefObjectMap_"):
            parts = model.split(kind)
            model = parts[0] + "".join(kind + str(uuid.uuid5(uuid.NAMESPACE_URL, table + kind + p[:36])) + p[36:]
                                       for p in parts[1:])
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(model)
        print(f"  {table}: written ({subject} -> has_{target_col} -> {table_name(target_class)})")


if __name__ == "__main__":
    main()
