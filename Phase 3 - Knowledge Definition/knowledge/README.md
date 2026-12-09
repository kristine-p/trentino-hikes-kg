# Knowledge layer (Phase 3)

Alignment of our vocabulary to the reference ontologies, and the scripts that build the
knowledge teleontology and the teleology from it.

| File | Kind | Content |
|---|---|---|
| `alignment_table.csv` | hand-edited input | parent, relation, domain, range and functional flag of every term |
| `reference_entities.csv` | hand-edited input | the classes and properties of the reference ontologies that the table uses |
| `build_knowledge_teleontology.py` | script | builds the OWL file below |
| `trentino_hikes_kg_knowledge_teleontology.owl` | generated | the knowledge teleontology (open in Protégé) |
| `build_teleology.py` | script | builds the teleology below |
| `trentino_hikes_kg_teleology.owl` | generated | the teleology: flat schema of our 17 etypes, onto which the data is mapped (Phase 4) |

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

## reference_entities.csv

The reference ontologies are not imported (they are large, and KTLO-KG.owl is course material
that we do not publish). Instead, the OWL file declares the reference classes and properties
that the alignment table uses, with their original IRIs. This file lists them: `iri` (prefixed),
`kind` (`class`, `object_property`, `data_property`), `parent` (for KTLO classes: the KTLO parent,
so the chain up to `openstreetmap_place` is in our file and a domain on a KTLO class covers our
etypes below it), `label` and `comment` as in the reference ontology (empty where it has none;
the SOSA comment is a paraphrase of the W3C definition).

## build_knowledge_teleontology.py

```
python "Phase 3 - Knowledge Definition/knowledge/build_knowledge_teleontology.py" [version]
```

Input: `alignment_table.csv`, `reference_entities.csv`, and `terms.csv` +
`language_resource_table.csv` of Phase 2 (labels, glosses, concept IDs, units, which etypes
use each term). Output: `trentino_hikes_kg_knowledge_teleontology.owl` next to the script, in
RDF/XML, sorted, with LF line endings (a rebuild gives a clean diff). The optional `version`
(default: today) goes into `owl:versionInfo`. Ontology IRI
`http://knowdive.disi.unitn.it/etype/knowledge-teleontology`; the entities keep the IRIs of the
language teleontology (`http://knowdive.disi.unitn.it/etype#…`).

How the table becomes OWL:

| Table | OWL |
|---|---|
| etype with parent | `rdfs:subClassOf` the parent (own etypes: `owl:Thing`) |
| relation `subPropertyOf` | `rdfs:subPropertyOf` the parent property |
| relation `annotation` | `skos:closeMatch` the reference property (same or related meaning, no inference) |
| domain `A\|B` | `rdfs:domain` = union of the classes |
| functional `yes` | `owl:FunctionalProperty` |
| reason | annotation `thkg:knowledge_note` |

The annotations of the language teleontology are kept (label, gloss + concept ID, concept ID,
alignment status, broader concept, note, unit).

The script stops with a message if the inputs disagree: a term missing from the table or the
Language Resource Table, a different kind or range than in Phase 2, a union domain that does not
list exactly the etypes using the property, a KTLO-class domain that is not a parent of all of
them, or a prefixed IRI missing from `reference_entities.csv`.

**Optional check against the reference files.** Put any of `KTLO-KG.owl` (course Drive folder,
link above; check the MD5), `Geospatial2017.owl` and `GTFSOWL2017Nov.owl` (GitHub, links above)
into `knowledge/reference/`, which is git-ignored. The script then checks that every entity of
`reference_entities.csv` exists in that file with the same kind and, for classes, the same
parent. This needs `rdflib` (in `requirements.txt`); without the files the check is skipped.

## build_teleology.py

```
python "Phase 3 - Knowledge Definition/knowledge/build_teleology.py" [version]
```

Input: `alignment_table.csv` and `terms.csv` + `language_resource_table.csv` of Phase 2.
Output: `trentino_hikes_kg_teleology.owl` next to the script (RDF/XML, sorted, LF; ontology IRI
`http://knowdive.disi.unitn.it/etype/teleology`, same entity IRIs as the other two files).

The teleology is the knowledge teleontology without the reference ontologies: only our 17 etypes,
all directly under `owl:Thing`; no KTLO or other reference classes and no parent properties. The
domain of each property is the etype that uses it, or the union of the etypes that use it (from
the Language Resource Table), so `ktlo:openstreetmap_place` is replaced by the etypes below it.
Ranges, `owl:FunctionalProperty` and the annotations of the language teleontology are as in the
knowledge teleontology. The script stops with a message if the alignment table and the Phase 2
files disagree (terms, kind, range).
