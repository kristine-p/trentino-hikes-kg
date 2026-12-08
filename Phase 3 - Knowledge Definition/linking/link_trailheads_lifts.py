#!/usr/bin/env python3
"""Compute the proximity links of Trailhead and Lift: nearby car parks and transport stops
of each trailhead, trailhead at the top and car park at the bottom of each lift.

    python link_trailheads_lifts.py

Input   Phase 2 data/cleaned/: trailhead.csv, car_park.csv, transport_stop.csv, lift.csv
Output  data/linked/: trailhead_nearby_car_park.csv, trailhead_nearby_transport_stop.csv,
        lift_trailhead_at_top.csv, lift_car_park_at_bottom.csv (one pair per row, N9)

Distances are straight-line distances between the points, in metres:
- nearby_car_park, nearby_transport_stop: every car park / stop within TRAILHEAD_DISTANCE
  of the trailhead.
- trailhead_at_top: every trailhead within LIFT_DISTANCE of the top station of the lift.
- car_park_at_bottom: every car park within LIFT_DISTANCE of the bottom station.
"""
from collections import Counter

from geo import LINKED, Grid, read, write_csv, xy

TRAILHEAD_DISTANCE = 500  # m, car parks and stops from a trailhead (Phase 1 draft)
LIFT_DISTANCE = 300       # m, trailheads from the top station, car parks from the bottom station


def links(domain, key, term, sources, targets, radius, name):
    grid = Grid(targets, 500)
    rows = [{key: k, term: t} for k, p in sources for _, t in grid.within(p, radius)]
    per = Counter(r[key] for r in rows)
    print(f"{term} (<= {radius} m): {len(rows)} pairs, {len(per)} of {len(sources)} with at least one, "
          f"max {max(per.values()) if per else 0} per {domain}")
    write_csv(LINKED, domain, [key, term], rows, key=[key, term], name=name)


def main():
    LINKED.mkdir(parents=True, exist_ok=True)
    th = [(r["identifier"], xy(r["latitude"], r["longitude"])) for r in read("trailhead.csv")]
    cp = [(r["osm_id"], xy(r["latitude"], r["longitude"])) for r in read("car_park.csv")]
    st = [(r["gtfs_id"], xy(r["latitude"], r["longitude"])) for r in read("transport_stop.csv")]
    lifts = read("lift.csv")
    top = [(r["osm_id"], xy(r["top_latitude"], r["top_longitude"])) for r in lifts]
    bottom = [(r["osm_id"], xy(r["bottom_latitude"], r["bottom_longitude"])) for r in lifts]

    links("Trailhead", "identifier", "nearby_car_park", th, cp, TRAILHEAD_DISTANCE,
          "trailhead_nearby_car_park.csv")
    links("Trailhead", "identifier", "nearby_transport_stop", th, st, TRAILHEAD_DISTANCE,
          "trailhead_nearby_transport_stop.csv")
    links("Lift", "osm_id", "trailhead_at_top", top, th, LIFT_DISTANCE, "lift_trailhead_at_top.csv")
    links("Lift", "osm_id", "car_park_at_bottom", bottom, cp, LIFT_DISTANCE, "lift_car_park_at_bottom.csv")


if __name__ == "__main__":
    main()
