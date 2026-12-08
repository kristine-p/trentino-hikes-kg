# Rules data (clothing, equipment and warning rules)

Source data for the entity types DifficultyLevel, ExperienceLevel, InclineCategory, Equipment and
HikingCondition (information gathering, dataset 7: compiled by the team). These files are the
team's own data, not downloaded: they are edited by hand here, in the repository, and
`cleaning/clean_rules.py` turns them into the cleaned files in `data/cleaned/`.

| File | What it holds |
|---|---|
| `difficulty_levels.csv` | The CAI levels T, E, EE, EEA: plain-language name, message to the hiker, required equipment |
| `experience_levels.csv` | beginner, experienced, and the difficulty levels that suit each |
| `incline_categories.csv` | gentle, moderate, steep: maximum gradient and maximum ascent |
| `equipment.csv` | One row per item, type `gear` or `clothing`, with its source |
| `rules.csv` | Season rules S1–S3 and weather rules W1–W8 (HikingCondition), avalanche rule A1 (future improvement) |
| `variables.csv` | The variables the rules test: meaning, unit, which entity and property they come from, Phase 1 name |
| `sources.csv` | Where the rules and limits come from (SRC1–SRC15) |

Lists inside a cell are separated by `; ` (e.g. `Hiking boots; Water`). Every item in a list must
exist in `equipment.csv` (or be a CAI code / source ID): `clean_rules.py` stops otherwise.

## How a rule is read

- **Season rules** (S1–S3) have a `season` and no variable: they hold for the whole season.
- **Weather rules** compare `variable` with `threshold` using `operator` (`<`, `<=`, `>`, `>=`).
  The threshold has the unit of the variable (`variables.csv`).
- **Two values compared** (ice W3, snow W4): the variable is a difference, e.g.
  `freezing_level - max_altitude < 0` = the freezing level is below the trail's highest point.
- **Computed variables** (W1, W3, W4) are defined in `variables.csv`. W4's variable has a value
  only on days with forecast precipitation > 0, since the forecast gives a snow level on dry days too
  (on dry days the rule does not fire).
- **Snow on the ground** (W8): `snow_depth` of the latest observation at the trail's nearest snow
  station with snow depth measurements in the period (computed with each download), so W8 covers snow that is already lying and W4 snow that is falling.
- **time_window** (only W1): `precipitation_total` is the total over the last `time_window` days.
- **season**: meteorological seasons of the hike date: winter December–February, summer
  June–August, spring_autumn March–May and September–November; `any` = all year.
- Forecast variables are taken for the day of the hike, from the trail's mountain area at the
  altitude level closest to its highest point, or from its municipality (W7: always the
  municipality, i.e. the valley).

## Decisions

Agreed with the team on 7 Dec 2026 (see the Phase 2 README): `season` added to HikingCondition;
message to the hiker → `description`; source → `source`; the difficulty filter of the ice rule
(EE, EEA only) dropped; the sheet's type, data source and status columns stay out of the KG.

Decided on 8 Dec 2026:

| Topic | Decision | Reason |
|---|---|---|
| Incline limits | gentle: up to 100 m/km and 500 m ascent; moderate: up to 150 m/km and 1,000 m; steep: above | Phase 1 gave no numbers. Calibrated on Trentino examples (SRC10: Val Gola, about 18 %, "very steep"; SRC11: about 8 %, "easy for the trained hiker") and a grading scheme with the same bands (SRC12); both limits are measured in the trail's steeper direction (the larger of ascent and descent: an out-and-back hike climbs the descent on the way back); our 545 trails with ascent and length split into 89 / 154 / 302 (both limits apply; length and duration stay separate filters in the queries) |
| W1 rain | one rule: total precipitation ≥ 20 mm over the last 3 days (was 30 mm, without a source) | at least one "very intense" rain day's worth of rain (ISTAT index R20: ≥ 20 mm in a day, SRC13); catches both several rainy days and a single downpour; replaces "≥ 10 mm on each day" |
| W2 rain likely | probability of precipitation ≥ 60 % (was 50 %) | the US National Weather Service words 30–50 % as "chance" and 60–70 % as "likely" (SRC14), and the message says "Rain is likely" |
| W5 heat | maximum temperature ≥ 28 °C, kept as a team decision | no source gives an air temperature for hiking; the 28 °C of the sports-medicine literature (SRC15) is a WBGT, which also counts humidity and sun. 28 °C air temperature is already very hot for a mountain hike with climbing, so the team keeps it as a cautious limit |
| W3, W4 | variable = difference with the trail's highest point, compared with 0 | `threshold` must be a number, the comparison value differs per trail |
| W3 season | `any` (was `summer` in Phase 1) | ice on the high parts of a trail matters in spring and autumn too |
| W6 wind | gusts ≥ 50 km/h | lower bound of Beaufort force 7 (50–61 km/h): walking against the wind is difficult (SRC9, ARPAE Emilia-Romagna; same scale from the US National Weather Service); avoid exposed ridges |
| W7 (new) | valley minimum temperature < 0 °C → frost warning | covers frost in valleys during temperature inversions, which the freezing level misses |
| Variable names | the property names of the KG (`precipitation_probability`, …), no units in names | each rule points at the property it tests; old names kept in `variables.csv` |
| Equipment | the sheet's recommendation texts split into 24 items; "As E, plus …" written out | one item per row, linked to levels and rules |
| W4 snow | the snow level counts only on days with forecast precipitation > 0 | the forecast gives a snow level on dry days too (866 of 1,164 rows), so W4 warned about snow when none was falling |
| W8 (new) | snow depth > 0 cm at the trail's nearest snow station with measurements in the period → snow on the ground | CQ11 asks about snow already lying, which W4 (falling snow) does not cover; the station may lie lower or higher than the trail |
| Experienced hikers | suitable levels T, E, EE, EEA (were EE, EEA) | "suitable" means a level the hiker can manage (gloss of `suitable_difficulty_level`); CQ2 can still sort or filter on EE, EEA |
| Sources | SRC2: the official CAI classification of difficulty (2021). SRC3 and SRC8 (Visit Trentino "Caution in the mountains", made with SAT and the Trentino Alpine Rescue) fill the former gap "SAT / mountain rescue guidance" | official Trentino guidance |

History: copied from the team's working sheet (Phase 1, revision 4) on 7 Dec 2026, restructured
on 8 Dec 2026. The earlier layout is in the git history (commit 2c0c0ec).

## Still open

- Nothing: the last three thresholds (W1, W2, W5) got their sources on 8 Dec 2026 (see Decisions).
