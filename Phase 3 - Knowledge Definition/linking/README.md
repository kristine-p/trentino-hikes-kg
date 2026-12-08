# Linking scripts (Phase 3)

The object properties that no dataset gives directly are computed here from the cleaned
data of Phase 2: proximity links, nearest stations, mountain area, incline category and
municipality. The scripts only read `Phase 2 - Language Definition/data/cleaned/` and write
to `Phase 3 - Knowledge Definition/data/linked/`; no Phase 2 file is changed.

Every output file is a link file as in N9: one pair per row, the key of the entity and the
key of the linked entity, with column names from `language/terms.csv` (checked by the
Phase 2 `write_csv`, which is reused). Each script prints the number of links and the
distances found, so the thresholds below can be checked on every new download.

| Script | Links | Rule |
|---|---|---|
| `link_trails.py` | Trail → `nearby_point_of_interest` | every POI within 200 m of the trail line |
| | Trail → `nearest_weather_station`, `nearest_snow_station` | the station of that type closest to the trail line among those with measurements in the downloaded period (precipitation / snow depth); no altitude condition |
| | Trail → `mountain_area` | the mountain area whose point is closest to the centre of the trail (no borders are published: limitation) |
| | Trail → `incline_category` | first category whose limits the trail meets in its steeper direction: the larger of ascent and descent, per km and in total; none without ascent or length |
| `link_trailheads_lifts.py` | Trailhead → `nearby_car_park`, `nearby_transport_stop` | every car park / stop within 500 m |
| | Lift → `trailhead_at_top` | every trailhead within 300 m of the top station |
| | Lift → `car_park_at_bottom` | every car park within 300 m of the bottom station |
| `link_municipalities.py` | Trailhead, TransportStop → `municipality` | the municipality whose OSM boundary contains the point |

ForecastLocation → `municipality` is already in `forecast_location.csv` (Phase 2).

**The two station links change with each download.** A station is linked only if it has
measurements in the downloaded period, so that the rain and snow rules (W1, W8) always have a
value: in the download of 6 Dec 2026, 107 of 117 weather stations had precipitation and only
23 of 55 snow fields had snow depth (with the plain nearest snow field, W8 could never fire for
428 of 625 trails). Run `link_trails.py` again after every new weather download.
No altitude condition is applied: the stations give only the observed rain and snow, while
everything that depends on height comes from the forecasts at altitude levels.

Incline categories on the data of 6 Dec 2026: 89 gentle, 154 moderate, 302 steep; 80 trails
have no ascent or length (45 trails have more descent than ascent and are classified by it).

`link_municipalities.py` needs the municipality boundaries with their geometry, which the
Phase 1 download does not include (it keeps only the tags). The script downloads them once
into `raw/osm_municipality_boundaries.json` with the Overpass helper of `download_data.py`
and logs the download in `raw/download_log.json`; `--force` downloads them again.

`geo.py` holds the shared helpers: distances in metres on a local plane around 46° N (error
well under 1 % over Trentino), point-to-line distance and a grid index. Only the Python
standard library is used.

## Run

From the repository root, after the Phase 2 cleaning:

```
python "Phase 3 - Knowledge Definition/linking/link_trails.py"
python "Phase 3 - Knowledge Definition/linking/link_trailheads_lifts.py"
python "Phase 3 - Knowledge Definition/linking/link_municipalities.py"
```

## Distances

Measured on the data of 6 Dec 2026; the Phase 1 drafts were kept (agreed on 8 Dec 2026):

| Link | Distance | Share linked | Alternatives measured |
|---|---|---|---|
| POI near a trail | 200 m | 523 of 625 trails, 2,968 pairs (262 alpine huts) | 100 m: 469 trails, 1,909 pairs (244 huts); 300 m: 558 trails, 4,034 pairs |
| Car park near a trailhead | 500 m | 488 of 1,106 trailheads | 300 m: 431; 1,000 m: 637 |
| Stop near a trailhead | 500 m | 308 of 1,106 trailheads | 300 m: 248; 1,000 m: 419 |
| Trailhead at a lift's top | 300 m | 39 of 207 lifts | 500 m: 57 (most lifts serve ski slopes, not trails) |
| Car park at a lift's bottom | 300 m | 94 of 207 lifts | 500 m: 108 |

Many trailheads are junctions where an out-and-back hike turns around, far from any road,
so a large share without a car park or stop is expected.
