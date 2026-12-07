#!/usr/bin/env python3
"""Add altitudes from the Copernicus DEM (decision 3): Trail, Trailhead, Lift, PointOfInterest.

    python clean_elevation.py [--raw RAW] [--out OUT]

Input   raw/dem/Copernicus_DSM_COG_10_N??_00_E???_00_DEM.tif (download_data.py dem):
        Copernicus DEM GLO-30, 1 arc-second (~30 m) grid, heights in m (EGM2008)
        data/cleaned/trail.geojson, trail.csv, trailhead.csv, lift.csv, point_of_interest.csv
        (written by clean_trails.py, clean_lifts.py and clean_points_of_interest.py; run those first)
Output  trail.csv (max_altitude), trailhead.csv (altitude), lift.csv (bottom_altitude,
        top_altitude where OSM has none), point_of_interest.csv (altitude where OSM has none),
        updated in place

- The DEM is read with common.DEM (rasterio, bilinear interpolation between the four
  nearest cell centres; at a tile edge the nearest edge cells are used). Values are rounded
  to whole metres.
- max_altitude: highest DEM value along the trail, sampled every SAMPLE_M metres along the
  line (the DEM resolution), both ends included.
- Trailhead altitude: DEM value at the point.
- Lift: a missing station altitude is taken from the DEM. OSM draws lifts uphill; if the
  altitudes still say the bottom is higher than the top, bottom and top are swapped.
- PointOfInterest: the OSM ele is kept when present; otherwise the DEM value. For a peak the
  DEM value is usually some metres lower than the summit (30 m cells smooth the top).
- Municipality has no altitude (removed from the model on 7 Dec 2026).
- A point outside the downloaded tiles stops the script with a message (run download_data.py dem).

Attribution (required): Copernicus DEM GLO-30, produced using Copernicus WorldDEM-30
© DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS
by the European Union and ESA; all rights reserved.
"""
import csv
import json
import sys

from common import DEM, args, coord, haversine, integer, need, write_csv

SAMPLE_M = 30   # sampling step along a trail = DEM resolution
def sample(line, step=SAMPLE_M):
    """Points every `step` m along a line (list of (lat, lon)), measured along the line,
    both ends included."""
    out = [line[0]]
    walked = 0.0       # distance from the start of the line to point a
    nxt = step         # distance of the next sample
    for a, b in zip(line, line[1:]):
        d = haversine(a, b)
        while d > 0 and nxt <= walked + d:
            f = (nxt - walked) / d
            out.append((a[0] + f * (b[0] - a[0]), a[1] + f * (b[1] - a[1])))
            nxt += step
        walked += d
    if out[-1] != line[-1]:
        out.append(line[-1])
    return out


def read(path):
    with open(need(path), encoding="utf-8") as f:
        r = csv.DictReader(f)
        return r.fieldnames, list(r)


def num(s):
    return None if s in ("", None) else float(s)


def main():
    a = args("Add altitudes from the Copernicus DEM GLO-30 tiles")
    for name in ("trail.geojson", "trail.csv", "trailhead.csv", "lift.csv", "point_of_interest.csv"):
        if not (a.out / name).exists():
            sys.exit(f"missing {a.out / name}: run clean_trails.py, clean_lifts.py and "
                     "clean_points_of_interest.py first")
    dem = DEM(a.raw / "dem")

    # ---- trails: highest point along the line
    gj = json.loads((a.out / "trail.geojson").read_text(encoding="utf-8"))
    t_cols, trails = read(a.out / "trail.csv")
    highest, n_points = {}, 0
    for f in gj["features"]:
        g = f["geometry"]
        parts = [g["coordinates"]] if g["type"] == "LineString" else g["coordinates"]
        vals = []
        for part in parts:
            pts = sample([(lat, lon) for lon, lat in part])
            n_points += len(pts)
            vals += [v for v in (dem.at(*p) for p in pts) if v is not None]
        highest[f["properties"]["osm_id"]] = max(vals) if vals else None
    for t in trails:
        t["max_altitude"] = highest.get(t["osm_id"])

    # ---- trailheads
    h_cols, heads = read(a.out / "trailhead.csv")
    for h in heads:
        h["altitude"] = dem.at(float(h["latitude"]), float(h["longitude"]))
        for c in ("latitude", "longitude"):
            h[c] = coord(num(h[c]))

    # ---- lifts: missing station altitudes, then bottom below top
    l_cols, lifts = read(a.out / "lift.csv")
    swapped = from_dem = from_osm = 0
    for li in lifts:
        for end in ("bottom", "top"):
            if li[f"{end}_altitude"] == "":
                li[f"{end}_altitude"] = dem.at(float(li[f"{end}_latitude"]), float(li[f"{end}_longitude"]))
                from_dem += 1
            else:
                from_osm += 1
        b, t_ = num(li["bottom_altitude"]), num(li["top_altitude"])
        if b is not None and t_ is not None and b > t_:
            for c in ("altitude", "latitude", "longitude"):
                li[f"bottom_{c}"], li[f"top_{c}"] = li[f"top_{c}"], li[f"bottom_{c}"]
            swapped += 1
        for c in ("bottom_latitude", "bottom_longitude", "top_latitude", "top_longitude"):
            li[c] = coord(num(li[c]))
        for c in ("bottom_altitude", "top_altitude"):
            li[c] = integer(li[c])

    # ---- points of interest: OSM ele first
    p_cols, pois = read(a.out / "point_of_interest.csv")
    poi_osm = poi_dem = 0
    for p in pois:
        if p["altitude"] != "":
            poi_osm += 1
            p["altitude"] = integer(p["altitude"])
        else:
            p["altitude"] = dem.at(float(p["latitude"]), float(p["longitude"]))
            poi_dem += 1
        for c in ("latitude", "longitude"):
            p[c] = coord(num(p[c]))

    print(f"DEM: {len(dem.tiles)} tiles used; trails sampled every {SAMPLE_M} m ({n_points} points)")
    print(f"Trail: {len(trails)} records before, {len(trails)} after; max_altitude filled: "
          f"{sum(t['max_altitude'] is not None for t in trails)}")
    print(f"Trailhead: {len(heads)} records before, {len(heads)} after; altitude filled: "
          f"{sum(h['altitude'] is not None for h in heads)}")
    print(f"Lift: {len(lifts)} records before, {len(lifts)} after; station altitudes {from_osm} from OSM, "
          f"{from_dem} from the DEM; {swapped} lifts with bottom and top swapped")
    print(f"PointOfInterest: {len(pois)} records before, {len(pois)} after; altitude {poi_osm} from OSM, "
          f"{poi_dem} from the DEM")

    write_csv(a.out, "Trail", t_cols, trails, key=["osm_id"])
    write_csv(a.out, "Trailhead", h_cols, heads, key=["identifier"])
    write_csv(a.out, "Lift", l_cols, lifts, key=["osm_id"])
    write_csv(a.out, "PointOfInterest", p_cols, pois, key=["osm_id"])


if __name__ == "__main__":
    main()
