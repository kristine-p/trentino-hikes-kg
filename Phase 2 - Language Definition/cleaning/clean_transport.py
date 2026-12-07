#!/usr/bin/env python3
"""Clean the public transport timetables (Trentino Trasporti GTFS): TransportStop, TransitLine.

    python clean_transport.py [--raw RAW] [--out OUT]

Input   raw/gtfs_extraurbano.zip, raw/gtfs_urbano.zip (stops.txt, routes.txt, trips.txt,
        stop_times.txt)
Output  transport_stop.csv, transport_stop_transit_line.csv, transit_line.csv

- gtfs_id is prefixed with the feed, "extra_urban:123" or "urban:123" (N5), because the
  two feeds number their ids independently.
- type from GTFS route_type: 3 -> bus, 2 -> rail, 5/6/7 (cable tram, aerial lift,
  funicular) -> cable_car (the Trento–Sardagna cable car is route_type 5).
- transit_line of a stop: the lines whose trips stop there (stop_times -> trips -> routes),
  written to transport_stop_transit_line.csv, one row per stop and line (columns gtfs_id of
  the stop and transit_line = gtfs_id of the line; Kristine's review, 7 Dec 2026). Only links
  to lines in routes.txt are kept. Stops served by no trip are kept in transport_stop.csv,
  without a link row, and counted.
- Station entries (location_type 1), if present, are not stops and are dropped.
"""
import csv
import io
import zipfile
from collections import Counter, defaultdict

from common import args, coord, need, report, write_csv

FEEDS = {"gtfs_extraurbano.zip": "extra_urban", "gtfs_urbano.zip": "urban"}
ROUTE_TYPE = {"0": "tram", "1": "subway", "2": "rail", "3": "bus", "4": "ferry",
              "5": "cable_car", "6": "cable_car", "7": "cable_car", "11": "trolleybus"}


def rows(z, name):
    if name not in z.namelist():
        return
    with z.open(name) as f:
        yield from csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig"))


def main():
    a = args("Clean the GTFS feeds: transport_stop.csv, transit_line.csv")
    stops, lines, links = [], [], []
    n_stops = n_routes = 0
    dropped_s, unknown_type = Counter(), Counter()
    for fname, feed in FEEDS.items():
        with zipfile.ZipFile(need(a.raw / fname)) as z:
            route_of_trip = {t["trip_id"]: t["route_id"] for t in rows(z, "trips.txt")}
            served = defaultdict(set)
            for st in rows(z, "stop_times.txt"):
                r = route_of_trip.get(st["trip_id"])
                if r is not None:
                    served[st["stop_id"].strip()].add(f"{feed}:{r.strip()}")
            for r in rows(z, "routes.txt"):
                n_routes += 1
                typ = ROUTE_TYPE.get(r.get("route_type", "").strip())
                if typ is None:
                    unknown_type[r.get("route_type")] += 1
                lines.append({
                    "gtfs_id": f"{feed}:{r['route_id'].strip()}",
                    "short_name": (r.get("route_short_name") or "").strip() or None,
                    "long_name": (r.get("route_long_name") or "").strip() or None,
                    "type": typ,
                })
            for s in rows(z, "stops.txt"):
                n_stops += 1
                if (s.get("location_type") or "0").strip() not in ("", "0"):
                    dropped_s["station entry, not a stop (location_type)"] += 1
                    continue
                try:
                    lat, lon = float(s["stop_lat"]), float(s["stop_lon"])
                except (TypeError, ValueError):
                    dropped_s["no coordinates"] += 1
                    continue
                if lat == 0 or lon == 0:
                    dropped_s["no coordinates"] += 1
                    continue
                sid = s["stop_id"].strip()
                stops.append({
                    "gtfs_id": f"{feed}:{sid}",
                    "name": (s.get("stop_name") or "").strip() or None,
                    "latitude": coord(lat),
                    "longitude": coord(lon),
                })
                links += [{"gtfs_id": f"{feed}:{sid}", "transit_line": ln} for ln in served.get(sid, ())]
    line_ids = {ln["gtfs_id"] for ln in lines}
    n_links = len(links)
    links = sorted((x for x in links if x["transit_line"] in line_ids),  # only lines that exist
                   key=lambda r: (r["gtfs_id"], r["transit_line"]))
    stops.sort(key=lambda r: r["gtfs_id"])
    lines.sort(key=lambda r: r["gtfs_id"])
    report("TransportStop", n_stops, len(stops), dropped_s)
    served_stops = {x["gtfs_id"] for x in links}
    print(f"   stops served by no line: {sum(s['gtfs_id'] not in served_stops for s in stops)}")
    report("TransportStop-TransitLine links", n_links, len(links),
           {"line not in routes.txt": n_links - len(links)})
    report("TransitLine", n_routes, len(lines), {})
    print(f"   by type: {dict(Counter(ln['type'] for ln in lines))}")
    if unknown_type:
        print(f"   ! route_type not mapped, type left empty: {dict(unknown_type)}")
    write_csv(a.out, "TransportStop", ["gtfs_id", "name", "latitude", "longitude"],
              stops, key=["gtfs_id"])
    write_csv(a.out, "TransportStop", ["gtfs_id", "transit_line"], links,
              key=["gtfs_id", "transit_line"], name="transport_stop_transit_line.csv")
    write_csv(a.out, "TransitLine", ["gtfs_id", "short_name", "long_name", "type"],
              lines, key=["gtfs_id"])


if __name__ == "__main__":
    main()
