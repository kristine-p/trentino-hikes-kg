# Trentino Hikes KG

Knowledge Graph project for the *Knowledge Graphs* course (UniTn, 2026), project proposal no. 12:
**Trentino Hikes, extended with weather information**.

The KG models the hiking trails of Trentino together with nearby points of interest and weather
observations, so that it can answer competency questions such as:

- Where are the main trails around me?
- Which trails are closest to popular tourist destinations?
- Which trail can be done in under N hours?
- What is the elevation of this trail?
- Which trail passes close to a restaurant?
- Which trail had no rain in the last three days? Which trail is covered in snow?

The project follows the **iTelos** methodology. This repository is based on the official
[KG-2026 project template](https://github.com/mayukh-bagchi-research/KG-2026-UniTn-ProjectGitRepoTemplate).

## Repository structure

| Folder | iTelos phase | Contents |
|---|---|---|
| `Phase 1 - Purpose Definition/` | Purpose definition | Scenarios, personas, competency questions, ER model, informal etype/property labels |
| `Phase 2 - Language Definition/` | Language definition | Fixed language terms, alignment to the Language Teleontology (LTLO / UKC), cleaned datasets |
| `Phase 3 - Knowledge Definition/` | Knowledge definition | Teleology (TLO/ETG) built from reference fragments, alignment to the Knowledge Teleontology (KTLO), dataset-to-schema alignment |
| `Phase 4 - Entity Definition/` | Entity definition | Entity identification, data mappings, the final KG (EG) |
| `Evaluation/` | Evaluation | KG statistics, knowledge/data layer metrics, SPARQL queries for the CQs and their results |
| `Metadata/` | Metadata | Metadata for the language, knowledge, data and KG resources |
| `Documentation/` | Report and slides | `report/` = LaTeX project report (also synced to Overleaf), final presentation |

## Data sources

| Data | Source | Licence |
|---|---|---|
| SAT hiking trails | [OpenStreetMap](https://wiki.openstreetmap.org/wiki/Trentino/Sentieri) (Overpass API) | ODbL |
| Points of interest, car parks, lifts, municipalities | OpenStreetMap (Overpass API) | ODbL |
| Public transport stops and lines | [Trentino Trasporti GTFS](https://www.trentinotrasporti.it/it/opendata-it) | CC BY 4.0 |
| Weather stations, daily rain and temperature | [Meteotrentino archive](https://archivio.meteotrentino.it) | CC BY 4.0 |
| Snow fields | [Meteotrentino open data](https://dati.trentino.it/dataset/dati-recenti-dei-campi-neve) | CC BY 4.0 |
| Weather forecasts | [meteo.report open data](https://meteo.report/open_data/forecasts/trentino.json) | CC BY 4.0 |
| Altitudes (trails, trailheads, lifts, points of interest) | [Copernicus DEM GLO-30](https://registry.opendata.aws/copernicus-dem/) | free, attribution required |

Details, coverage of the competency questions and open decisions:
`Phase 1 - Purpose Definition/information_gathering/findings.md`.

### Raw data, reproducibility and credits
- The raw downloads are **not in the repository** (`raw/` is in `.gitignore`). Re-create them with
  `download_data.py` (see the README in `Phase 1 - Purpose Definition/information_gathering/`).
- The sources change over time (OpenStreetMap is edited daily, forecasts and snow surveys only cover
  a few days, the GTFS feed is replaced), so a new download gives slightly different data.
  `raw/download_log.json` (committed) records the URL, query and time of every file of the snapshot
  this project uses, and `profile_report.md` its record counts and fill rates. The cleaned data and
  the KG built from that snapshot are the frozen basis of the report.
- Credits, required by the licences for everything published here that is derived from the data:
  - Map data © OpenStreetMap contributors, available under the Open Database License (ODbL);
    published data derived from it must also be under the ODbL.
  - Weather, snow and station data: Provincia Autonoma di Trento – Meteotrentino, CC BY 4.0.
  - Forecasts: meteo.report open data (Euregio weather services), CC BY 4.0.
  - Public transport: Trentino Trasporti S.p.A., CC BY 4.0.
  - Altitudes: Copernicus DEM GLO-30, produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014
    and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union
    and ESA; all rights reserved.

## Setup

The scripts need **Python 3.9 or newer** (check with `python --version` on Windows,
`python3 --version` on macOS). All Python packages are installed in **one virtual environment at
the repository root**. Each person creates their own; `.venv/` is not committed.

**Windows** (PowerShell or Command Prompt, in the repository folder):
```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```
If PowerShell refuses to run `activate`, run once:
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

**macOS** (Terminal, in the repository folder):
```
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Each new session, activate the environment again (second line above); the prompt then starts
with `(.venv)` and the command is `python` on both systems.

### Conventions
- Run scripts from the **repository root**, e.g.
  `python "Phase 1 - Purpose Definition/information_gathering/download_data.py"`.
  Scripts find their own files relative to their own folder, so this works from anywhere.
- A new package goes into `requirements.txt` (with a minimum version) in the same commit as the
  script that uses it; the others then run `pip install -r requirements.txt` again.
- Text files are read and written as **UTF-8** (`encoding="utf-8"`), so the scripts give the same
  result on Windows and macOS.
- Every script that downloads or transforms data is documented in the README of its folder:
  input files, output files and how to run it.
- Names of entity types, properties and data columns follow the naming conventions in
  `Phase 2 - Language Definition/README.md` (e.g. `has_length`, no units in names).

## Using the KG

The KG (`Phase 4 - Entity Definition/kg/trentino_hikes_kg.ttl`) is queried in **GraphDB Free
10.8**, run with **Docker Desktop** (Windows or macOS). We use 10.8 because GraphDB 11 and newer
need a licence key, even for the Free edition. You also need the Python setup above.

**You do not have to rebuild the KG to use it, but the one in the repository is a snapshot:** its
weather is that of 6 Dec 2026, with the observations of the 7 days before (29 Nov – 5 Dec) and the
forecasts for 6 – 11 Dec. It is the KG the report describes, and steps 1–4 below are all it takes
to query it. **To actually plan a hike, rebuild the KG** for the current days (see "Rebuilding
everything" below), so that the forecasts and the recent weather are those of your hike.

**1. Start GraphDB** (once; Docker Desktop must be running). In a terminal, from any folder:
```
docker run -d --name graphdb --restart unless-stopped -p 7200:7200 -v graphdb-home:/opt/graphdb/home ontotext/graphdb:10.8.14
```
The first time this downloads GraphDB. It then starts by itself whenever Docker Desktop runs
(`docker stop graphdb` / `docker start graphdb` to stop and start it by hand). After about 30
seconds the GraphDB Workbench is at http://localhost:7200.

**2. Load the KG** (once, and again after every rebuild of the KG). From the repository root, with
the environment activated:
```
python "Phase 4 - Entity Definition/load_graphdb.py"
```
This creates the repository `trentino-hikes-kg` and loads the teleology and the KG (about a minute).
In the Workbench, choose `trentino-hikes-kg` at the top right.

**3. Ask the competency questions.** Open **SPARQL** in the Workbench, paste a query from
`Evaluation/queries/` and click **Run**; the answer is shown as a table (the saved answers are in
`Evaluation/results/`). The parameters of each question are in the `VALUES` line near the top of
the query:

| Query | Question | What you can change |
|---|---|---|
| `cq01.rq`, `cq02.rq` | Which trails suit a beginner (not steep) / an experienced hiker? | – (the list gives each trail's IRI, e.g. `…entity#trail_relation_7193841`, for the other queries) |
| `cq03.rq` | Which suitable trails start near me or pass near a place? | position, radius in km, name of the place |
| `cq04.rq` | Can I take a lift up and hike mostly downhill? | – |
| `cq05.rq`–`cq09.rq` | Duration and ascent, places to eat, car parks and the way back, public transport, equipment | the trail: replace `trail_relation_7643155` (SAT 621) by the number of another trail; in `cq08.rq` also the town |
| `cq10.rq`, `cq11.rq` | What to wear given the forecast; recent heavy rain or snow, and what to bring | the trail and the day (forecasts 6–11 Dec 2026) |
| `cq12.rq` | All of it together: suitable trails with parking, way back, lunch, forecast, warnings, equipment | the day, the shortest duration in minutes |
| `trail_map.rq` | Where is this trail? Links to see it on a map and to navigate to its start | the trail |
| `conditions_example.rq` | Which hiking conditions hold on two hand-set days (not real data)? | the weather values of the days |

The queries that list trails (CQ1–CQ4, CQ12) give for each trail a link to its route on a hiking
map (`map`) and a Google Maps link to its start (`start_on_map`; for CQ4 the lift, `lift_on_map`):
pick a trail and open its links to see the route and to navigate to its start. `trail_map.rq` gives
the links for one trail, with its end, car parks and stops.
`Evaluation/queries/README.md` explains how each query works and its limitations.

**4. Explore the graph.** **Explore → Visual graph** shows an entity and its links; double-click a
node to expand it. To search entities by name (e.g. "SAT 621"), switch on name search once for each GraphDB
repository (with the repository chosen at the top right): **Setup → Autocomplete** → turn the index on → **Add label** with the label IRI
`http://knowdive.disi.unitn.it/etype#has_name` (no language) → wait until the index is ready.
Without it, search by IRI, e.g. `http://knowdive.disi.unitn.it/entity#trail_relation_7643155`,
or click an IRI in a query result to open the entity.

## Rebuilding everything

The KG in the repository has the weather of 6 Dec 2026 (see "Using the KG" above). To plan a real
hike, rebuild it: a rebuild downloads the data of today, so the KG has the observations of the
last 7 days and the forecasts for today and the next 5 days.
`run_pipeline.py` runs all the scripts of all phases in order, from the download of the sources to
the KG, the metrics and the metadata (from the repository root, with the environment activated):

| I want to | Run |
|---|---|
| see the steps without running anything | `python run_pipeline.py --list` |
| **rebuild everything, ready to query, with no questions** (start GraphDB first, see "Using the KG") | `python run_pipeline.py --auto` |
| the same, keeping the KG of the report in GraphDB next to the new one | `python run_pipeline.py --auto --repository <name>` |
| rebuild the KG only (load it into GraphDB later with `load_graphdb.py`) | `python run_pipeline.py` |
| go on after a step that failed | `python run_pipeline.py --from <step>` (e.g. `--from clean`) |

With `--auto` the pipeline can run unattended (a full run took about 40 minutes on a laptop): it first checks that GraphDB
is running, and when it ends without an error the new KG is loaded and ready; it then prints the
repository to choose in the Workbench. Set the day of your hike in the queries (below).

Options, combinable with the commands above:
- `--auto`: everything needed to query, with no questions (`--yes` and `--graphdb`).
- `--repository <name>`: load the new KG into this GraphDB repository instead of
  `trentino-hikes-kg`, the KG of the report, which the rebuild would otherwise replace.
- `--yes`: do not ask before starting (the pipeline asks because a rebuild replaces the files of
  the repository, see below). It adds no steps.
- `--graphdb`: also load the new KG into GraphDB and run the queries (GraphDB must be running).
- `--reasoner`: also check the KG for logical contradictions with the HermiT reasoner (Java, a
  few minutes). A check for developers; not needed to query the KG.
- `--force-osm`: also download the OpenStreetMap data again (otherwise the files already in
  `raw/` are reused; the weather, forecasts and public transport are always downloaded again).

| Step | Scripts | Needs |
|---|---|---|
| `download` | Phase 1 `download_data.py`, `profile_data.py` | internet, ~10–20 min |
| `clean` | the ten Phase 2 cleaning scripts | the downloads in `raw/` |
| `link` | the three Phase 3 linking scripts | internet once (municipality boundaries) |
| `build` | Phase 4 `make_link_models.py`, `build_kg.py` | Karma (Phase 4 README, "Install Karma"); `--skip-karma` only merges and checks `kg/` |
| `reasoner` | Phase 4 `check_reasoner.py` | `--reasoner`; Java |
| `graphdb`, `queries` | Phase 4 `load_graphdb.py`, `Evaluation/run_queries.py` | `--graphdb`; GraphDB running |
| `metrics`, `metadata` | `Evaluation/compute_metrics.py`, `Metadata/build_metadata.py` | – |

The pipeline stops at the first script that fails and says how to go on (`--from <step>`).

Good to know:
- **Only the current days.** Weather observations and forecasts exist only for the days around
  the download: a download today covers the hikes of the next five days, not a chosen past date.
- **Set the day of the hike in the queries.** It is in the `VALUES` line at the top of `cq10.rq`,
  `cq11.rq` and `cq12.rq`: change it to a day the new forecasts cover.
- **A rebuild replaces the snapshot of the report.** It overwrites the committed data and KG of
  6 Dec 2026 that the report describes. Rebuild in a separate clone of the repository, or do not
  commit the result (`git checkout -- .` restores the committed files). To keep the KG of the
  report in GraphDB too, use `--repository <name>`.

## Building the report

The report in `Documentation/report/` must be compiled with **XeLaTeX** (the `latexmkrc` file sets this).
On Overleaf: Menu → Compiler → XeLaTeX.

## Team

- Kristine Paegle ([@kristine-p](https://github.com/kristine-p))
- Ayush Kumar Singh ([@thisisayushs](https://github.com/thisisayushs))
