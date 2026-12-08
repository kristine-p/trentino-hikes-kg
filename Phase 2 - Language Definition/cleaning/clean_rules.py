"""Clean the rules data: the team's clothing, equipment and warning rules.

Input   rules/ (hand-edited by the team, see rules/README.md):
        difficulty_levels.csv, experience_levels.csv, incline_categories.csv,
        equipment.csv, rules.csv, sources.csv
Output  difficulty_level.csv, difficulty_level_required_equipment.csv,
        experience_level.csv, experience_level_suitable_difficulty_level.csv,
        incline_category.csv, equipment.csv,
        hiking_condition.csv, hiking_condition_recommended_equipment.csv

- Lists in the hand-edited files ("Hiking boots; Water") become link files with one
  pair per row (one value per cell).
- Every equipment item, difficulty code and source ID that a file refers to must exist:
  the script stops otherwise, so a typo cannot reach the KG.
- source: the source IDs (SRC1, ...) are replaced by the titles in sources.csv.
- Rules with status "Future improvement" (the avalanche rule) are not part of the KG.
"""
import csv
import sys
from pathlib import Path

from common import PHASE2, args, report, write_csv

RULES = PHASE2 / "rules"
CAI = ["T", "E", "EE", "EEA"]
SEASONS = {"summer", "winter", "spring_autumn", "any"}
OPERATORS = {"<", "<=", ">", ">="}
TYPES = {"gear", "clothing"}


def read(folder, name):
    path = folder / name
    if not path.exists():
        sys.exit(f"missing {path}")
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def items(cell):
    """'a; b; c' -> ['a', 'b', 'c'] (empty cell -> [])."""
    return [x.strip() for x in (cell or "").split(";") if x.strip()]


def check(what, values, allowed):
    unknown = sorted(set(values) - set(allowed))
    if unknown:
        sys.exit(f"{what}: unknown {unknown}")


def number(cell, kind=float):
    cell = (cell or "").strip()
    return kind(cell) if cell else None


def main():
    a = args("Clean the rules data: difficulty levels, experience levels, incline "
             "categories, equipment and hiking conditions",
             extra=lambda p: p.add_argument("--rules", type=Path, default=RULES,
                                            help="folder with the hand-edited rules files"))
    src = {r["Source ID"]: r["Source"] for r in read(a.rules, "sources.csv")}

    def sources(cell):
        ids = items(cell)
        check("source IDs", ids, src)
        return "; ".join(src[i] for i in ids)

    # Equipment
    equipment = read(a.rules, "equipment.csv")
    check("equipment types", [r["Type"] for r in equipment], TYPES)
    names = [r["Equipment"] for r in equipment]
    report("Equipment", len(equipment), len(equipment))
    write_csv(a.out, "Equipment", ["name", "type", "description", "source"],
              [{"name": r["Equipment"], "type": r["Type"], "description": r["Description"],
                "source": sources(r["Source"])} for r in equipment], key=["name"])
    used = set()

    # Difficulty levels and their required equipment
    levels = read(a.rules, "difficulty_levels.csv")
    check("CAI codes", [r["CAI code"] for r in levels], CAI)
    links = [{"cai_code": r["CAI code"], "required_equipment": e}
             for r in levels for e in items(r["Required equipment"])]
    check("required equipment", [l["required_equipment"] for l in links], names)
    used |= {l["required_equipment"] for l in links}
    report("DifficultyLevel", len(levels), len(levels))
    write_csv(a.out, "DifficultyLevel", ["cai_code", "name", "description"],
              [{"cai_code": r["CAI code"], "name": r["Name"], "description": r["Description"]}
               for r in levels], key=["cai_code"])
    report("DifficultyLevel-Equipment links", len(links), len(links))
    write_csv(a.out, "DifficultyLevel", ["cai_code", "required_equipment"], links,
              key=["cai_code", "required_equipment"],
              name="difficulty_level_required_equipment.csv")

    # Experience levels and the difficulty levels that suit them
    exp = read(a.rules, "experience_levels.csv")
    links = [{"name": r["Experience level"], "suitable_difficulty_level": c}
             for r in exp for c in items(r["Suitable difficulty levels"])]
    check("suitable difficulty levels", [l["suitable_difficulty_level"] for l in links], CAI)
    report("ExperienceLevel", len(exp), len(exp))
    write_csv(a.out, "ExperienceLevel", ["name", "description"],
              [{"name": r["Experience level"], "description": r["Description"]} for r in exp],
              key=["name"])
    report("ExperienceLevel-DifficultyLevel links", len(links), len(links))
    write_csv(a.out, "ExperienceLevel", ["name", "suitable_difficulty_level"], links,
              key=["name", "suitable_difficulty_level"],
              name="experience_level_suitable_difficulty_level.csv")

    # Incline categories (no limit = the last, open category)
    inc = read(a.rules, "incline_categories.csv")
    report("InclineCategory", len(inc), len(inc))
    write_csv(a.out, "InclineCategory", ["name", "max_ascent", "max_gradient"],
              [{"name": r["Incline category"], "max_ascent": number(r["Max ascent (m)"], int),
                "max_gradient": number(r["Max gradient (m per km)"], int)} for r in inc],
              key=["name"])

    # Hiking conditions and their recommended equipment
    rules = read(a.rules, "rules.csv")
    kept = [r for r in rules if r["Status"] != "Future improvement"]
    check("seasons", [r["Season"] for r in kept], SEASONS)
    check("operators", [r["Operator"] for r in kept if r["Operator"]], OPERATORS)
    links = [{"name": r["Name"], "recommended_equipment": e}
             for r in kept for e in items(r["Recommended equipment"])]
    check("recommended equipment", [l["recommended_equipment"] for l in links], names)
    used |= {l["recommended_equipment"] for l in links}
    report("HikingCondition", len(rules), len(kept),
           {"status Future improvement (not in the KG)": len(rules) - len(kept)})
    write_csv(a.out, "HikingCondition",
              ["name", "variable", "operator", "threshold", "time_window", "season",
               "description", "source"],
              [{"name": r["Name"], "variable": r["Variable"], "operator": r["Operator"],
                "threshold": number(r["Threshold"]), "time_window": number(r["Window (days)"], int),
                "season": r["Season"], "description": r["Message to the user"],
                "source": sources(r["Source"])} for r in kept], key=["name"])
    report("HikingCondition-Equipment links", len(links), len(links))
    write_csv(a.out, "HikingCondition", ["name", "recommended_equipment"], links,
              key=["name", "recommended_equipment"],
              name="hiking_condition_recommended_equipment.csv")

    unused = sorted(set(names) - used)
    if unused:
        print(f"   equipment not used by any level or rule: {unused}")


if __name__ == "__main__":
    main()
