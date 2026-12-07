#!/usr/bin/env python3
"""Clean the car parks (OpenStreetMap): CarPark.

    python clean_car_parks.py [--raw RAW] [--out OUT]

Input   raw/osm_parking.json, raw/osm_municipalities.json (for display names)
Output  car_park.csv

- Car parks closed to the public are dropped (decision 9): access private, customers,
  no, permit, residents. Not tagged, yes, permissive, destination, ... are kept.
- name: the OSM name; otherwise a generated display name "Car park near <municipality>",
  after the municipality whose OSM center is nearest (decision 9: only ~4% have a name).
- capacity: number of spaces (integer); fee: true/false (a fee with hours counts as true).
- The distance to trailheads is applied when the nearby_car_park links are computed.
"""
from collections import Counter

from common import (args, boolean, coord, haversine, integer, load_osm, osm_id, osm_point, report,
                    write_csv)

CLOSED = {"private", "customers", "no", "permit", "residents"}


def main():
    a = args("Clean the car parks: car_park.csv")
    elements = load_osm(a.raw, "osm_parking.json")
    towns = []
    for m in load_osm(a.raw, "osm_municipalities.json"):
        lat, lon = osm_point(m)
        name = m.get("tags", {}).get("name")
        if lat is not None and name:
            towns.append(((lat, lon), name))
    rows, dropped, named = [], Counter(), 0
    for e in elements:
        t = e.get("tags", {})
        access = (t.get("access") or "").strip().lower()
        if access in CLOSED:
            dropped[f"access={access}"] += 1
            continue
        lat, lon = osm_point(e)
        if lat is None:
            dropped["no coordinates"] += 1
            continue
        name = (t.get("name") or "").strip()
        if name:
            named += 1
        elif towns:
            name = "Car park near " + min(towns, key=lambda x: haversine((lat, lon), x[0]))[1]
        rows.append({
            "osm_id": osm_id(e),
            "name": name or None,
            "latitude": coord(lat),
            "longitude": coord(lon),
            "capacity": integer(t.get("capacity")),
            "fee": boolean(t.get("fee")),
        })
    rows.sort(key=lambda r: r["osm_id"])
    report("CarPark", len(elements), len(rows), dropped)
    print(f"   names: {named} from OSM, {len(rows) - named} generated")
    write_csv(a.out, "CarPark", ["osm_id", "name", "latitude", "longitude", "capacity", "fee"],
              rows, key=["osm_id"])


if __name__ == "__main__":
    main()
