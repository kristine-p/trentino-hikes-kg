#!/usr/bin/env python3
"""Compute the municipality of each trailhead and transport stop (has_municipality).

    python link_municipalities.py            # downloads the boundaries once if missing
    python link_municipalities.py --force    # download the boundaries again

Input   Phase 1 raw/osm_municipality_boundaries.json (OpenStreetMap, admin_level 8, with
        geometry; downloaded by this script with the Overpass helper of download_data.py,
        and logged in raw/download_log.json like every other raw file);
        Phase 2 data/cleaned/: municipality.csv, trailhead.csv, transport_stop.csv
Output  data/linked/: trailhead_municipality.csv, transport_stop_municipality.csv
        (one pair per row, N9)

A point belongs to the municipality whose boundary contains it (even-odd rule over all the
outer and inner ways of the boundary relation, so enclaves and exclaves are handled without
assembling the rings). Only the municipalities of municipality.csv (Province of Trento)
are used: points outside the province, e.g. stops of extra-urban lines in a neighbouring
province, get no municipality and are counted.
"""
import argparse
import json
import sys
from collections import Counter

from geo import LINKED, RAW, REPO, read, report, write_csv

NAME = "osm_municipality_boundaries.json"
QUERY = ('[out:json][timeout:300];area["ISO3166-2"="IT-TN"]->.a;'
         'relation["boundary"="administrative"]["admin_level"="8"](area.a);out geom;')


def download(force):
    path = RAW / NAME
    if path.exists() and not force:
        return path
    sys.path.insert(0, str(REPO / "Phase 1 - Purpose Definition" / "information_gathering"))
    from download_data import load_log, overpass, save  # Phase 1 helper, not changed
    print(f"-> OSM {NAME}")
    content, server = overpass(QUERY)
    save(NAME, content, server, load_log(), note=QUERY)
    return path


def boundaries(path, codes):
    """ISTAT code -> (bbox, segments in lon/lat) of each municipality in `codes`."""
    out = {}
    for e in json.loads(path.read_text(encoding="utf-8"))["elements"]:
        code = (e.get("tags", {}).get("ref:ISTAT") or "").strip().zfill(6)
        if code not in codes:
            continue
        segs = []
        for m in e.get("members", []):
            if m.get("type") == "way" and m.get("role") in ("outer", "inner", "") and m.get("geometry"):
                g = [(p["lon"], p["lat"]) for p in m["geometry"]]
                segs += list(zip(g, g[1:]))
        if not segs:
            continue
        xs = [p[0] for s in segs for p in s]
        ys = [p[1] for s in segs for p in s]
        out[code] = ((min(xs), min(ys), max(xs), max(ys)), segs)
    return out


def inside(x, y, segs):
    """Even-odd rule: a ray to the east crosses the boundary an odd number of times."""
    c = False
    for (x1, y1), (x2, y2) in segs:
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            c = not c
    return c


def locate(x, y, munis):
    hits = [code for code, ((x0, y0, x1, y1), segs) in munis.items()
            if x0 <= x <= x1 and y0 <= y <= y1 and inside(x, y, segs)]
    return hits


def link(label, domain, key, rows, munis, name):
    out, dropped = [], Counter()
    for r in rows:
        hits = locate(float(r["longitude"]), float(r["latitude"]), munis)
        if not hits:
            dropped["outside the municipalities of the Province of Trento"] += 1
        elif len(hits) > 1:
            dropped["inside more than one boundary (check the data)"] += 1
        else:
            out.append({key: r[key], "municipality": hits[0]})
    report(label, len(rows), len(out), dropped)
    write_csv(LINKED, domain, [key, "municipality"], out, key=[key], name=name)


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--force", action="store_true", help="download the boundaries again")
    a = p.parse_args()
    LINKED.mkdir(parents=True, exist_ok=True)
    codes = {r["istat_code"] for r in read("municipality.csv")}
    munis = boundaries(download(a.force), codes)
    print(f"boundaries of {len(munis)} of the {len(codes)} municipalities")
    missing = sorted(codes - set(munis))
    if missing:
        print(f"   ! no boundary for {missing[:10]}")
    link("Trailhead municipality", "Trailhead", "identifier", read("trailhead.csv"), munis,
         "trailhead_municipality.csv")
    link("TransportStop municipality", "TransportStop", "gtfs_id", read("transport_stop.csv"), munis,
         "transport_stop_municipality.csv")


if __name__ == "__main__":
    main()
