#!/usr/bin/env python3
"""Compute the links of Trail: nearby points of interest, nearest weather and snow
station, mountain area and incline category.

    python link_trails.py

Input   Phase 2 data/cleaned/: trail.csv, trail.geojson, point_of_interest.csv,
        weather_station.csv, daily_observation.csv, forecast_location.csv,
        incline_category.csv
Output  data/linked/: trail_nearby_point_of_interest.csv (several per trail),
        trail_nearest_weather_station.csv, trail_nearest_snow_station.csv,
        trail_mountain_area.csv, trail_incline_category.csv (at most one per trail)

Every file has one pair per row (N9): the osm_id of the trail and the identifier of the
linked entity, so the Phase 2 files are not changed.

- nearby_point_of_interest: every point of interest within POI_DISTANCE of the trail line
  (shortest distance to any segment of the trail).
- nearest_weather_station / nearest_snow_station: the station of type `weather` / `snow`
  closest to the trail line (shortest distance to any point of the trail) among those with
  measurements in the downloaded period: precipitation for the weather stations, snow depth
  for the snow fields. A station without data would leave the rules W1 and W8 without a
  value, so these two links change with each download (decision of 8 Dec 2026). No altitude
  condition: the station gives only the observed rain and snow; everything that depends on
  height comes from the forecasts at altitude levels.
- mountain_area: the mountain-area forecast location whose point is closest to the centre
  of the trail. meteo.report gives one point per area and no borders, so this is an
  approximation (limitation, agreed on 8 Dec 2026).
- incline_category: the first category of incline_category.csv whose limits the trail
  meets for both its gradient and its total climb, measured in the steeper direction: the
  larger of ascent and descent, per km of length and in total (a trail can be walked either
  way). `steep`, which has no limits, otherwise. Trails without ascent or length get no
  category.
"""
from collections import Counter

from geo import (LINKED, Grid, dist, line_dist, quantiles, read, report, trail_lines,
                 write_csv, xy)

POI_DISTANCE = 200  # m from the trail line (Phase 1 draft, checked on the data)


def main():
    LINKED.mkdir(parents=True, exist_ok=True)
    trails = read("trail.csv")
    lines = trail_lines()
    missing = [t["osm_id"] for t in trails if t["osm_id"] not in lines]
    if missing:
        print(f"   ! {len(missing)} trails without geometry, e.g. {missing[:5]}")

    # ------------------------------------------------ nearby points of interest
    pois = {r["osm_id"]: xy(r["latitude"], r["longitude"]) for r in read("point_of_interest.csv")}
    ptype = {r["osm_id"]: r["type"] for r in read("point_of_interest.csv")}
    grid = Grid(pois.items(), 1000)
    pairs = []
    for t in trails:
        parts = lines.get(t["osm_id"])
        if not parts:
            continue
        cand = {k for part in parts for q in part for k, _ in grid.near(q, POI_DISTANCE)}
        for k in sorted(cand):
            if min(line_dist(pois[k], part) for part in parts) <= POI_DISTANCE:
                pairs.append({"osm_id": t["osm_id"], "nearby_point_of_interest": k})
    per = Counter(p["osm_id"] for p in pairs)
    print(f"nearby_point_of_interest (<= {POI_DISTANCE} m): {len(pairs)} pairs, "
          f"{len(per)} of {len(trails)} trails with at least one, "
          f"types {dict(Counter(ptype[p['nearby_point_of_interest']] for p in pairs).most_common())}")
    write_csv(LINKED, "Trail", ["osm_id", "nearby_point_of_interest"], pairs,
              key=["osm_id", "nearby_point_of_interest"], name="trail_nearby_point_of_interest.csv")

    # ---------------------------------------------------- nearest stations
    stations = read("weather_station.csv")
    observations = read("daily_observation.csv")
    for kind, term, measure in (("weather", "nearest_weather_station", "precipitation"),
                                ("snow", "nearest_snow_station", "snow_depth")):
        with_data = {o["weather_station"] for o in observations if o[measure]}
        of_kind = [s for s in stations if s["type"] == kind]
        pts = [(s["station_code"], xy(s["latitude"], s["longitude"]))
               for s in of_kind if s["station_code"] in with_data]
        print(f"{term}: {len(pts)} of {len(of_kind)} {kind} stations have {measure} in the period")
        alt = {s["station_code"]: float(s["altitude"]) for s in stations if s["altitude"]}
        rows, ds, dalt = [], [], []
        for t in trails:
            parts = lines.get(t["osm_id"])
            if not parts:
                continue
            vertices = [q for part in parts for q in part]
            d, code = min((min(dist(p, q) for q in vertices), code) for code, p in pts)
            rows.append({"osm_id": t["osm_id"], term: code})
            ds.append(d)
            if t["max_altitude"] and code in alt:
                dalt.append(abs(float(t["max_altitude"]) - alt[code]))
        print(f"{term}: {len(rows)} trails, {len({r[term] for r in rows})} different stations; "
              f"distance {quantiles(ds)}; |trail max altitude - station altitude| {quantiles(dalt)}")
        write_csv(LINKED, "Trail", ["osm_id", term], rows, key=["osm_id"], name=f"trail_{term}.csv")

    # ---------------------------------------------------------- mountain area
    areas = [(r["meteo_report_id"], xy(r["latitude"], r["longitude"]), r["name"])
             for r in read("forecast_location.csv") if r["type"] == "mountain_area"]
    rows, ds = [], []
    for t in trails:
        parts = lines.get(t["osm_id"])
        if not parts:
            continue
        vertices = [q for part in parts for q in part]
        c = (sum(q[0] for q in vertices) / len(vertices), sum(q[1] for q in vertices) / len(vertices))
        d, area_id, name = min((dist(c, p), i, n) for i, p, n in areas)
        rows.append({"osm_id": t["osm_id"], "mountain_area": area_id, "_name": name})
        ds.append(d)
    print(f"mountain_area: {len(rows)} trails in {len(areas)} areas "
          f"{dict(Counter(r['_name'] for r in rows).most_common())}; distance to the area point {quantiles(ds)}")
    write_csv(LINKED, "Trail", ["osm_id", "mountain_area"], rows, key=["osm_id"], name="trail_mountain_area.csv")

    # ------------------------------------------------------- incline category
    cats = read("incline_category.csv")  # in order: gentle, moderate, steep (no limits)
    rows, skipped = [], Counter()
    for t in trails:
        if not t["ascent"] or not t["length"] or float(t["length"]) == 0:
            skipped["no ascent or length"] += 1
            continue
        length = float(t["length"])
        climb = max(float(t["ascent"]), float(t["descent"] or 0))  # steeper direction
        gradient = climb / length
        for c in cats:
            if not c["max_gradient"] or (gradient <= float(c["max_gradient"]) and climb <= float(c["max_ascent"])):
                rows.append({"osm_id": t["osm_id"], "incline_category": c["name"]})
                break
    report("incline_category", len(trails), len(rows), skipped)
    print(f"   {dict(Counter(r['incline_category'] for r in rows))}")
    write_csv(LINKED, "Trail", ["osm_id", "incline_category"], rows, key=["osm_id"], name="trail_incline_category.csv")


if __name__ == "__main__":
    main()
