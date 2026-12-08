"""Shared helpers of the Phase 3 linking scripts: paths, reading the cleaned data,
distances in metres and a grid index for nearest-neighbour searches.

Pure Python (no GIS packages): over the size of Trentino (about 120 x 100 km) an
equirectangular projection around 46 N is accurate to well under 1 %, which is far
below the precision the proximity thresholds need.
"""
import csv
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

PHASE3 = Path(__file__).resolve().parent.parent
REPO = PHASE3.parent
CLEANED = REPO / "Phase 2 - Language Definition" / "data" / "cleaned"
LINKED = PHASE3 / "data" / "linked"
RAW = REPO / "Phase 1 - Purpose Definition" / "information_gathering" / "raw"

# reuse the output function of Phase 2 (column names checked against terms.csv, LF, N9 format)
sys.path.insert(0, str(REPO / "Phase 2 - Language Definition" / "cleaning"))
from common import report, write_csv  # noqa: E402,F401

LAT0 = 46.0                      # reference latitude of the projection
M_PER_DEG_LAT = 111_195.0        # mean Earth radius 6,371 km
M_PER_DEG_LON = M_PER_DEG_LAT * math.cos(math.radians(LAT0))


def read(name):
    with open(CLEANED / name, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def xy(lat, lon):
    """Point in metres on the local plane."""
    return (float(lon) * M_PER_DEG_LON, float(lat) * M_PER_DEG_LAT)


def dist(p, q):
    return math.hypot(p[0] - q[0], p[1] - q[1])


def seg_dist(p, a, b):
    """Distance from point p to the segment a-b."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = dx * dx + dy * dy
    if n == 0:
        return dist(p, a)
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / n))
    return dist(p, (a[0] + t * dx, a[1] + t * dy))


def line_dist(p, line):
    """Distance from point p to a polyline (list of points)."""
    if len(line) == 1:
        return dist(p, line[0])
    return min(seg_dist(p, line[i], line[i + 1]) for i in range(len(line) - 1))


def trail_lines():
    """osm_id of each trail -> its line in metres (from trail.geojson)."""
    gj = json.loads((CLEANED / "trail.geojson").read_text(encoding="utf-8"))
    lines = {}
    for f in gj["features"]:
        g = f["geometry"]
        parts = g["coordinates"] if g["type"] == "MultiLineString" else [g["coordinates"]]
        lines[f["properties"]["osm_id"]] = [[xy(lat, lon) for lon, lat in part] for part in parts]
    return lines


class Grid:
    """Points in square cells, to find the points near a place without testing them all."""

    def __init__(self, items, cell):
        self.cell = cell
        self.cells = defaultdict(list)
        for key, p in items:
            self.cells[self._c(p)].append((key, p))

    def _c(self, p):
        return (int(p[0] // self.cell), int(p[1] // self.cell))

    def near(self, p, radius):
        """(key, point) of every point that may lie within `radius` of p (a superset)."""
        cx, cy = self._c(p)
        r = int(radius // self.cell) + 1
        for i in range(cx - r, cx + r + 1):
            for j in range(cy - r, cy + r + 1):
                yield from self.cells.get((i, j), ())

    def within(self, p, radius):
        """[(distance, key)] of the points within `radius` of p, nearest first."""
        return sorted((d, k) for k, q in self.near(p, radius) if (d := dist(p, q)) <= radius)


def nearest(p, items):
    """(distance, key) of the item nearest to p; items = [(key, point)]."""
    return min((dist(p, q), k) for k, q in items)


def quantiles(values, qs=(0.1, 0.25, 0.5, 0.75, 0.9)):
    v = sorted(values)
    if not v:
        return "none"
    return ", ".join(f"p{int(q * 100)} {v[min(len(v) - 1, int(q * len(v)))]:.0f} m" for q in qs)
