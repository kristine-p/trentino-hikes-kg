#!/usr/bin/env python3
"""Clean the local forecasts (meteo.report open data): ForecastLocation, WeatherForecast.

    python clean_forecasts.py [--raw RAW] [--out OUT]

Input   raw/forecast/venues.json (list of venues), raw/forecast/*/*.json (one file per venue),
        raw/download_log.json (download time = issue date), data/cleaned/municipality.csv
        (written by clean_municipalities.py; run it first)
Output  forecast_location.csv, weather_forecast.csv

Locations (decision 5):
- Venue type 2 that is a municipality -> type municipality. venues.json has no ISTAT field,
  so a venue is matched to municipality.csv by its normalised name (lower case, no accents,
  letters and digits only), trying name_ita, name_lld, name_deu, name_eng against every part
  of the OSM name ("Italian name - Ladin name"). municipality = the ISTAT code.
  Type-2 venues matching no municipality (mountain passes, resort villages such as Madonna di
  Campiglio, parts of Trento) are dropped. A name part shared by two municipalities is not
  used for matching.
- Venue type 5 = mountain area: one venue per area and altitude level ("<area> - 1500 m").
  The levels of one area are one location (type mountain_area, municipality empty); its
  meteo_report_id is the UUID of the venue of the lowest level, its name the Italian name
  (name_ita, else name_eng) without the level suffix, e.g. "Dolomiti di Brenta", like the
  Italian names of the municipalities; its coordinates those of that venue.
- Venue type 8 (hamlets) shares its municipality's file: not a location, dropped.
- Other venue types are dropped and counted.
Forecasts:
- One row per location, day and altitude level, from the daily steps (key "1440"; the
  3-hour steps "180" are not used). A step key is "1440" followed by the offset in minutes
  from the start of the file; date = (start + offset).date(). altitude_level is the venue
  elevation for mountain areas (1500/2000/2500/3000 m) and empty for municipalities.
- issue_date = download time of the file (raw/download_log.json; the files have no issue
  date, decision 5).
- min_temperature / max_temperature = temperature_minimum / temperature_maximum (°C),
  precipitation = rain_fall (mm), precipitation_probability = rain_probability (%),
  fresh_snow (cm, rounded to whole cm as terms.csv says: values below 0.5 cm become 0), snow_level and freezing_level (m), wind_gust (km/h, rounded).
  wind_gust is already in km/h: every value is a multiple of 3.6, i.e. whole m/s converted
  by meteo.report, so it is not converted again.
- sky_condition: the file gives a letter code (A-Z); its meaning is the English name in
  the legend of the meteo.report website, data/sky_conditions.json of
  https://gitlab.com/tinia-euregio/tinia-website (ids a-z), written in snake_case (N7).
  An unknown code is left empty and counted.
"""
import csv
import json
import re
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime, timedelta

from common import args, coord, download_time, integer, need, number, report, write_csv

TYPE_MUNICIPALITY, TYPE_MOUNTAIN, TYPE_HAMLET = "2", "5", "8"
DAILY = "1440"
# meteo.report legend (tinia-website, data/sky_conditions.json): id -> name_eng
SKY = {
    "a": "Clear sky", "b": "Sunny", "c": "Partly cloudy", "d": "Mostly cloudy", "e": "Cloudy",
    "f": "Showers", "g": "Heavy showers", "h": "Moderate rainfall", "i": "Heavy rainfall",
    "j": "Light rainfall", "k": "Light showers", "l": "Light snow and sun", "m": "Snow and sun",
    "n": "Light snow", "o": "Moderate snow", "p": "Heavy snow", "q": "Wet snow and sun",
    "r": "Wet snow", "s": "Haze", "t": "Mountain haze", "u": "Unstable", "v": "Thunderstorm",
    "w": "Unstable with wet snow", "x": "Wet snow thunderstorm",
    "y": "Unstable with snow thunderstorm", "z": "Snow thunderstorm",
}
LEVEL = re.compile(r"\s*-\s*(\d+)\s*m\s*$")


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]", "", s.lower())


def sky(code, odd):
    v = SKY.get(str(code or "").strip().lower())
    if v is None:
        if code not in (None, ""):
            odd[code] += 1
        return None
    return re.sub(r"[^a-z0-9]+", "_", v.lower()).strip("_")


def file_of(raw, url):
    """Raw file of a forecast url: raw/forecast/<folder>/<file> (as saved by download_data.py)."""
    folder, name = url.rsplit("/", 2)[-2:]
    return f"forecast/{folder}/{name}", raw / "forecast" / folder / name


def main():
    a = args("Clean the forecasts: forecast_location.csv, weather_forecast.csv")
    venues = json.loads(need(a.raw / "forecast" / "venues.json").read_text(encoding="utf-8"))
    with open(need(a.out / "municipality.csv"), encoding="utf-8") as f:
        owners = defaultdict(set)
        for m in csv.DictReader(f):
            for part in [m["name"], *re.split(r"\s+-\s+|/", m["name"])]:
                if norm(part):
                    owners[norm(part)].add(m["istat_code"])
        # a name part shared by two municipalities would match the wrong one: not used
        by_name = {k: next(iter(c)) for k, c in owners.items() if len(c) == 1}

    dropped = Counter()
    locations = {}      # meteo_report_id -> row
    files = []          # (location id, altitude level, log key, path)
    areas = defaultdict(list)
    matched = set()
    for v in venues:
        typ = str(v.get("id_venue_type"))
        if typ == TYPE_HAMLET:
            dropped["hamlet (type 8, shares its municipality's forecast)"] += 1
        elif typ == TYPE_MUNICIPALITY:
            code = next((by_name[norm(v.get(k))] for k in ("name_ita", "name_lld", "name_deu", "name_eng")
                         if norm(v.get(k)) and norm(v.get(k)) in by_name), None)
            if code is None:
                dropped["type 2 matching no municipality (e.g. a pass)"] += 1
                continue
            if code in matched:
                dropped["second venue of the same municipality"] += 1
                continue
            matched.add(code)
            locations[v["id"]] = {"meteo_report_id": v["id"], "name": v.get("name_ita") or v.get("name_eng"),
                                  "type": "municipality", "latitude": coord(v["lat"]),
                                  "longitude": coord(v["lon"]), "municipality": code}
            files.append((v["id"], None, *file_of(a.raw, v["url"])))
        elif typ == TYPE_MOUNTAIN:
            m = LEVEL.search(v.get("name_eng") or "")
            if not m:
                dropped["mountain area without altitude level in its name"] += 1
                continue
            if v.get("elevation") not in (None, int(m.group(1))):
                print(f"   ! {v['name_eng']}: elevation {v['elevation']} differs from the level in the name")
            areas[LEVEL.sub("", v["name_eng"]).strip()].append((int(m.group(1)), v))
        else:
            dropped[f"venue type {typ}"] += 1
    n_mountain_venues = sum(len(x) for x in areas.values())
    for area, levels in areas.items():
        levels.sort(key=lambda x: x[0])
        first = levels[0][1]
        name = LEVEL.sub("", first.get("name_ita") or "").strip() or area
        locations[first["id"]] = {"meteo_report_id": first["id"], "name": name, "type": "mountain_area",
                                  "latitude": coord(first["lat"]), "longitude": coord(first["lon"]),
                                  "municipality": None}
        for level, v in levels:
            files.append((first["id"], level, *file_of(a.raw, v["url"])))

    rows, odd_sky, missing, steps, bad_key = [], Counter(), 0, 0, 0
    for loc, level, log_key, path in files:
        if not path.exists():
            missing += 1
            continue
        d = json.loads(path.read_text(encoding="utf-8"))
        issued = download_time(a.raw, log_key)
        start = datetime.fromisoformat(d["start"])
        for k, r in sorted(d.get(DAILY, {}).items()):
            steps += 1
            if not k.startswith(DAILY):
                bad_key += 1
                continue
            day = (start + timedelta(minutes=int(k[len(DAILY):]))).date()
            rows.append({
                "forecast_location": loc, "date": day, "altitude_level": level,
                "issue_date": issued,
                "min_temperature": number(r.get("temperature_minimum")),
                "max_temperature": number(r.get("temperature_maximum")),
                "precipitation": number(r.get("rain_fall")),
                "precipitation_probability": integer(r.get("rain_probability")),
                "fresh_snow": integer(r.get("fresh_snow")),
                "snow_level": integer(r.get("snow_level")),
                "freezing_level": integer(r.get("freezing_level")),
                "wind_gust": integer(r.get("wind_gust")),
                "sky_condition": sky(r.get("sky_condition"), odd_sky),
            })

    locs = sorted(locations.values(), key=lambda r: (r["type"], r["name"] or ""))
    rows.sort(key=lambda r: (r["forecast_location"], r["date"], r["altitude_level"] or 0))
    report("ForecastLocation", len(venues), len(locs), dropped)
    print(f"   municipality {sum(x['type'] == 'municipality' for x in locs)}, mountain_area "
          f"{len(areas)} ({n_mountain_venues} venues = areas x altitude levels)")
    report("WeatherForecast", steps, len(rows), {"step key not of the form 1440<minutes>": bad_key})
    if missing:
        print(f"   ! {missing} forecast files missing (rerun download_data.py forecast)")
    print(f"   days: {sorted({str(r['date']) for r in rows})}")
    print(f"   sky_condition: {dict(Counter(r['sky_condition'] for r in rows).most_common())}")
    if odd_sky:
        print(f"   ! sky_condition codes not in the legend, left empty: {dict(odd_sky)}")

    write_csv(a.out, "ForecastLocation",
              ["meteo_report_id", "name", "type", "latitude", "longitude", "municipality"],
              locs, key=["meteo_report_id"])
    write_csv(a.out, "WeatherForecast",
              ["forecast_location", "date", "altitude_level", "issue_date", "min_temperature",
               "max_temperature", "precipitation", "precipitation_probability", "fresh_snow",
               "snow_level", "freezing_level", "wind_gust", "sky_condition"],
              rows, key=["forecast_location", "date", "altitude_level"])


if __name__ == "__main__":
    main()
