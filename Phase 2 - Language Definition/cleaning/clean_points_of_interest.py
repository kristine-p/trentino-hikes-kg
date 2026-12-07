#!/usr/bin/env python3
"""Clean the points of interest (OpenStreetMap): PointOfInterest.

    python clean_points_of_interest.py [--raw RAW] [--out OUT]

Input   raw/osm_poi.json
Output  point_of_interest.csv

- type, in this order:
  1. tourism alpine_hut, wilderness_hut -> bivouac: a mountain hut that also serves food
     (amenity=restaurant) stays a hut (Kristine's review, 7 Dec 2026; e.g. Rifugio Viote);
  2. amenity (restaurant, bar, cafe), so restaurants inside hotels are not lost;
  3. the other tourism values (viewpoint, attraction);
  4. natural=peak, water=lake.
  Multi-values such as "restaurant;cafe" take their first known value; odd values (e.g.
  "yes", "Apres_Ski,_Caffe") fall through to the next tag. Elements without a known type
  are dropped.
- osm_id "node/123", "way/123", "relation/123" (N5); ways and relations use their center.
- altitude from the tag ele (m, rounded); opening_hours as in OSM.
"""
import re
from collections import Counter

from common import args, coord, integer, load_osm, osm_id, osm_point, report, write_csv

AMENITY = {"restaurant": "restaurant", "bar": "bar", "cafe": "cafe"}
HUT = {"alpine_hut": "alpine_hut", "wilderness_hut": "bivouac"}
TOURISM = {"viewpoint": "viewpoint", "attraction": "attraction"}


def first_known(value, mapping):
    for v in re.split(r"[;,]", value or ""):
        v = v.strip().lower()
        if v in mapping:
            return mapping[v]
    return None


def poi_type(t):
    return (first_known(t.get("tourism"), HUT)
            or first_known(t.get("amenity"), AMENITY)
            or first_known(t.get("tourism"), TOURISM)
            or ("peak" if t.get("natural") == "peak" else None)
            or ("lake" if t.get("water") == "lake" else None))


def main():
    a = args("Clean the points of interest: point_of_interest.csv")
    elements = load_osm(a.raw, "osm_poi.json")
    rows, dropped, odd = [], Counter(), Counter()
    seen = set()
    for e in elements:
        t = e.get("tags", {})
        typ = poi_type(t)
        if typ is None:
            dropped["no known type"] += 1
            odd[f"amenity={t.get('amenity')} tourism={t.get('tourism')}"] += 1
            continue
        lat, lon = osm_point(e)
        if lat is None:
            dropped["no coordinates"] += 1
            continue
        if osm_id(e) in seen:
            dropped["duplicate element"] += 1
            continue
        seen.add(osm_id(e))
        rows.append({
            "osm_id": osm_id(e),
            "name": (t.get("name") or "").strip() or None,
            "type": typ,
            "latitude": coord(lat),
            "longitude": coord(lon),
            "altitude": integer(t.get("ele")),
            "opening_hours": (t.get("opening_hours") or "").strip() or None,
        })
    rows.sort(key=lambda r: r["osm_id"])
    report("PointOfInterest", len(elements), len(rows), dropped)
    print(f"   by type: {dict(Counter(r['type'] for r in rows).most_common())}")
    if odd:
        print(f"   dropped values: {dict(odd.most_common(10))}")
    write_csv(a.out, "PointOfInterest",
              ["osm_id", "name", "type", "latitude", "longitude", "altitude", "opening_hours"],
              rows, key=["osm_id"])


if __name__ == "__main__":
    main()
