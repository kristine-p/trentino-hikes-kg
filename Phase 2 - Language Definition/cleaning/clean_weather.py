#!/usr/bin/env python3
"""Clean the weather stations, snow fields and their daily observations
(Meteotrentino archive + snow field service): WeatherStation, DailyObservation.

    python clean_weather.py [--raw RAW] [--out OUT] [--days 7]

Input   raw/meteo_stations.json, raw/meteo_daily_10.75.parquet (precipitation),
        raw/meteo_daily_400.75.parquet (min temperature), raw/meteo_daily_400.76.parquet
        (max temperature), raw/snow_fields.xml, raw/snow_last7days.xml
Output  weather_station.csv, daily_observation.csv

One script for both sources because both give WeatherStation and DailyObservation rows.

Weather stations (type weather): the active stations of the archive catalogue, plus any
inactive one that has observations in the window.
Daily observations (decision 6, decision 8): one row per station and day for the last
--days days of the series (7 by default, ending on the last day all three series have),
- precipitation = column sum of 10.75, min_temperature = column min of 400.75,
  max_temperature = column max of 400.76;
- quality codes 151 and 255 mean missing: the value is left empty;
- data_quality = the least reliable category of the codes of its values, in the order
  validated (1-3), plausible (7), not_validated (145), uncertain (6, 85, 90, 140),
  estimated (5, 8, 70-82) (terms.csv, Meteotrentino quality codes).
Snow fields (type snow): code, name, altitude; the coordinates are UTM 32N with the labels
swapped (utmlat holds the easting, utmlon the northing) and are converted to WGS84.
Snow surveys: snow_depth = hs, fresh_snow = hn (cm), decoded with the AINEVA coding rules
(Modello 1, AINEVA "Documento F", sections F.1.7.6 HS and F.1.8.6 HN,
https://aineva.it/wp-content/uploads/Area_istituzionale/DPC/DocumentoF.pdf):
- HS is not coded: plain cm; "//" or "///" = not measured -> empty.
- HN: plain cm (000 -> 0); 999 = trace (< 0.5 cm) -> 0; 8xx (800-898) = xx cm with rain on the
  fresh snow -> xx (800 = rain, no fresh snow -> 0); 899 = trace with rain -> 0; "8//" = more
  than 98 cm with rain, not coded -> empty; "//" or "///" = measurement not possible -> empty.
One row per snow field and day (the latest survey of the day, by oraDB). Only surveys in the
weather observation window are kept (the snow service gives its own last 7 days; Kristine's
review, 7 Dec 2026), the others are dropped and counted.
"""
import json
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import datetime, timedelta

from common import args, coord, integer, need, report, utm_to_latlon, write_csv

SERIES = {"precipitation": ("10.75", "sum"), "min_temperature": ("400.75", "min"),
          "max_temperature": ("400.76", "max")}
MISSING = {151, 255}
CATEGORIES = ["validated", "plausible", "not_validated", "uncertain", "estimated"]
QUALITY = {1: "validated", 2: "validated", 3: "validated", 7: "plausible", 145: "not_validated",
           6: "uncertain", 85: "uncertain", 90: "uncertain", 140: "uncertain",
           5: "estimated", 8: "estimated", **{c: "estimated" for c in range(70, 83)}}


def prop(p, *names):
    for n in names:
        if n in p:
            return p[n]
    raise KeyError(f"none of {names} in the station properties {sorted(p)}")


def xml_records(path):
    strip = lambda t: t.split("}")[-1]  # noqa: E731
    return [{strip(c.tag): (c.text or "").strip() for c in r} for r in ET.parse(path).getroot()]


def hs_value(s, seen):
    """Snow depth HS (cm): not coded; "//" / "///" = not measured."""
    s = (s or "").strip()
    if s == "" or set(s) == {"/"}:
        seen["not measured (//, ///)"] += 1
        return None
    if not s.isdigit():
        seen[f"unknown {s!r}"] += 1
        return None
    seen["plain cm"] += 1
    return int(s)


def hn_value(s, seen):
    """Fresh snow HN (cm) with the AINEVA codes, see the module docstring."""
    s = (s or "").strip()
    if s == "" or set(s) == {"/"}:
        seen["measurement not possible (//, ///)"] += 1
        return None
    if s == "8//":
        seen["8// more than 98 cm with rain, not coded"] += 1
        return None
    if not s.isdigit():
        seen[f"unknown {s!r}"] += 1
        return None
    v = int(s)
    if v == 999:
        seen["999 trace (< 0.5 cm)"] += 1
        return 0
    if v == 899:
        seen["899 trace with rain"] += 1
        return 0
    if 800 <= v <= 898:
        seen["8xx xx cm with rain"] += 1
        return v - 800
    seen["plain cm"] += 1
    return v


def main():
    import pandas as pd

    a = args("Clean the weather stations and observations: weather_station.csv, daily_observation.csv",
             lambda p: p.add_argument("--days", type=int, default=7, help="days of observations to keep"))

    # ------------------------------------------------------------ daily series
    frames, last = {}, []
    for term, (code, col) in SERIES.items():
        df = pd.read_parquet(need(a.raw / f"meteo_daily_{code}.parquet"),
                             columns=["station", "date", col, "quality"])
        df["date"] = pd.to_datetime(df["date"]).dt.date
        frames[term] = (df, col)
        last.append(df["date"].max())
    end = min(last)
    start = end - timedelta(days=a.days - 1)
    print(f"Observation window: {start} to {end} ({a.days} days, last day of all three series)")

    obs = {}
    unknown_q = Counter()
    rows_before = 0
    in_window = 0
    for term, (df, col) in frames.items():
        rows_before += len(df)
        w = df[(df["date"] >= start) & (df["date"] <= end)]
        in_window += len(w)
        print(f"   series {SERIES[term][0]} ({term}): {len(df)} rows, {len(w)} in the window")
        for st, d, v, q in w[["station", "date", col, "quality"]].itertuples(index=False):
            r = obs.setdefault((st, d), {"weather_station": st, "date": d, "_q": []})
            q = int(q)
            if q in MISSING or pd.isna(v):
                r[term] = None
                continue
            r[term] = round(float(v), 1)
            if q in QUALITY:
                r["_q"].append(QUALITY[q])
            else:
                unknown_q[q] += 1
    for r in obs.values():
        qs = r.pop("_q")
        r["data_quality"] = max(qs, key=CATEGORIES.index) if qs else None
    observations = [r for r in obs.values()
                    if any(r.get(t) is not None for t in SERIES)]
    empty = len(obs) - len(observations)

    # ---------------------------------------------------------------- stations
    feats = json.loads(need(a.raw / "meteo_stations.json").read_text(encoding="utf-8"))["features"]
    with_obs = {r["weather_station"] for r in observations}
    stations, dropped_st = [], Counter()
    for f in feats:
        p = f["properties"]
        code = str(prop(p, "code", "station", "codice", "id")).strip()
        if not (p.get("active") or code in with_obs):
            dropped_st["inactive, no observations in the window"] += 1
            continue
        lon, lat = f["geometry"]["coordinates"][:2]
        stations.append({"station_code": code, "name": str(prop(p, "name", "nome")).strip(),
                         "type": "weather", "latitude": coord(lat), "longitude": coord(lon),
                         "altitude": integer(prop(p, "alt", "altitude", "quota"))})
    codes = {s["station_code"] for s in stations}
    orphan = [r for r in observations if r["weather_station"] not in codes]
    observations = [r for r in observations if r["weather_station"] in codes]
    n_weather_obs = len(observations)
    quality_counts = Counter(r.get("data_quality") for r in observations)

    # -------------------------------------------------------------- snow fields
    fields = xml_records(need(a.raw / "snow_fields.xml"))
    for s in fields:
        # labels swapped in the source: utmlat = easting, utmlon = northing
        lat, lon = utm_to_latlon(float(s["utmlat"]), float(s["utmlon"]))
        stations.append({"station_code": s["codice"].strip(), "name": s["nome"].strip() or None,
                         "type": "snow", "latitude": coord(lat), "longitude": coord(lon),
                         "altitude": integer(s.get("quota"))})
    snow_codes = {s["codice"].strip() for s in fields}
    surveys = xml_records(need(a.raw / "snow_last7days.xml"))
    latest, hs_seen, hn_seen, dropped_sv = {}, Counter(), Counter(), Counter()
    for s in surveys:
        code = s.get("codStaz", "").strip()
        if code not in snow_codes:
            dropped_sv["snow field not in the list of snow fields"] += 1
            continue
        try:
            d = datetime.strptime(s["dataMis"][:10], "%d/%m/%Y").date()
        except (KeyError, ValueError):
            dropped_sv["no valid date"] += 1
            continue
        if not start <= d <= end:
            dropped_sv[f"outside the observation window {start} to {end}"] += 1
            continue
        when = (s.get("dataMis", ""), integer(s.get("oraDB")) or 0)  # oraDB is HMM, e.g. 930
        if (code, d) in latest and latest[(code, d)][0] >= when:
            dropped_sv["older survey of the same day"] += 1
            continue
        latest[(code, d)] = (when, {"weather_station": code, "date": d,
                                    "snow_depth": hs_value(s.get("hs"), hs_seen),
                                    "fresh_snow": hn_value(s.get("hn"), hn_seen)})
    snow_obs = [v for _, v in latest.values()]
    observations += snow_obs

    stations.sort(key=lambda r: (r["type"], r["station_code"]))
    observations.sort(key=lambda r: (r["weather_station"], r["date"]))
    report("WeatherStation", len(feats) + len(fields), len(stations), dropped_st)
    print(f"   weather {len(stations) - len(fields)}, snow {len(fields)}")
    report("DailyObservation (weather)", rows_before, n_weather_obs,
           {f"outside the window {start} to {end} (rows of the three series)": rows_before - in_window,
            "all values missing (quality 151/255)": empty,
            "station not in the catalogue": len(orphan)})
    print("   (rows of the three series are merged into one observation per station and day)")
    print(f"   data_quality: {dict(quality_counts)}")
    if unknown_q:
        print(f"   ! quality codes not in the mapping (value kept, not counted in data_quality): {dict(unknown_q)}")
    report("DailyObservation (snow)", len(surveys), len(snow_obs), dropped_sv)
    print(f"   hs (snow_depth) codes: {dict(hs_seen)}")
    print(f"   hn (fresh_snow) codes: {dict(hn_seen)}")

    write_csv(a.out, "WeatherStation",
              ["station_code", "name", "type", "latitude", "longitude", "altitude"],
              stations, key=["station_code"])
    write_csv(a.out, "DailyObservation",
              ["weather_station", "date", "precipitation", "min_temperature", "max_temperature",
               "snow_depth", "fresh_snow", "data_quality"],
              observations, key=["weather_station", "date"])


if __name__ == "__main__":
    main()
