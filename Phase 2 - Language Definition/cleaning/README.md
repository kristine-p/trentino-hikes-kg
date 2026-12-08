# Cleaning scripts

One script per dataset. Each script reads the raw downloads in
`Phase 1 - Purpose Definition/information_gathering/raw/` (created by `download_data.py`),
writes CSV files to `Phase 2 - Language Definition/data/cleaned/` and prints the number of records
before and after cleaning, with the reason for every dropped record. No script contains
hard-coded counts or record IDs, so they all run on any fresh download.

The output follows N9 (see `../README.md`): one file per entity type, named in snake_case
(`trail.csv`), UTF-8; the column headers are the final words of `language/terms.csv`; dates
`YYYY-MM-DD`, durations in whole minutes, coordinates in WGS84 decimal degrees, `true`/`false`,
missing value = empty cell. `common.py` checks every column against `terms.csv` before a file is
written, and stops on a duplicate key.

The cleaned data in `data/cleaned/` is built from the download of 6 Dec 2026 (see
`raw/download_log.json` and `profile_report.md` in `Phase 1 - Purpose Definition/information_gathering/`).
The figures in `findings.md` refer to the earlier snapshot of 25 Nov 2026.

## Run

From the repository root, with the virtual environment active (see the main README, "Setup"),
in this order:

```
python "Phase 2 - Language Definition/cleaning/clean_trails.py"
python "Phase 2 - Language Definition/cleaning/clean_points_of_interest.py"
python "Phase 2 - Language Definition/cleaning/clean_municipalities.py"
python "Phase 2 - Language Definition/cleaning/clean_car_parks.py"
python "Phase 2 - Language Definition/cleaning/clean_lifts.py"
python "Phase 2 - Language Definition/cleaning/clean_transport.py"
python "Phase 2 - Language Definition/cleaning/clean_weather.py"
python "Phase 2 - Language Definition/cleaning/clean_forecasts.py"
python "Phase 2 - Language Definition/cleaning/clean_elevation.py"
python "Phase 2 - Language Definition/cleaning/clean_rules.py"
```

- `clean_trails.py` and `clean_elevation.py` read the Copernicus DEM tiles in `raw/dem/`: run
  `download_data.py dem` before them (it is part of a full download).
- `clean_forecasts.py` needs `municipality.csv`: run it after `clean_municipalities.py`.
- `clean_elevation.py` updates `trail.csv`, `trailhead.csv`, `lift.csv` and
  `point_of_interest.csv`: run it last, after `clean_trails.py`, `clean_lifts.py` and
  `clean_points_of_interest.py`, and again after rerunning any of them (rerunning it alone counts
  the altitudes it filled before as if they came from OSM).
- Every script takes `--raw <folder>` and `--out <folder>` (defaults: the folders above).
  `clean_weather.py` also takes `--days` (default 7).
- The DEM tiles (~175 MB) are read with `rasterio` (in `requirements.txt`), through the helper
  `DEM` in `common.py`; both scripts run offline in a few seconds.

## Scripts (input → output)

| Script | Dataset (findings.md) | Input (`raw/`) | Output (`data/cleaned/`) |
|---|---|---|---|
| `common.py` | – | – | – (shared helpers: paths, parsing, DEM reader, CSV output checked against `terms.csv`) |
| `clean_trails.py` | 1 SAT trails | `osm_trails_sat.json`, `osm_trails_sat_geom.json`, `dem/` (direction check) | `trail.csv`, `trailhead.csv`, `trail.geojson` |
| `clean_points_of_interest.py` | 2 OSM | `osm_poi.json` | `point_of_interest.csv` |
| `clean_municipalities.py` | 2 OSM | `osm_municipalities.json` | `municipality.csv` |
| `clean_car_parks.py` | 2 OSM | `osm_parking.json`, `osm_municipalities.json` | `car_park.csv` |
| `clean_lifts.py` | 2 OSM | `osm_lifts.json`, `osm_lift_stations.json` | `lift.csv` |
| `clean_transport.py` | 3 Public transport | `gtfs_extraurbano.zip`, `gtfs_urbano.zip` | `transport_stop.csv`, `transport_stop_transit_line.csv`, `transit_line.csv` |
| `clean_weather.py` | 4 Weather stations, 5 Snow fields | `meteo_stations.json`, `meteo_daily_10.75.parquet`, `meteo_daily_400.75.parquet`, `meteo_daily_400.76.parquet`, `snow_fields.xml`, `snow_last7days.xml` | `weather_station.csv`, `daily_observation.csv` |
| `clean_rules.py` | 7 Rules (team) | `../rules/*.csv` (hand-edited, see `../rules/README.md`; option `--rules <folder>`) | `difficulty_level.csv`, `difficulty_level_required_equipment.csv`, `experience_level.csv`, `experience_level_suitable_difficulty_level.csv`, `incline_category.csv`, `equipment.csv`, `hiking_condition.csv`, `hiking_condition_recommended_equipment.csv` |
| `clean_forecasts.py` | 6 Forecasts | `forecast/venues.json`, `forecast/*/*.json`, `download_log.json` (+ `municipality.csv`) | `forecast_location.csv`, `weather_forecast.csv` |
| `clean_elevation.py` | 8 Trail altitude | `dem/Copernicus_DSM_COG_10_*_DEM.tif`; `trail.geojson`, `trail.csv`, `trailhead.csv`, `lift.csv`, `point_of_interest.csv` | `trail.csv`, `trailhead.csv`, `lift.csv`, `point_of_interest.csv` (altitudes added) |

`osm_bus_stops.json` is not used: the GTFS stops are used instead (decision 12).
Dataset 7 (Equipment, HikingCondition, ExperienceLevel, InclineCategory, DifficultyLevel) is
compiled by the team in `rules/`, not cleaned here.

## What each script does

### clean_trails.py (Trail, Trailhead)
- Tags and geometry are joined on the relation id. A trail without geometry (e.g. a route made
  of other routes) has no start or end point and is dropped.
- Junction-to-junction segments are dropped (decision 1: a hike has at least one end not at a
  junction; decided with the team on 7 Dec 2026). A trail is dropped when both its `from` and
  `to` name a junction ("bivio" or "incrocio", case ignored, as `profile_data.py` counts them).
  This is done after the direction check, so their names still count as evidence for the other
  trails, and the trailheads are then merged again from the ends of the kept trails only.
  Trails without `from`/`to` cannot be judged and are kept (46).
- The ways of a relation are chained into one line (flipped where needed; a gap starts a new
  line, written as a MultiLineString). Its first and last point are the start and end point.
- Trail ends of different trails closer than 50 m are one Trailhead, with identifier
  `TH-<lat>-<lon>` (5 decimals) and the most frequent `from`/`to` name of its trail ends.
- Direction: `from`, `to`, `duration:forward` and `ascent` describe the trail from `from` to
  `to`, but a relation may be drawn the other way. For a trail with from and to and different
  end trailheads, the base names (without the "(bivio …)" part, accents, quotes and case) that
  OTHER trails give to its two trailheads are compared: as drawn = from named at the start + to
  named at the end; reversed = from named at the end + to named at the start. If reversed is
  higher, start_point and end_point are swapped and the line in `trail.geojson` is reversed, so
  every line runs from `from` to `to`.
- A trail without name evidence (or with a tie) is checked on altitude, because ascent, descent,
  duration and return_duration describe the from → to direction: if both ascent and descent are
  tagged, |ascent − descent| ≥ 100 m, and the DEM altitude of the end minus the start has the
  opposite sign and is at least 50 m, the trail is flipped the same way. Name evidence wins over
  altitude: when both exist and disagree, the name decision is kept and counted. The trailhead
  names are taken from the corrected ends after all flips. Trails whose altitudes still disagree
  with their tags are counted by reason.
- name: "SAT <ref>: <from> – <to>" (decision 2), leaving out every "( … )" part of `from` and
  `to` (e.g. "SAT 630: Aldeno – Cima Verde" for to = "Cima Verde (bivio 636)"); the OSM name
  when from or to is missing. Trailhead names keep the "(bivio …)" part, which says which trails
  meet there.
- `cai_scale` gives difficulty_level (T, E, EE, EEA) and, for EEA, via_ferrata_grade
  (F, PD, D, MD; decision 4). Other values are left empty and printed.
- length from the tag `distance` (km), else from the geometry; duration and return_duration
  from `duration:forward` / `duration:backward` in minutes (`05.00` is read as 05:00);
  round_trip from the tag `roundtrip`, else true when start and end are less than 50 m apart.
- max_altitude and the trailhead altitude are left empty here and filled by `clean_elevation.py`
  (decision 3).

### clean_points_of_interest.py (PointOfInterest)
- type, in this order (Kristine's correction of the cleaning note, 7 Dec 2026): `tourism`
  alpine_hut and wilderness_hut → bivouac first, so a hut that also serves food stays a hut; then
  `amenity` (restaurant, bar, cafe), so restaurants inside hotels are not lost; then the other
  `tourism` values (viewpoint, attraction); then `natural=peak`, `water=lake`. A hut mapped only
  as `amenity=restaurant` (no `tourism` tag) stays a restaurant. Multi-values such as `restaurant;cafe` take their first known
  value; odd values fall through to the next tag. Elements without a known type are dropped.
- osm_id `node/123`, `way/123`, `relation/123` (N5); ways and relations use their center.
- altitude from the tag `ele` (m, rounded); where it is missing, `clean_elevation.py` fills it
  from the DEM. opening_hours as in OSM.

### clean_municipalities.py (Municipality)
- istat_code from `ref:ISTAT`, kept as text (leading zeros). Only ISTAT codes starting with
  022 (Province of Trento) are kept.
- No altitude: the term was removed from the model on 7 Dec 2026 (OSM has no altitude for
  municipalities, and the forecasts at altitude come from the mountain areas).
  `municipality.csv` = istat_code, name.

### clean_car_parks.py (CarPark)
- Car parks closed to the public are dropped (decision 9): access private, customers, no,
  permit, residents. Not tagged, yes, permissive, destination, … are kept.
- name: the OSM name; otherwise a generated display name "Car park near <municipality>", after
  the municipality whose OSM center is nearest (only ~4% have a name).
- capacity: number of spaces; fee: true/false (a fee with hours counts as true).
- The distance to trailheads is applied when the nearby_car_park links are computed.

### clean_lifts.py (Lift)
- type: cable_car, gondola, chair_lift (mixed_lift kept as mixed_lift).
- Bottom and top station: first and last point of the way (OSM draws aerialways uphill).
- bottom_altitude / top_altitude: `ele` of the `aerialway=station` node that is the end node of
  the way. `osm_lift_stations.json` is downloaded with `out tags` (no coordinates), so stations
  are matched by node id; a station with coordinates within 60 m is used as fallback.
  Missing altitudes are filled by `clean_elevation.py`.

### clean_transport.py (TransportStop, TransitLine)
- gtfs_id is prefixed with the feed, `extra_urban:123` or `urban:123` (N5), because the two
  feeds number their ids independently.
- type from GTFS `route_type`: 3 → bus, 2 → rail, 5/6/7 → cable_car (the Trento–Sardagna cable
  car is route_type 5).
- transit_line of a stop: the lines whose trips stop there (stop_times → trips → routes), in
  `transport_stop_transit_line.csv`, one row per stop and line (decided with the team on
  7 Dec 2026): `gtfs_id` of the stop, `transit_line` = `gtfs_id` of the line. Only lines in
  `routes.txt` are linked. `transport_stop.csv` has one row per stop (gtfs_id, name, latitude,
  longitude); a stop served by no trip has no link row and is counted.
- Station entries (location_type 1), if present, are dropped.

### clean_weather.py (WeatherStation, DailyObservation)
- Weather stations (type weather): the active stations of the archive catalogue, plus any
  inactive one with observations in the window.
- Daily observations (decisions 6 and 8): one row per station and day for the last 7 days of the
  series, ending on the last day that all three series have. precipitation = `sum` of 10.75,
  min_temperature = `min` of 400.75, max_temperature = `max` of 400.76.
- Quality codes 151 and 255 mean missing: the value is left empty. data_quality = the least
  reliable category of the codes of its values, in the order validated (1–3), plausible (7),
  not_validated (145), uncertain (6, 85, 90, 140), estimated (5, 8, 70–82).
- Snow fields (type snow): code, name, altitude; coordinates are UTM 32N with the labels swapped
  (`utmlat` holds the easting, `utmlon` the northing) and are converted to WGS84.
- Snow surveys: snow_depth = `hs`, fresh_snow = `hn` (cm), decoded with the AINEVA coding rules
  (Modello 1, AINEVA "Documento F", sections F.1.7.6 HS and F.1.8.6 HN,
  https://aineva.it/wp-content/uploads/Area_istituzionale/DPC/DocumentoF.pdf):
  HS is plain cm, `//` or `///` = not measured → empty. HN: plain cm (`000` → 0); `999` = trace
  (< 0.5 cm) → 0; `8xx` (800–898) = xx cm with rain on the fresh snow → xx (`800` → 0);
  `899` = trace with rain → 0; `8//` = more than 98 cm with rain, not coded → empty; `//` or
  `///` = measurement not possible → empty. The script prints a count per code class.
  One row per snow field and day (the latest survey of the day, by `oraDB`).
  The snow service gives its own last 7 days (here 29 Nov – 6 Dec), so only surveys in the
  weather observation window are kept (decided with the team on 7 Dec 2026); the others are
  dropped and counted.
  Snow observations have no data_quality.

### clean_forecasts.py (ForecastLocation, WeatherForecast)
- Locations (decision 5): venue type 2 that is a municipality → type municipality. `venues.json`
  has no ISTAT field, so a venue is matched to `municipality.csv` by its normalised name (lower
  case, no accents, letters and digits only; Italian, Ladin, German and English name against each
  part of the OSM name). municipality = the ISTAT code. Type-2 venues matching no municipality
  (14 passes, Madonna di Campiglio, San Martino di Castrozza, "Trento - collina" and
  "Trento - Monte Bondone") are dropped, as decided with the team on 7 Dec 2026.
- Venue type 5: one venue per mountain area and altitude level ("<area> - 1500 m"). The levels
  of one area are one location (type mountain_area, municipality empty); its meteo_report_id is
  the UUID of the venue of the lowest level (1500 m; confirmed with the team on 7 Dec 2026), its name the Italian name without the level
  (e.g. "Dolomiti di Brenta"; the English name if there is no Italian one).
- Venue type 8 (hamlets) shares its municipality's file and is dropped.
- Forecasts: one row per location, day and altitude level, from the daily steps (`1440`; the
  3-hour steps are not used). altitude_level is 1500/2000/2500/3000 for mountain areas and empty
  for municipalities.
- issue_date = download time of the file in `raw/download_log.json` (decision 5).
- min_temperature / max_temperature (°C), precipitation = `rain_fall` (mm),
  precipitation_probability = `rain_probability` (%), fresh_snow (whole cm as in `terms.csv`:
  values below 0.5 cm become 0), snow_level and
  freezing_level (m), wind_gust (km/h, rounded). wind_gust is already in km/h (all values are
  multiples of 3.6, i.e. whole m/s converted), so it is not converted.
- sky_condition: letter codes a–z, translated with the legend of the meteo.report website
  (`data/sky_conditions.json` in https://gitlab.com/tinia-euregio/tinia-website) into English
  snake_case (N7), e.g. A → clear_sky, C → partly_cloudy, L → light_snow_and_sun.

### clean_elevation.py (Trail, Trailhead, Lift, PointOfInterest)
- Copernicus DEM GLO-30 (1 arc-second, ~30 m, heights in m above EGM2008), decision 3, read from
  the 1×1° tiles in `raw/dem/` with rasterio and sampled with bilinear interpolation between the
  four nearest cell centres; values rounded to whole metres. A point outside the downloaded
  tiles stops the script with a message.
- max_altitude: highest DEM value along the trail, sampled every 30 m along the line (the DEM
  resolution), both ends included.
- Trailhead altitude: DEM value at the point.
- Lift: a missing station altitude is taken from the DEM; if bottom is then higher than top,
  bottom and top are swapped.
- PointOfInterest: OSM `ele` kept when present, otherwise the DEM value. On peaks the DEM is
  usually lower than the summit (median 19 m in this snapshot), because 30 m cells smooth the top.
- Attribution (required): Copernicus DEM GLO-30, produced using Copernicus WorldDEM-30 © DLR e.V.
  2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the
  European Union and ESA; all rights reserved (free licence with attribution,
  https://registry.opendata.aws/copernicus-dem/).

### clean_rules.py

Reads the team's hand-edited rules files instead of `raw/` (they are not downloaded). Lists in those
files ("Hiking boots; Water") become link files with one pair per row. Every equipment item,
difficulty code, season, operator and source ID they refer to must exist, otherwise the script
stops. Source IDs are replaced by the source titles. The avalanche rule (status "Future
improvement") is not written. Added on 8 Dec 2026.

## Known limitations

- **Trails whose altitudes still disagree with their tags:** 12 trails keep the direction they
  are drawn in, although the DEM altitude of their ends goes the other way to ascent − descent:
  6 because |ascent − descent| < 100 m (loops, ridges: the tags hardly say which way is up),
  3 because their ends are less than 50 m apart in height (DEM noise or the trailhead merge
  could decide the sign), and 3 because the trailhead names say they are drawn the right way
  (names win). Accepted by the team on 7 Dec 2026.
- **DEM altitudes of summits are too low:** for the peaks that OSM tags with `ele`, the DEM
  reads a median of about 20 m lower, 1 in 10 more than 95 m lower (narrow summits and towers,
  where a 30 m cell averages the top with the slopes, or an OSM point slightly off the top).
  The OSM `ele` is kept where it exists; the DEM fills only the missing values.
- **Generated car park names** use the municipality whose OSM centre is nearest, which is not
  always the municipality the car park is in, or the place hikers know it by.
- **Trails below 1,500 m** use the municipality forecast as published, without a height
  correction (Phase 2 README, decision of 7 Dec 2026).

## Links computed later

These links are not in the raw data. They are computed from the cleaned files when the KG is
built: incline_category, nearby_point_of_interest, nearest_weather_station,
nearest_snow_station, mountain_area, municipality (Trailhead, TransportStop), nearby_car_park,
nearby_transport_stop, trailhead_at_top, car_park_at_bottom, suitable_difficulty_level,
required_equipment, recommended_equipment.

## Record counts (snapshot of 6 Dec 2026)

| Script | Entity type | Before | After | Main reasons dropped |
|---|---|---|---|---|
| `clean_trails.py` | Trail | 1,135 | 625 | 504 junction-to-junction segments (decision 1); 6 without geometry (relations without ways; 5 of them already reported by download_data.py); 46 without from/to kept. Direction (on all 1,129 trails before the junction drop): 1,076 checked, 17 flipped by names, 51 by altitude, 4 name/altitude conflicts (names kept); 12 kept trails still disagree with ascent/descent (see Known limitations) |
| `clean_trails.py` | Trailhead | 1,250 ends of the kept trails | 1,106 | ends of different trails closer than 50 m merged |
| `clean_points_of_interest.py` | PointOfInterest | 6,658 | 6,658 | none (peak 1,974, restaurant 1,463, viewpoint 939, bar 717, cafe 619, attraction 297, lake 252, alpine_hut 235, bivouac 162) |
| `clean_municipalities.py` | Municipality | 166 | 166 | none |
| `clean_car_parks.py` | CarPark | 10,882 | 7,043 | closed to the public (decision 9): private 1,929, customers 1,769, no 84, permit 56, residents 1; 308 OSM names, 6,735 generated |
| `clean_lifts.py` | Lift | 207 | 207 | none (chair_lift 136, gondola 56, cable_car 15); 75 of 414 station altitudes from OSM |
| `clean_transport.py` | TransportStop | 3,973 | 3,973 | none; every stop is served by a line |
| `clean_transport.py` | TransportStop – TransitLine (`transport_stop_transit_line.csv`) | 8,103 stop–line pairs | 8,103 | none (every line is in `routes.txt`) |
| `clean_transport.py` | TransitLine | 165 | 165 | none (bus 163, rail 1, cable_car 1) |
| `clean_weather.py` | WeatherStation | 262 (207 weather + 55 snow) | 172 (117 weather + 55 snow) | 90 inactive stations without observations in the window |
| `clean_weather.py` | DailyObservation (weather) | 7,206,439 series rows | 770 | rows outside the window 29 Nov – 5 Dec 2026; the three series are merged into one row per station and day; data_quality plausible 702, estimated 68 |
| `clean_weather.py` | DailyObservation (snow) | 108 surveys | 92 | 16 outside the observation window 29 Nov – 5 Dec 2026; hs: 92 plain cm; hn: 80 plain cm, 5 × 999 trace → 0, 1 × 8xx with rain, 6 × `//`/`///` → empty |
| `clean_forecasts.py` | ForecastLocation | 320 venues | 173 (166 municipality + 7 mountain_area) | 108 hamlets; 18 type-2 venues that are not municipalities (passes, resort villages); 28 mountain-area venues = 7 areas × 4 levels |
| `clean_forecasts.py` | WeatherForecast | 1,164 daily steps | 1,164 | none; 6 days, 6 – 11 Dec 2026 |
| `clean_rules.py` | Equipment / DifficultyLevel / ExperienceLevel / InclineCategory | 24 / 4 / 2 / 3 | same | none (team data) |
| `clean_rules.py` | HikingCondition | 11 rules | 10 | 1 future improvement (avalanches) |
| `clean_rules.py` | links: required / recommended equipment, suitable difficulty | 30 / 34 / 4 | same | none |
| `clean_elevation.py` | Trail, Trailhead, Lift, PointOfInterest | 625 / 1,106 / 207 / 6,658 | same | none dropped; max_altitude 625 of 625, trailhead altitude 1,106 of 1,106; lift stations 75 from OSM + 339 from the DEM, 5 lifts swapped; POI altitude 2,248 from OSM + 4,410 from the DEM |
