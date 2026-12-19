# Evaluation

The evaluation of the KG (iTelos Phase 5): the SPARQL queries of the competency questions and the
metrics of the knowledge and data layers.

| Path | What it is |
|---|---|
| `queries/`, `results/`, `run_queries.py` | SPARQL queries of the CQs, their results and the script that runs them in GraphDB: see `queries/README.md` |
| `compute_metrics.py` | Computes all the metrics below from the files of the repository |
| `source_fields.csv` | The fields of the raw source datasets and what each one became in the KG (input of the purpose coverage, edited by hand) |
| `metrics/` | The results of `compute_metrics.py` (CSV) |

## compute_metrics.py

```
python Evaluation/compute_metrics.py
```

Run from the repository root (needs `rdflib` and `openpyxl`, both in `requirements.txt`; about
10 seconds). It reads only files of the repository, so every number is computed, none is typed in:

| Input | Used for |
|---|---|
| `Phase 1 - Purpose Definition/PFsheet.xlsx`, sheet `Properties` | what the CQs need: 17 etypes, their properties and relationships |
| `Evaluation/source_fields.csv` | what the raw source datasets give |
| `Phase 2 - Language Definition/language/language_resource_table.csv` | which terms are aligned to the UKC or a reference vocabulary (`status` UKC or external) |
| `Phase 3 - Knowledge Definition/knowledge/trentino_hikes_kg_teleology.owl` | etypes, properties and their domains |
| `Phase 4 - Entity Definition/kg/trentino_hikes_kg.ttl` | entities, values and links |

Output in `metrics/`:

| File | Content |
|---|---|
| `kg_statistics.csv` | entities, object and data properties of each etype |
| `object_property_links.csv` | number of links of each object property |
| `coverage.csv` | the coverage metrics: numerator, denominator, coverage |
| `purpose_coverage_details.csv` | each property the CQs need, and the source fields that give it (or none) |
| `knowledge_coverage_missing.csv` | the knowledge atoms not in the teleology (empty if all are) |
| `connectivity_matrix.csv` | cell (X, Y): links from etype X to etype Y; diagonal (X, X): data values of X |
| `connectivity.csv` | entity and property connectivity and sparsity of each etype and of the KG |

### Metrics

**Purpose coverage** (CQs vs dataset, dataset vs CQs). The CQ side is the `Properties` sheet of
the PFsheet: its etypes and (etype, property) pairs. The dataset side is the raw downloads of
Phase 1, as listed in `source_fields.csv`: one row per field of each record type of each source,
with the etype the record type became (`record_etype`) and the use of the field:
`property` (gives the property `etype`.`property` of the KG), `filter` (only selects records),
`link input` (only used to compute links, e.g. municipality boundaries) or `unused`. A record type
with no fields listed counts as a record type only.

- CQs vs dataset, etypes = CQ etypes that some source record type becomes / CQ etypes.
- dataset vs CQs, etypes = source record types used for the KG / source record types.
- CQs vs dataset, properties = CQ (etype, property) pairs given by some source field / CQ pairs.
- dataset vs CQs, properties = source fields used (not `unused`) / source fields.

The fields are those profiled in `profile_report.md` and those read by the cleaning scripts of
Phase 2; OpenStreetMap has an open set of tags, of which only these are counted, and for
`trips.txt` and `stop_times.txt` (not profiled) the fields required by GTFS are listed.

**Language coverage** = terms with `status` UKC or external / terms, for etypes, object properties
and data properties.

**Knowledge coverage** = knowledge atoms (PFsheet etypes and (etype, property) pairs) that are in
the teleology / knowledge atoms; a property is in the teleology for an etype if the etype is in its
domain.

**Connectivity and sparsity.** For each etype X: `OP` and `DP` = object and data properties with X
in their domain; `links` = object property values of the entities of X (row X of the matrix without
the diagonal); `data values` = data property values of X (the diagonal).
- Course formulas: EC(X) = links / OP(X), PC(X) = data values / DP(X); EC(KG) and PC(KG) = their
  sums. These are counts that grow with the number of entities.
- Ratios: EC ratio = (entity, object property) pairs with at least one value / (entities × OP);
  PC ratio = the same for data properties; for the KG, the sums of the numerators over the sums of
  the denominators. Sparsity = 1 − PC ratio (share of empty attribute cells).
- Etypes without object properties (only targets of links) have no EC.
