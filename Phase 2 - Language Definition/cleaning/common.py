"""Shared helpers of the Phase 2 cleaning scripts (paths, parsing, CSV output).

Every cleaning script imports this module. It is not a cleaning step itself.
"""
import argparse
import csv
import json
import math
import re
import sys
from collections import Counter
from datetime import date, datetime
from pathlib import Path

# Windows consoles may not use UTF-8: never crash on a character they cannot show
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(errors="replace")

PHASE2 = Path(__file__).resolve().parent.parent
REPO = PHASE2.parent
RAW = REPO / "Phase 1 - Purpose Definition" / "information_gathering" / "raw"
CLEANED = PHASE2 / "data" / "cleaned"
TERMS = PHASE2 / "language" / "terms.csv"


def args(description, extra=None):
    """Command line: --raw and --out default to the repository folders."""
    p = argparse.ArgumentParser(description=description)
    p.add_argument("--raw", type=Path, default=RAW, help="folder with the raw downloads")
    p.add_argument("--out", type=Path, default=CLEANED, help="folder for the cleaned CSV files")
    if extra:
        extra(p)
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    return a


def need(path):
    """Stop with a clear message when a raw file is missing."""
    if not path.exists():
        sys.exit(f"missing {path}\nrun download_data.py first "
                 "(see 'Phase 1 - Purpose Definition/information_gathering/README.md')")
    return path


def load_osm(raw, name):
    return json.loads(need(raw / name).read_text(encoding="utf-8"))["elements"]


def download_time(raw, name):
    """Download time of a raw file, from raw/download_log.json (None if not logged)."""
    log = raw / "download_log.json"
    if not log.exists():
        return None
    entry = json.loads(log.read_text(encoding="utf-8")).get(name)
    return datetime.fromisoformat(entry["downloaded_at"]) if entry else None


# ------------------------------------------------------------------ terms.csv
def terms_of(domain):
    """Final words (column names) of one entity type in language/terms.csv."""
    with open(TERMS, encoding="utf-8") as f:
        return {r["final_term"] for r in csv.DictReader(f) if r["domain"] == domain and r["final_term"]}


# --------------------------------------------------------------------- output
def fmt(v):
    """Value as written in the cleaned CSV (N9): empty, true/false, plain numbers."""
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return ""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float):
        return f"{v:.6f}".rstrip("0").rstrip(".")
    if isinstance(v, (date, datetime)):
        return v.isoformat()
    return str(v)


def write_csv(out_dir, domain, columns, rows, key, name=None):
    """Write <domain in snake_case>.csv (or `name`, e.g. a link file of two terms of domain).

    Every column must be a final term of the entity type in terms.csv, so the
    files cannot drift from the language. Rows with a duplicate key are an error.
    """
    unknown = [c for c in columns if c not in terms_of(domain)]
    if unknown:
        sys.exit(f"{domain}: columns {unknown} are not final terms of {domain} in terms.csv")
    seen = Counter(tuple(r[k] for k in key) for r in rows)
    dup = [k for k, n in seen.items() if n > 1]
    if dup:
        sys.exit(f"{domain}: {len(dup)} duplicate keys {key}, e.g. {dup[:3]}")
    name = name or re.sub(r"(?<!^)(?=[A-Z])", "_", domain).lower() + ".csv"
    path = out_dir / name
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")  # LF on every system
        w.writerow(columns)
        for r in rows:
            w.writerow([fmt(r.get(c)) for c in columns])
    print(f"   wrote {path.relative_to(REPO) if path.is_relative_to(REPO) else path}: {len(rows)} rows")
    return path


def report(label, before, after, dropped=None):
    """Record counts before and after cleaning, with the reasons for dropped records."""
    print(f"{label}: {before} records before cleaning, {after} after")
    for reason, n in (dropped or {}).items():
        if n:
            print(f"   dropped {n}: {reason}")


# -------------------------------------------------------------------- parsing
NUMBER = re.compile(r"[-+]?\d+(?:[.,]\d+)?")


def number(s):
    """First number in a tag value; None if none."""
    if s is None:
        return None
    if isinstance(s, (int, float)):
        return None if isinstance(s, float) and math.isnan(s) else float(s)
    m = NUMBER.search(str(s))
    return float(m.group().replace(",", ".")) if m else None


def integer(s):
    n = number(s)
    return None if n is None else int(round(n))


def minutes(s):
    """Duration 'H:MM' or 'HH:MM' (also 'HH.MM', seen in the data) to whole minutes."""
    if not s:
        return None
    m = re.fullmatch(r"\s*(\d{1,2})\s*[:.]\s*(\d{2})\s*", str(s))
    if not m:
        return None
    return int(m.group(1)) * 60 + int(m.group(2))


def boolean(s):
    """OSM yes/no; any other non-empty value (e.g. fee hours) counts as yes."""
    if s is None or str(s).strip() == "":
        return None
    return str(s).strip().lower() not in ("no", "false", "0")


def osm_id(e):
    return f"{e['type']}/{e['id']}"


def osm_point(e):
    """(lat, lon) of a node, or the center of a way / relation (out center)."""
    if "lat" in e:
        return e["lat"], e["lon"]
    c = e.get("center")
    return (c["lat"], c["lon"]) if c else (None, None)


def haversine(a, b):
    """Distance in m between two (lat, lon) points."""
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371008.8 * math.asin(math.sqrt(h))


def coord(x):
    """Coordinates rounded to 6 decimals (about 0.1 m)."""
    return None if x is None else round(float(x), 6)


def snake(s):
    """English snake_case value (N7)."""
    return re.sub(r"[^a-z0-9]+", "_", str(s).strip().lower()).strip("_")


def utm_to_latlon(easting, northing, zone=32):
    """UTM (WGS84, northern hemisphere) to (lat, lon) in decimal degrees.

    Krueger series, accurate to well below a metre; avoids a dependency on pyproj.
    """
    a, f = 6378137.0, 1 / 298.257223563
    k0, e0 = 0.9996, 500000.0
    n = f / (2 - f)
    A = a / (1 + n) * (1 + n ** 2 / 4 + n ** 4 / 64)
    beta = [n / 2 - 2 * n ** 2 / 3 + 37 * n ** 3 / 96, n ** 2 / 48 + n ** 3 / 15, 17 * n ** 3 / 480]
    delta = [2 * n - 2 * n ** 2 / 3 - 2 * n ** 3, 7 * n ** 2 / 3 - 8 * n ** 3 / 5, 56 * n ** 3 / 15]
    xi = northing / (k0 * A)
    eta = (easting - e0) / (k0 * A)
    xi_ = xi - sum(b * math.sin(2 * j * xi) * math.cosh(2 * j * eta) for j, b in enumerate(beta, 1))
    eta_ = eta - sum(b * math.cos(2 * j * xi) * math.sinh(2 * j * eta) for j, b in enumerate(beta, 1))
    chi = math.asin(math.sin(xi_) / math.cosh(eta_))
    lat = chi + sum(d * math.sin(2 * j * chi) for j, d in enumerate(delta, 1))
    lon0 = math.radians(zone * 6 - 183)
    lon = lon0 + math.atan2(math.sinh(eta_), math.cos(xi_))
    return math.degrees(lat), math.degrees(lon)


# ------------------------------------------------------------------ elevation
TILE = "Copernicus_DSM_COG_10_N{lat:02d}_00_E{lon:03d}_00_DEM.tif"


class DEM:
    """Copernicus DEM GLO-30 tiles of raw/dem (download_data.py dem), loaded on first use.

    DEM(raw / "dem").at(lat, lon) gives the height in m (EGM2008), bilinear between the four
    nearest cell centres, rounded; None on nodata. A point outside the downloaded tiles
    stops the script with a message.
    """

    def __init__(self, folder):
        self.folder = folder
        self.tiles = {}

    def _tile(self, lat, lon):
        k = (math.floor(lat), math.floor(lon))
        if k not in self.tiles:
            import rasterio
            path = self.folder / TILE.format(lat=k[0], lon=k[1])
            if not path.exists():
                sys.exit(f"point ({lat:.5f}, {lon:.5f}) is outside the downloaded DEM tiles: {path.name} "
                         "is missing; run download_data.py dem (and check TRENTINO_BBOX)")
            with rasterio.open(path) as src:
                self.tiles[k] = (src.read(1), ~src.transform, src.nodata)
        return self.tiles[k]

    def at(self, lat, lon):
        """Bilinear height in m at (lat, lon), None on nodata."""
        band, inv, nodata = self._tile(lat, lon)
        col, row = inv * (lon, lat)
        x, y = col - 0.5, row - 0.5  # relative to cell centres
        h, w = band.shape
        x0 = min(max(int(math.floor(x)), 0), w - 1)
        y0 = min(max(int(math.floor(y)), 0), h - 1)
        x1, y1 = min(x0 + 1, w - 1), min(y0 + 1, h - 1)
        fx, fy = min(max(x - x0, 0.0), 1.0), min(max(y - y0, 0.0), 1.0)
        cells = [band[y0, x0], band[y0, x1], band[y1, x0], band[y1, x1]]
        if nodata is not None and any(c == nodata for c in cells):
            return None
        v = (cells[0] * (1 - fx) * (1 - fy) + cells[1] * fx * (1 - fy)
             + cells[2] * (1 - fx) * fy + cells[3] * fx * fy)
        return int(round(float(v)))


