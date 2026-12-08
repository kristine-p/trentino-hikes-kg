# Knowledge layer (Phase 3)

Alignment of our vocabulary to the reference ontologies, and (next) the scripts that build the
knowledge teleontology and the teleology from it.

## alignment_table.csv

Hand-edited input (like `rules/*.csv` in Phase 2): one row per etype, object property and data
property of `Phase 2 - Language Definition/language/terms.csv` (17 + 19 + 55). Labels, glosses
and concept IDs are not repeated here; they stay in the Phase 2 files and are joined by `term`.

| Column | Content |
|---|---|
| `kind` | `etype`, `object_property` or `data_property` |
| `term` | IRI local name (`Trail`, `has_start_point`), the key to `terms.csv` and the Language Resource Table |
| `parent` | Prefixed IRI of the parent class or property (prefixes below); empty if free |
| `relation` | `subClassOf` / `subPropertyOf` (logical statement), `annotation` (documented match, no inference) or `free` (no parent) |
| `domain` | Properties only: one class, a union written `A\|B`, or a KTLO class (`ktlo:openstreetmap_place` for properties whose users all lie under it; the teleology replaces it with the etypes) |
| `range` | An etype (object properties) or an `xsd:` datatype (data properties) |
| `functional` | `yes`: at most one value per entity; `no`: several |
| `status` | `decided` or `open` |
| `reason` | Why this parent (or none), domain and functional |

Rules used: etypes are placed under a KTLO class where one fits, otherwise under a class of
another reference ontology, otherwise free. A property gets `subPropertyOf` only where the
parent's domain and datatype cannot cause wrong inferences or clash with our values;
a matching KTLO property that would (`name`, `osm_id`, coordinates) is recorded as `annotation`.

## Prefixes and reference ontologies

| Prefix | Namespace | Source |
|---|---|---|
| `ktlo:` | `http://www.semanticweb.org/lixiaoyue/ontologies/2023/2/untitled-ontology-26#` | Course Knowledge Teleontology `KTLO-KG.owl` (course Drive folder "KG Composable Fragments", https://drive.google.com/drive/folders/1P6mqXZVkrJTMq8YcwsG_p9DXrcBjyjpp, MD5 3876e7f737fa3c466aea5f14b8372a51; not committed) |
| `geospatial:` | `http://www.semanticweb.org/subhashis/ontologies/2015/8/untitled-ontology-2#` | KnowDive Geospatial ontology, https://github.com/subhashishhh/Geospatial-Ontology (`Geospatial2017.owl`) |
| `gtfs:` | `http://www.semanticweb.org/subhashis/ontologies/2016/4/untitled-ontology-156#` | KnowDive GTFS ontology, https://github.com/subhashishhh/GTFSOntology (`GTFSOWL2017Nov.owl`) |
| `sosa:` | `http://www.w3.org/ns/sosa/` | W3C SOSA (Sensor, Observation, Sample, and Actuator) |
