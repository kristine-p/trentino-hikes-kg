#!/usr/bin/env python3
"""Clean the lifts (OpenStreetMap aerialways): Lift.

    python clean_lifts.py [--raw RAW] [--out OUT]

Input   raw/osm_lifts.json (ways with geometry), raw/osm_lift_stations.json
Output  lift.csv

- type: cable_car, gondola, chair_lift (mixed_lift kept as mixed_lift).
- bottom and top station: first and last point of the way (OSM draws aerialways uphill).
- bottom_altitude / top_altitude: ele of the aerialway=station node that is the end node
  of the way (osm_lift_stations.json is downloaded with "out tags", so the stations have
  no coordinates and are matched by node id); a station node with coordinates within
  STATION_M of that end is used as fallback. Otherwise it is filled by clean_elevation.py,
  which also swaps bottom and top if the altitudes show the way was drawn downhill.
"""
from collections import Counter

from common import args, coord, haversine, integer, load_osm, osm_id, report, snake, write_csv

STATION_M = 60  # a station node this close to a lift end gives its altitude
TYPES = {"cable_car", "gondola", "chair_lift", "mixed_lift"}


def main():
    a = args("Clean the lifts: lift.csv")
    elements = load_osm(a.raw, "osm_lifts.json")
    raw_stations = [s for s in load_osm(a.raw, "osm_lift_stations.json")
                    if integer(s.get("tags", {}).get("ele")) is not None]
    ele_of_node = {s["id"]: integer(s["tags"]["ele"]) for s in raw_stations}
    stations = [((s["lat"], s["lon"]), integer(s["tags"]["ele"])) for s in raw_stations if "lat" in s]

    def station_ele(p, node):
        if node in ele_of_node:
            return ele_of_node[node]
        near = [(haversine(p, q), ele) for q, ele in stations]
        near = [x for x in near if x[0] < STATION_M]
        return min(near)[1] if near else None

    rows, dropped = [], Counter()
    for e in elements:
        t = e.get("tags", {})
        typ = snake(t.get("aerialway", ""))
        if typ not in TYPES:
            dropped[f"aerialway={t.get('aerialway')}"] += 1
            continue
        g = e.get("geometry") or []
        if len(g) < 2:
            dropped["no geometry"] += 1
            continue
        bottom, top = (g[0]["lat"], g[0]["lon"]), (g[-1]["lat"], g[-1]["lon"])
        nodes = e.get("nodes") or [None]
        rows.append({
            "osm_id": osm_id(e),
            "name": (t.get("name") or "").strip() or None,
            "type": typ,
            "bottom_altitude": station_ele(bottom, nodes[0]),
            "top_altitude": station_ele(top, nodes[-1]),
            "bottom_latitude": coord(bottom[0]), "bottom_longitude": coord(bottom[1]),
            "top_latitude": coord(top[0]), "top_longitude": coord(top[1]),
        })
    rows.sort(key=lambda r: r["osm_id"])
    report("Lift", len(elements), len(rows), dropped)
    print(f"   by type: {dict(Counter(r['type'] for r in rows))}; station altitudes from OSM: "
          f"{sum(r['bottom_altitude'] is not None for r in rows) + sum(r['top_altitude'] is not None for r in rows)}"
          f" of {2 * len(rows)}")
    write_csv(a.out, "Lift",
              ["osm_id", "name", "type", "bottom_altitude", "top_altitude", "bottom_latitude",
               "bottom_longitude", "top_latitude", "top_longitude"],
              rows, key=["osm_id"])


if __name__ == "__main__":
    main()
