# Information gathering – findings

> **Note (7 Dec 2026):** the cleaned data of Phase 2 uses a new download of 6 Dec 2026, so record
> counts differ slightly from those below (e.g. 1,135 trails instead of 1,128). Changes since:
> altitudes from the Copernicus DEM GLO-30 tiles (decision 3); decision 1 applied in the cleaning
> (junction-to-junction segments dropped); altitude removed from Municipality; POI type: alpine huts
> before amenity, so huts that also serve food stay huts. Current figures and rules:
> `Phase 2 - Language Definition/cleaning/README.md`. The profile of 25 Nov is
> `profile_report.md` at commit 4277ab3.

Snapshot: downloaded on **25 Nov 2026** with `download_data.py`; every file with its source, query,
server and time is listed in `raw/download_log.json`, and `profile_report.md` gives the record counts
and fill rates. All figures below come from that snapshot (OpenStreetMap is edited daily, so a new
download gives slightly different numbers). Decisions taken on 29 Nov 2026.

How the data was examined: each source was first explored directly (Overpass queries on OSM, the
catalogue files of the Meteotrentino archive, the snow and forecast services, the Trentino Trasporti
open data page), then downloaded and profiled with the two scripts in this folder.

## Sources

| # | Dataset | Source / format | Licence | Etypes |
|---|---|---|---|---|
| 1 | SAT trails | OSM route relations (`route=hiking`, operator SAT), Overpass JSON | ODbL | Trail, Trailhead, DifficultyLevel |
| 2 | POIs, car parks, lifts, municipalities | OSM, Overpass JSON | ODbL | PointOfInterest, CarPark, Lift, Municipality |
| 3 | Public transport | Trentino Trasporti GTFS, extra-urban + urban (zip of CSV files) | CC BY 4.0 | TransportStop, TransitLine |
| 4 | Weather stations + daily observations | archivio.meteotrentino.it (JSON catalogue, Parquet daily series) | CC BY 4.0 | WeatherStation, DailyObservation |
| 5 | Snow fields | Meteotrentino services `listaCampiNeve`, `tuttiUltimiRilieviNeve` (XML) | CC BY 4.0 | WeatherStation (snow), DailyObservation |
| 6 | Forecasts | meteo.report open data (JSON, one file per location) | CC BY 4.0 | WeatherForecast, ForecastLocation |
| 7 | Equipment / condition rules | compiled by the team (CAI/SAT, mountain rescue guidance, Visit Trentino) | own | Equipment, HikingCondition, ExperienceLevel, InclineCategory |
| 8 | Trail altitude | elevation service on the trail geometry (to be added in Phase 2, see decision 3) | to verify | Trail, Trailhead |

## What the data contains

### 1. SAT trails (OSM)
- **1,128 SAT trails** (1,127 with geometry, 456,079 points). Tags (`osm_trails_sat.json`) and
  geometry (`osm_trails_sat_geom.json`) are separate files, joined on the relation `id`.
- Fill rates: ref 100%, reg_ref 95%, cai_scale 95%, distance 95%, ascent 93%, descent 93%,
  duration:forward 95%, duration:backward 94%, from/to 96%, **name 39%**, roundtrip 2%,
  ele:from/ele:to 1%.
- Difficulty: E 781, EE 183, **T only 34**, EEA 71 (EEA:D 25, EEA:PD 25, EEA:F 17, EEA:MD 3,
  EEA 1 = via ferrata grade), missing 59.
- **Trails are network segments, not hikes**: 507 run from one junction with another trail
  ("bivio …") to another, 434 have one end at a junction, 187 have no end at a junction.
- Start and end points are not tags: they come from the geometry (first / last point).
- No altitude in the tags (ele:from/to 1%) → decision 3.
- Formats are clean except 2 durations written with a dot (`05.00`, `08.00`).

### 2. Other OSM data
- Points of interest: peaks 1,975, restaurants 1,379, viewpoints 939, bars 712, cafés 613,
  attractions 298, lakes 251, alpine huts 235, bivouacs 162 (+ a few hotels / guest houses).
  Alpine huts: altitude 74%, opening hours 17%; restaurants, bars, cafés: opening hours 23–25%.
- Car parks: 10,859. Access: not tagged 4,169, yes 2,768, private 1,927, customers 1,757, other 238.
  Name 4%, fee 40%, capacity 16%.
- Lifts: 207 (136 chair lifts, 56 gondolas, 15 cable cars), name 98%; **opening hours 3%,
  foot passengers 0%**; 489 station nodes, altitude 17%.
- Municipalities: **166**, name, ISTAT code and population 100% (complete for the province).
- Bus stop nodes (`osm_bus_stops.json`): not used, GTFS has better stops (decision 12).

### 3. Public transport (Trentino Trasporti GTFS)
- Extra-urban: 2,857 stops, 121 routes (120 bus, 1 rail), calendar **10 Sep 2026 – 25 Jun 2027**.
- Urban: 1,116 stops, 44 routes (43 bus, 1 cable car Trento–Sardagna), calendar 10 Sep 2026 – 8 Jun 2027.
- The website gives 31 Aug 2026 – 8 Jun 2027; the calendar in the data is what counts.
- Archived feeds for earlier periods exist (see decision 8).

### 4. Weather stations and daily observations (archivio.meteotrentino.it, opened Nov 2026)
- 207 stations (117 active, 85–3,093 m), 108 active stations with a daily rain series.
- Daily series from 1920 to 24 Nov 2026: precipitation 10.75 (2.95 M rows), minimum and maximum
  temperature 400.75 / 400.76 (2.13 M rows each). Columns: station, date, n, n_valid, n_missing,
  min, mean, max, sum, quality. Daily rain = `sum`.
- **Gap-free**: missing values are reconstructed with AI and flagged by the quality code.
  Times in solar time (UTC+1).
- Coverage: last 7 days ≈ 120 stations per series; 15–30 June 2026 ≈ 106 stations.
- The old live service used by project 7 only returns the last ~40 hours, so it is not used.

### 5. Snow fields
- 55 snow fields (code, name, altitude, UTM coordinates – **the labels `utmlat` / `utmlon` are
  swapped**: `utmlat` holds the easting).
- Last 7 days: 38 surveys from 12 fields (18–25 Nov 2026). Fields (AINEVA codes, Italian):
  dataMis (date), codStaz (e.g. 8PAN), hs = snow depth cm, hn = fresh snow cm, ta/tmin/tmax, …;
  "//" = missing.
- Snow field codes differ from station codes (8PAN ↔ T0008 via the station notes).
- Surveys only in the snow season: no snow observations in summer.

### 6. Forecasts (meteo.report, Euregio)
- 320 locations: 184 municipalities and passes, 108 hamlets (same forecast as their municipality),
  28 mountain areas with forecasts at 1,500 / 2,000 / 2,500 / 3,000 m; 212 distinct files.
- **6 days ahead** (snapshot: 25 Nov – 1 Dec 2026), daily and 3-hourly steps. Daily variables:
  temperature_maximum, temperature_minimum, rain_fall, rain_probability, fresh_snow, snow_level,
  freezing_level, sky_condition, sunshine_duration, wind_speed, wind_gust, wind_direction.
- **No issue date** in the file, only the forecast window; updated twice a day.

## Coverage of the CQs

| CQ | Covered by | Status |
|---|---|---|
| CQ1, CQ2 level / incline | cai_scale, ascent, distance | ok (T rare: beginners get T + E) |
| CQ3 near me / near a place | trail geometry, POIs | ok (computed distance) |
| CQ4 lift up, hike down | lifts geometry + trail ends, ascent/descent | partly: lift opening times and foot passengers rarely mapped → decision 11 |
| CQ5 duration, length, ascent, descent | duration, distance, ascent, descent | ok (93–95%) |
| CQ6 hut / restaurant on the way | POIs + trail geometry | ok (computed); opening hours not reliable (future improvement) |
| CQ7 car park, back to the car | car parks, trail ends, loop / out-and-back | ok with decisions 1 and 9 |
| CQ8 public transport from/to Trento | GTFS stops + lines | ok for the snapshot date; other periods → decision 8 |
| CQ9 equipment | cai_scale → team rules | ok |
| CQ10 clothing today | forecast (municipality + mountain areas, freezing level) + trail altitude | ok once altitude is added (decision 3) |
| CQ11 recent rain / snow | archive daily rain; snow fields; forecast fresh_snow / snow_level | ok (snow observations only in winter) |
| CQ12 combined | all | ok once the above are solved |

## Decisions (29 Nov 2026)

| # | Topic | Decision | Reason / consequence |
|---|---|---|---|
| 1 | What is a hike | A hike is a SAT trail with **at least one end not at a junction** (621 of 1,128 trails), walked as a loop or out and back (duration doubled). | Junction-to-junction segments cannot be reached by car or bus. Chaining segments into longer hikes = future improvement. |
| 2 | Trail name | Display name built from ref, from and to, e.g. "SAT 420A: Le Laste – Trincee". | Only 39% of trails have a name. |
| 3 | Trail altitude | Look up start, end and highest point in an **elevation service** (e.g. Open-Meteo / Copernicus DEM, ~90 m) from the trail geometry, in a Phase 2 script. | Needed by CQ10 and the freezing-level / snow-line rules. Licence and accuracy to verify. |
| 4 | Difficulty levels | T, E, EE, EEA as DifficultyLevel; via ferrata grade (F, PD, D, MD) as an attribute of EEA trails. | Keeps the CAI scale; the grade is only meaningful for EEA. |
| 5 | Forecasts | Keep only the **latest** forecast per location and day; issueDate = download time. Use **municipality forecasts + mountain-area forecasts** (altitude levels) → new etype **ForecastLocation**; hamlets map to their municipality, passes are not used. | Answers the teacher's question 4. Mountain areas give the temperature at the trail's altitude. ER model and PFsheet to update. |
| 6 | Observations | One DailyObservation per station per day (rain, min, max temperature) from the gap-free series, keeping the quality code; snow surveys as DailyObservation of snow fields (snow depth, fresh snow). | |
| 7 | Snow outside winter | Without snow surveys, CQ11 answers on rain and on the forecast fresh_snow / snow_level. | Surveys exist only in the snow season. |
| 8 | Reference date / demo | **Build the KG with the current snapshot first** (reference date 25 Nov 2026: observations of the 7 days before, forecast of the 6 days after, current timetable). The demo period (peak season) is decided after the KG runs. | Archived timetables exist: Mobility Database `mdb-1031` (valid 28 Jun 2025 – 26 Jun 2026, ~1 MB, no account) and Transitland (summer 2026, 27 Jun – 9 Sep 2026, academic account needed). A demo would use a 1–2 week extract in a separate `demo` folder. |
| 9 | Car parks | Keep car parks with access not private / customers / no / permit / residents (about 7,000), within the trailhead distance; generate display names. | Only 4% have a name. |
| 10 | Model size | All 16 etypes have data or are team-defined; none is cut. **ForecastLocation** is added (decision 5). | |
| 11 | Lifts | Assume gondolas and cable cars carry hikers in summer; chair lifts are flagged "check locally". | Opening times (3%) and foot passengers (0%) are rarely mapped. |
| 12 | Bus stops | Use GTFS stops (3,973, linked to lines); `osm_bus_stops.json` is not used. | |

## Cleaning notes for Phase 2
- Durations `05.00`, `08.00` → `05:00`, `08:00`.
- POI type: classify by `amenity` (restaurant, bar, cafe) before `tourism`, so restaurants inside
  hotels are not lost; map odd values (`yes`, `Apres_Ski,_Caffe`).
- Snow fields: `utmlat` holds the easting and `utmlon` the northing; convert UTM → lat/lon.
- Car parks: filter by access (decision 9); generate display names.
- Trail without geometry: relation 2168823 – check (probably a route made of other routes).
- Daily rain value = column `sum`; temperatures = `min` / `max` of their series; keep `quality`.

## Additional source checked: visittrentino.info (24 Nov 2026)
- 1,574 curated hikes ("tours") with filters on difficulty, duration, distance, ascent and features.
  Each tour: status open/closed, difficulty (e.g. T1 Easy) and overall difficulty, distance, duration,
  ascent, descent, highest and lowest point, properties (round trip, family-friendly,
  public-transport-friendly, refreshment stops, scenic, …), author's equipment advice, directions,
  start-point weather, GPX/KML export. Tours are **whole hikes** (loops or A→B), not SAT segments.
- Source: Outdooractive project `api-trentino`, content © Trentino Marketing / local tourist boards.
  No open licence found; the data is served with the site's own API key → **not reusable as a dataset
  without permission**.
- Possible uses:
  1. Language: their terms (round trip, family-friendly, public-transport-friendly, refreshment stops,
     T1–T6 difficulty, schema.org `SportsActivityLocation`) as alignment candidates in Phase 2.
  2. Knowledge: safety guidance for the Equipment / HikingCondition rules (layering, check the forecast
     48 h before, match the hike to the least experienced member), cited as a source.
  3. Validation: compare durations / difficulty of a few well-known hikes with our KG.
  4. Data: only with permission (ask the teacher / Trentino Marketing for Outdooractive API access).
- Avalanche bulletin: linked from visittrentino to the Euregio service (avalanche.report), daily
  bulletins as CAAMLv6 JSON; winter only → future improvement (licence to confirm).
