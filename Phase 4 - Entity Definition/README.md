# Entity definition (Phase 4)

The data of Phase 2 (`data/cleaned/`) and the computed links of Phase 3 (`data/linked/`) are
mapped onto the teleology of Phase 3 (`knowledge/trentino_hikes_kg_teleology.owl`) with
[Karma](https://github.com/usc-isi-i2/Web-Karma). Each table has one Karma model (R2RML);
a script applies all models with Karma's batch tool, merges the outputs into one KG file and
checks it against the teleology, so anyone can rebuild the KG from the committed models.

| Path | Kind | Content |
|---|---|---|
| `mapping/<table>-model.ttl` | Karma model (R2RML) | how the columns of `<table>.csv` become entities, values and links |
| `kg/<table>.ttl` | generated | the RDF of one table |
| `kg/trentino_hikes_kg.ttl` | generated | all tables merged: the KG |
| `build_kg.py` | script | applies the models, merges and checks |
| `check_reasoner.py` | script | checks the KG with the teleology with the HermiT reasoner |
| `reasoner/trentino_hikes_kg_with_teleology.ttl` | generated, not committed | teleology and KG in one file, for HermiT and Protégé |

Scope: all 32 tables (17 etype tables and 4 link files in `data/cleaned/`, 11 link files in
`data/linked/`); `trail.geojson` is not mapped.

## Identifiers and IRIs

| Etype | Identifier column |
|---|---|
| Trail | `osm_id` (not `sat_ref`: the same SAT number is used for 136 different trails) |
| PointOfInterest, CarPark, Lift | `osm_id` |
| Trailhead | `identifier` |
| TransportStop, TransitLine | `gtfs_id` |
| Municipality | `istat_code` |
| WeatherStation | `station_code` |
| ForecastLocation | `meteo_report_id` |
| DifficultyLevel | `cai_code` |
| Equipment, ExperienceLevel, InclineCategory, HikingCondition | `name` |
| DailyObservation | `weather_station` + `date` |
| WeatherForecast | `forecast_location` + `date` + `altitude_level` (one issue per location, so `issue_date` is left out) |

- Namespace of the entities: `http://knowdive.disi.unitn.it/entity#` (classes and properties
  stay in `http://knowdive.disi.unitn.it/etype#`, the namespace of the teleology).
- Local name: file name of the etype + `_` + identifier, with every character other than
  letters, digits, `-` and `_` replaced by `_`. Examples: `trail_relation_129320`,
  `transport_stop_extra_urban_1`, `equipment_Hiking_boots`,
  `daily_observation_10MS_2026-12-05`, `difficulty_level_EEA`.
- The original identifier is also kept as a value (`has_osm_id`, `has_cai_code`, ...).
- A key of several columns joins its parts with `_`; **empty key parts are left out**.
  Most weather forecasts have no altitude level:
  `weather_forecast_022409ae-b6f4-430a-90c4-e1a07423f88b_2026-12-06`, while one with a level is
  `weather_forecast_14438ac2-9c39-474b-a239-8389a125035f_2026-12-06_1500`.
- **A link IRI takes the prefix of the target etype** (the range of the property), not the
  name of the property or column. A link file therefore gives both IRIs directly from its two
  columns, without the other table's model:
  - `trailhead_nearby_car_park.csv`: `trailhead_TH-45_71926-10_85554` → `car_park_way_1568788071`
  - `trail_nearest_snow_station.csv`: `trail_relation_129320` → `weather_station_49VA`
  - `trail_mountain_area.csv`: `trail_relation_129320` →
    `forecast_location_73fa7229-c343-4d22-80aa-68f460313c93` (mountain areas are forecast locations)
  - the same for the link columns of the etype tables, e.g. `difficulty_level` of `trail.csv`
    → `difficulty_level_EEA`.
- Literal types follow the ranges in the teleology (`xsd:date`, `xsd:decimal`, ...).
  Empty cells give no triple.

## Install Karma

Karma (Web-Karma 2.5.x) is no longer maintained (the repository was archived in April 2025)
and must be built from source with Java 8 and Maven. It needs about 2.5 GB (with the Maven
cache) and 5 to 10 minutes. The macOS steps were tested on macOS 27 on Apple Silicon (M3),
the Windows steps on Windows 11 in Command Prompt (Maven 3.10.3, build about 3 minutes).

Recent Maven (3.9+) stops on a duplicate dependency in Karma: after cloning, open
`Web-Karma/karma-jsonld/pom.xml` and delete the second of the two identical `commons-io` 2.7
`<dependency>` blocks (around line 119), on both systems.

### macOS

1. Java 8 next to your usual Java (which stays the default):
   `brew install --cask zulu@8` (Azul Zulu, native on Apple Silicon; asks for your password).
   Temurin 8 exists for Intel Macs only.
2. Maven: `brew install maven`.
3. Download, fix the pom (above), build:
   ```
   git clone --depth 1 https://github.com/usc-isi-i2/Web-Karma.git ~/Web-Karma
   cd ~/Web-Karma
   JAVA_HOME=$(/usr/libexec/java_home -v 1.8) mvn clean install -Dmaven.test.skip=true
   cd karma-offline
   JAVA_HOME=$(/usr/libexec/java_home -v 1.8) mvn install -P shaded -Dmaven.test.skip=true
   ```
4. Start the web interface:
   ```
   cd ~/Web-Karma/karma-web
   JAVA_HOME=$(/usr/libexec/java_home -v 1.8) mvn jetty:run
   ```

### Windows (Command Prompt)

1. Java 8: `winget install Azul.Zulu.8.JDK` (answer `Y` to the source agreements), or the MSI
   installer of Zulu 8 from azul.com. It installs to `C:\Program Files\Zulu\zulu-8` (check the
   folder name) and adds its `bin` folder to the `Path`, so `java` is then Java 8.
2. Maven: download the "Binary zip archive" from https://maven.apache.org/download.cgi and
   unzip it to a folder outside the repository, e.g. `C:\Users\<you>\Tools`. Add its `bin`
   folder (e.g. `C:\Users\<you>\Tools\apache-maven-3.10.3\bin`) to the `Path`: Start →
   "Edit environment variables for your account" → `Path` (upper list) → Edit → New.
   Changes to the `Path` are seen only by windows opened afterwards: open a new Command Prompt
   and check with `mvn -v`.
3. Download, fix the pom (above), build. `set JAVA_HOME` only applies to this window:
   ```
   set JAVA_HOME=C:\Program Files\Zulu\zulu-8
   cd %USERPROFILE%
   git clone --depth 1 https://github.com/usc-isi-i2/Web-Karma.git
   cd Web-Karma
   notepad karma-jsonld\pom.xml
   mvn clean install -Dmaven.test.skip=true
   cd karma-offline
   mvn install -P shaded -Dmaven.test.skip=true
   ```
   (`notepad` opens the pom for the fix; save and close it before the build.)
4. Start the web interface (in a new window, `set JAVA_HOME` again first):
   ```
   cd %USERPROFILE%\Web-Karma\karma-web
   mvn jetty:run
   ```

In PowerShell the same steps work with `$env:JAVA_HOME = "C:\Program Files\Zulu\zulu-8"`,
`$HOME` instead of `%USERPROFILE%` and quotes around `"-Dmaven.test.skip=true"`.

### Both

The web interface is ready at "Started Jetty Server": open http://localhost:8080; stop it with
Ctrl+C. Karma keeps its files in `karma/` in your home folder and the published files in
`Web-Karma/karma-web/src/main/webapp/publish/`. The `karma-offline` build gives the batch tool
used by `build_kg.py`: `Web-Karma/karma-offline/target/karma-offline-0.0.1-SNAPSHOT-shaded.jar`
in your home folder (the script's default).

## Map a table in Karma

Before mapping a table, tell the others which one you are taking, so that no table is mapped
twice. The example is the pilot, `difficulty_level.csv`.

1. **Import the teleology**: Import → From File →
   `Phase 3 - Knowledge Definition/knowledge/trentino_hikes_kg_teleology.owl`
   (the teleology, not the knowledge teleontology). Once per Karma session: after a restart
   Karma has forgotten it, and the class list in the semantic type dialog shows only `owl:Thing`.
2. **Import the table**: Import → From File → the CSV. Keep comma, `"`, header row 1,
   data from row 2, UTF-8; set **Rows to import to 0** (all rows; the default stops at 10,000).
3. **IRI column**: menu of the identifier column → PyTransform, new column `iri`:
   ```python
   import re
   return "http://knowdive.disi.unitn.it/entity#difficulty_level_" + re.sub(r"[^A-Za-z0-9_-]", "_", getValue("cai_code"))
   ```
   For a key of several columns, leave out the empty parts and join the rest with `_`:
   ```python
   import re
   key = "_".join(v for v in [getValue("forecast_location"), getValue("date"), getValue("altitude_level")] if v)
   return "http://knowdive.disi.unitn.it/entity#weather_forecast_" + re.sub(r"[^A-Za-z0-9_-]", "_", key)
   ```
   For a link file, make one IRI column per side, each with the prefix of the etype of that
   side (e.g. `trailhead_` and `car_park_`; see the IRI rules above).
4. **Semantic types**: click the dot above each column (or column menu → Set Semantic Type).
   - In the dialog, each row has a box on the left (select the row), a round button
     (**Primary**) and a box on the right (**Provenance**: leave it empty).
   - The IRI column: row "uri of Class" → Edit → the class, e.g. `DifficultyLevel`
     (it appears as `DifficultyLevel1 (add)` the first time). Tick the row and Primary, Save.
   - Every other column: row "Property of Class" → Edit → the class node **already made**
     (`DifficultyLevel1`, not a new `DifficultyLevel2`) and the property from
     "Properties of Selected Class" (`has_cai_code`, ...). Tick the row and Primary, Save.
   - Columns whose range is not `xsd:string` need the **Literal Type** in the same dialog
     (`xsd:date`, `xsd:decimal`, `xsd:integer`, `xsd:boolean`, `xsd:dateTime`);
     `build_kg.py` reports every value whose datatype differs from the teleology.
   - Karma runs in "Automatic Mode" and draws its own guesses as links in the graph (in the
     pilot it made `iri` the value of `has_difficulty_level` of an unnamed Trail). A guess is
     not in the Commands list on the left; setting the type yourself replaces it.
   - The result is one node per entity with a `uri` link to its IRI column and one link per
     value column; the IRI column itself gives no value.
   - **Links** (an object property in an etype table, or a link file): make a second IRI
     column for the target with the target's prefix (an empty cell must give `""`, so that no
     link is made), give it "uri of Class" with a new node of the target class (e.g.
     `Municipality1 (add)`), then click the first node → **Add Outgoing Link** → the target
     node and the property (e.g. `has_municipality`). Karma does not always draw this link
     itself: without it the two nodes are separate trees and the link is missing in the RDF.
     Leave the original key column of the target without a type. The target node also gives
     a type triple for each target (the same as in the target's own table; the merge keeps one).
     Two links to the same class need two nodes: in `trail.csv`, `start_point` →
     `Trailhead1` with `has_start_point` and `end_point` → `Trailhead2` with `has_end_point`.
     PyTransform of a target IRI column, e.g. `start_point` of `trail.csv`:
     ```python
     import re
     v = getValue("start_point")
     if v == "":
         return ""
     return "http://knowdive.disi.unitn.it/entity#trailhead_" + re.sub(r"[^A-Za-z0-9_-]", "_", v)
     ```
   - Karma's drawing of the graph can be out of date (a node shown apart from its column with
     a light-blue dot although the type is set). The semantic type dialog of the column and the
     counts of `build_kg.py` show what is really mapped.
5. **Publish**, from the menu next to the worksheet name:
   - Publish → RDF (optional): writes `publish/RDF/<worksheet>.ttl`, useful to look at the
     triples; it also asks for a graph of Karma's internal store. Not needed for the KG.
   - Publish → Model, with the graph `http://knowdive.disi.unitn.it/models/<table>` in
     "Create New Graph" (Karma's suggestion `http://localhost/worksheets/<table>.csv` is
     refused as "Invalid Url format for context"). It writes
     `publish/R2RML/<table>.csv-model.ttl` and a summary `publish/REPORT/<table>.csv.md`
     (PyTransforms and semantic types, useful for the report).
6. Copy the model to `mapping/<table>-model.ttl` and run `build_kg.py` for that table, from the
   repository root. On Windows (Command Prompt):
   ```
   copy "%USERPROFILE%\Web-Karma\karma-web\src\main\webapp\publish\R2RML\<table>.csv-model.ttl" "Phase 4 - Entity Definition\mapping\<table>-model.ttl"
   python "Phase 4 - Entity Definition\build_kg.py" <table>
   ```
   On macOS:
   ```
   cp ~/Web-Karma/karma-web/src/main/webapp/publish/R2RML/<table>.csv-model.ttl "Phase 4 - Entity Definition/mapping/<table>-model.ttl"
   python "Phase 4 - Entity Definition/build_kg.py" <table>
   ```

### Link files

The 15 link files all have the same shape: column 1 is the key of the subject, column 2 the key
of the target, and the file is named `<subject etype>_<column 2>`; the property is
`has_<column 2>` and the target class its range in the teleology. Two were mapped in Karma
(`difficulty_level_required_equipment` from `data/cleaned/` and `lift_trailhead_at_top` from
`data/linked/`): two PyTransforms (`iri` and `target_iri`), "uri of Class" on both, and Add
Outgoing Link with the property; the original key columns have no type. The other 13 models are
copies of the first one with the names replaced, written by

```
python "Phase 4 - Entity Definition/make_link_models.py"           # only models that are missing
python "Phase 4 - Entity Definition/make_link_models.py" --force   # rewrite the generated ones
```

They are normal Karma models: worksheet history and R2RML, so a CSV imported in Karma with
Apply R2RML Model shows the same graph as a hand-made one. The two models made in Karma are
never overwritten. For all 15 files the links in `kg/` are exactly the (subject, target) pairs
of the CSV rows, and the two made in Karma give the same triples as Publish → RDF.

## Build and check the KG

From the repository root, in the project environment (README "Setup"; uses `rdflib`):

```
python "Phase 4 - Entity Definition/build_kg.py"                    # all models
python "Phase 4 - Entity Definition/build_kg.py" difficulty_level   # only these tables
python "Phase 4 - Entity Definition/build_kg.py" --skip-karma       # only merge and check kg/
```

For each table the script prints the rows of the CSV, the entities and the triples it gave.
Java is found with `KARMA_JAVA` (path of the `java` executable), `/usr/libexec/java_home -v 1.8`
on macOS, `JAVA_HOME` or `java`, in this order; the jar with `KARMA_OFFLINE_JAR`, by default
the path above. Building Karma needs Java 8, but the batch tool also ran on Java 21 in the
pilot (same 16 triples). On Windows the Zulu installer puts Java 8 on the `Path`, so `java` works
in windows opened after the install; in an older window ("FileNotFoundError: [WinError 2]"),
open a new one or point `KARMA_JAVA` at Java 8:
`set KARMA_JAVA=C:\Program Files\Zulu\zulu-8\bin\java.exe`
(PowerShell: `$env:KARMA_JAVA = "C:\Program Files\Zulu\zulu-8\bin\java.exe"`).
The output files are sorted, so they only change in git when the triples change.

The check, on the merged KG, against the teleology:

- **errors** (exit status 1): a class or property not in the teleology; a subject outside the
  entity namespace or with other characters in its local name; an entity with more than one
  type; a value whose datatype differs from the range or that is not valid for it (e.g. `1.5` as
  `xsd:integer`); an empty value; an object property
  pointing outside the entity namespace, at an IRI without the prefix of its range, or at an
  entity of another type than the range; a subject outside the domain; more than one value
  for a functional property; an etype table that gives a different number of entities than
  its CSV has rows (two identifiers that become the same IRI after the replacement, or an
  empty identifier), or entities without the prefix of the table;
- **links to or from an entity that its etype table does not create**: every subject and object
  of an object property must be an entity of its class in `kg/<etype>.ttl`. A type alone is not
  enough, since a link file also types both ends of each link. An error when that etype table
  is mapped (a wrong IRI on one side, or a row missing in the table), a warning, one per etype
  table with the number of entities, while the table has no output in `kg/` yet.

Pilot, `difficulty_level`: 4 rows, 4 entities, 16 triples, 0 errors, 0 warnings. The model
applied by `build_kg.py` gives exactly the triples of Publish → RDF in Karma.

## Check with a reasoner

`build_kg.py` checks the KG with rules of its own; `check_reasoner.py` lets the HermiT reasoner
check that the teleology and the KG together are consistent. From the repository root, after
`build_kg.py` (uses `rdflib`, `owlready2` and Java 8 or later, found like for `build_kg.py`):

```
python "Phase 4 - Entity Definition/check_reasoner.py"          # consistency
python "Phase 4 - Entity Definition/check_reasoner.py" --test   # and a test that HermiT finds an error
```

The script writes the teleology and `kg/trentino_hikes_kg.ttl` into one file,
`reasoner/trentino_hikes_kg_with_teleology.ttl` (not committed, rebuilt each run), and runs
HermiT on it with the HermiT jar of the `owlready2` package. It prints whether the ontology is
consistent; exit status 1 if not. With `--test` it adds, in a temporary copy, a second value of a
functional data property to one entity and checks that HermiT then finds the ontology
inconsistent. `--memory` sets the Java heap (MB, default 4000).

- HermiT supports only the datatypes of the OWL 2 datatype map. `xsd:date`, the range of
  `has_date`, is not one of them: HermiT ignores it (the script lists it), and `build_kg.py`
  checks these values instead (valid dates, one per entity).
- Protégé: open `reasoner/trentino_hikes_kg_with_teleology.ttl` and run HermiT (Reasoner →
  HermiT → Start reasoner). Do not open `kg/trentino_hikes_kg.ttl` alone and import the
  teleology afterwards: the KG file has no declarations, so Protégé reads its values and links as
  annotations, and the reasoner does not see them (the metrics then show 83 annotation
  properties). Protégé's HermiT also ignores `xsd:date`.

## Load into GraphDB

We use **GraphDB Free 10.8** (GraphDB 11 needs a license key even for the Free edition; 10.8
runs Free without one, with the same Workbench). Run it with Docker Desktop:

```
docker run -d --name graphdb --restart unless-stopped -p 7200:7200 -v graphdb-home:/opt/graphdb/home ontotext/graphdb:10.8.14
```

(or install GraphDB Desktop 10.8 from Ontotext). Then, from the repository root:

```
python "Phase 4 - Entity Definition/load_graphdb.py"
```

It creates the repository `trentino-hikes-kg` (ruleset RDFS-Plus optimized) if it does not exist
and replaces two named graphs: `http://knowdive.disi.unitn.it/graph/teleology` (the Phase 3 OWL,
986 triples) and `http://knowdive.disi.unitn.it/graph/kg` (`kg/trentino_hikes_kg.ttl`, 170,100
triples). Run it again after every build. With inference the repository has 193,684 statements
(171,086 explicit, 22,598 inferred). The Workbench is at http://localhost:7200; choose the
repository at the top right. The SPARQL queries of the CQs are in `Evaluation/queries/`.

Screenshots for the report (`Documentation/report/images/Phase4_*.png`): the repository summary,
the graphs overview, the class hierarchy, the table and visual graph of the example trail
(SAT 621), and the SPARQL editor with the results of CQ1, CQ6, CQ8, CQ10, CQ11 and CQ12.

## Tables

| Table | Who | Status |
|---|---|---|
| `difficulty_level` | Ayush | done (pilot) |
| `experience_level`, `municipality`, `incline_category`, `equipment`, `hiking_condition`, `transit_line`, `transport_stop`, `car_park`, `point_of_interest`, `lift`, `trailhead`, `trail` | Kristine | done |
| `weather_station` | Ayush | done |
| `forecast_location` | Ayush | done |
| `daily_observation` | Ayush | done |
| `weather_forecast` | Ayush | done |
| the 4 link files of `data/cleaned/` (`difficulty_level_required_equipment`, `experience_level_suitable_difficulty_level`, `hiking_condition_recommended_equipment`, `transport_stop_transit_line`) and the 11 of `data/linked/` | Ayush | done (2 in Karma, 13 with `make_link_models.py`) |
