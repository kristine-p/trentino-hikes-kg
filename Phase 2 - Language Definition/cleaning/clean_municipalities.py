#!/usr/bin/env python3
"""Clean the municipalities (OpenStreetMap, admin_level 8): Municipality.

    python clean_municipalities.py [--raw RAW] [--out OUT]

Input   raw/osm_municipalities.json
Output  municipality.csv

- istat_code from ref:ISTAT, kept as text (leading zeros). Only municipalities of the
  Province of Trento are kept: ISTAT codes starting with 022, the province code
  (the Overpass area can also return bordering municipalities).
- Municipality has no altitude: the term was removed from the model on 7 Dec 2026
  (OSM has none, and the forecasts at altitude come from the mountain areas).
"""
from collections import Counter

from common import args, load_osm, report, write_csv

PROVINCE = "022"  # ISTAT code of the Autonomous Province of Trento


def main():
    a = args("Clean the municipalities: municipality.csv")
    elements = load_osm(a.raw, "osm_municipalities.json")
    rows, dropped = {}, Counter()
    for e in elements:
        t = e.get("tags", {})
        code = (t.get("ref:ISTAT") or "").strip()
        if not code:
            dropped["no ISTAT code"] += 1
            continue
        code = code.zfill(6)
        if not code.startswith(PROVINCE):
            dropped["outside the Province of Trento"] += 1
            continue
        if code in rows:
            dropped["duplicate ISTAT code"] += 1
            continue
        rows[code] = {"istat_code": code, "name": (t.get("name") or "").strip() or None}
    rows = sorted(rows.values(), key=lambda r: r["istat_code"])
    report("Municipality", len(elements), len(rows), dropped)
    write_csv(a.out, "Municipality", ["istat_code", "name"], rows, key=["istat_code"])


if __name__ == "__main__":
    main()
