# Rules data (clothing, equipment and warning rules)

Source data for the entity types DifficultyLevel, Equipment, HikingCondition, ExperienceLevel and
InclineCategory (information gathering, dataset 7: compiled by the team). These files are the
team's own data, not downloaded: they are edited by hand here, in the repository.

| File | What it holds |
|---|---|
| `rules.csv` | One row per rule: difficulty rules D1–D4 (equipment per CAI level), season rules S1–S3 (clothing per season), weather rules W1–W6 (advice triggered by observed or forecast weather), avalanche rule A1 |
| `variables.csv` | The variables the rules test, with meaning, unit and data source |
| `sources.csv` | Where the rules come from (SRC1–SRC7), with links |

Status (7 Dec 2026): **draft**. Copied unchanged from the team's working sheet (revision 4, last
edited in Phase 1); from now on the files here are the master copy. Still open:

- sources SRC2 (CAI difficulty scale) and SRC3 (SAT / mountain rescue guidance) are "to add";
- thresholds marked "Threshold to verify" (W1, W2, W5, W6) need a source; W6 has no threshold yet;
- the variables `trail_max_altitude_m` (now: `max_altitude` of Trail, from the Copernicus DEM) and
  `forecast_wind_gust` (unit: km/h, see the cleaning README) are settled but not yet updated here.

How the columns map to the model (agreed with the team on 7 Dec 2026, see the Phase 2 README):

- Variable, Operator, Threshold, Window → HikingCondition `variable`, `operator`, `threshold`,
  `time_window`; Season → `season` (summer, winter, spring_autumn, any); the season rules S1–S3 are
  conditions with a season and no variable.
- Recommendation → Equipment items (one per item, type gear or clothing), linked by
  `has_required_equipment` (D1–D4) or `has_recommended_equipment` (season and weather rules).
- Message to the user → `description`; Source → `source`.
- The difficulty filter of W3 (EE, EEA) is dropped: ice matters on every trail.
- Type, Data source and Status are working notes and stay out of the KG; A1 (avalanches) is a
  future improvement and stays out.

The script that turns these files into the cleaned entity files (`data/cleaned/`) is still to do.
