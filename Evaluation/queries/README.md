# SPARQL queries of the competency questions

One query per CQ of Phase 1 (`cqNN.rq`), and an example of the hiking conditions on hand-set
values (`conditions_example.rq`), run on the GraphDB repository loaded by
`Phase 4 - Entity Definition/load_graphdb.py`. Run them all (the CQs first, then the example) and
save the results in `../results/<name>.csv`:

```
python Evaluation/run_queries.py
python Evaluation/run_queries.py cq05 conditions_example    # only these queries
```

They can also be pasted into the SPARQL editor of the Workbench (http://localhost:7200).

**Parameters.** The parameters of each question are set once, in the `VALUES` line at the top of
the query (in CQ11 and CQ12 the subqueries compute their values for every day of the KG, and the
day is chosen there): the trail (CQ5–CQ11 use SAT 621, Sopramonte – Viote on Monte Bondone, a trail
suitable for beginners that has car parks, bus stops and places to eat), the day of the hike and the
user's position or town. "Today" is 6 Dec 2026, the day of the weather download: the forecasts go
from 6 to 11 Dec and the observations from 29 Nov to 5 Dec.

| CQ | How the KG answers it | Rows |
|---|---|---|
| CQ1 | difficulty levels suitable for `experience_level_beginner`, incline category not steep | 214 |
| CQ2 | levels suitable for experienced but not for beginners (EE, EEA), with ascent, duration and ascent per hour | 126 |
| CQ3 | trails suitable for beginners that start within 10 km of a position (Trento centre), or pass near a point of interest with a given name (Lago di Lamar) | 36 |
| CQ4 | lifts whose top station is near the start of a trail with more descent than ascent | 3 |
| CQ5 | duration, return duration, length, ascent, descent, highest point | 1 |
| CQ6 | huts, restaurants, bars and cafes within 200 m of the trail, and the advice (pack lunch or not) | 1 |
| CQ7 | car parks near the start; the way back: round trip, walking back (return duration) or lines that stop near the end and near the start | 1 |
| CQ8 | lines that stop in Trento and near the start (there) or near the end (back), with the stops | 5 |
| CQ9 | equipment required by the difficulty level of the trail | 7 |
| CQ10 | mountain forecast at the altitude level closest to the top of the trail, valley forecast of the municipality of the start; the hiking conditions of the season and those whose rule holds, with the recommended equipment | 2 |
| CQ11 | precipitation over the time window of the condition at the nearest weather station, latest snow depth at the nearest snow station, compared with the operator and threshold of the rule; the recommended equipment of the conditions that hold | 2 |
| CQ12 | CQ1 with a car park at the start, the way back (CQ7), lunch (CQ6); every hiking condition evaluated on the mountain and valley forecasts (CQ10) and the observations (CQ11), with the operator and threshold of the rule; equipment of the difficulty level (CQ9) and of the conditions that hold, each item once; trails of at least 60 min, the shortest first (first 20) | 20 |
| Map (`trail_map.rq`) | the route of the trail on Waymarked Trails and OpenStreetMap, from its OpenStreetMap id; its start and end, the car parks near the start and the stops near the start and the end, with coordinates and a Google Maps link | depends on the trail |
| Example (`conditions_example.rq`) | every hiking condition evaluated on two hand-set days (not real data): a summer day with rain and heat, a mild and dry autumn day; whether each condition holds, with its value, threshold and recommended equipment | 22 |

All 12 CQs could be written as SPARQL queries, and all return an answer. The hiking conditions
are rules in the KG (`has_variable`, `has_operator`, `has_threshold`, `has_time_window`,
`has_season`): the queries evaluate them on the forecasts and observations, so a new or changed
condition needs no change to the queries, except for a variable that they do not compute yet.

**Links to the map.** CQ1–CQ3 and CQ12 give for each trail `map`, its route on Waymarked Trails
(hiking map, elevation profile, GPX), built from its OpenStreetMap id, and `start_on_map`, a
Google Maps link to its start; CQ4 gives `map` and `lift_on_map`, the bottom station of the lift.
`trail_map.rq` gives these links for one trail, with its end, the car parks near the start and the
stops near the start and the end.

**Example on hand-set values.** The weather snapshot is dry and in winter, so `rain_likely`,
`recent_heavy_rain`, `hot_day`, `summer_clothing` and `spring_autumn_clothing` cannot hold on it.
`conditions_example.rq` evaluates all 11 conditions on two invented days set in its `VALUES`
block (15 Jul 2026: 70 % rain probability, 30 °C, 25 mm of rain in the last 3 days; 15 Oct 2026:
10 %, 15 °C, no rain), in the same generic way as CQ10 and CQ11. On the summer day `hot_day`,
`rain_likely`, `recent_heavy_rain` and `summer_clothing` hold, on the autumn day
`spring_autumn_clothing`; the other conditions do not hold on either day. Change the values in
`VALUES` to try other days.

Limitations of the answers:

- CQ3: the distance is on an equirectangular projection (enough within Trentino); "near a place"
  means the place is within 200 m of the trail line.
- CQ4: only 39 of 207 lifts have a trailhead within 300 m of the top station (40 links), and few
  trails from those trailheads go mostly down, so only 3 answers.
- CQ7, CQ8: no timetables, so the lines tell how to get there and back, not when.
- CQ10, CQ12: the mountain areas have forecasts at 1500–3000 m; a trail whose top is lower uses the
  1500 m level.
- CQ11, CQ12: the stations are the nearest to the trail line, with no altitude condition.
