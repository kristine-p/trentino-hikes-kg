# Metadata

The metadata of the resources the project produced (iTelos Phase 5), in the form of the catalog
entries of Lecture 23: the KG project for the LiveData catalog, the language and knowledge
resources for the LiveKnowledge catalog, plus the data resources. It is ready for the course staff
to publish in those catalogs.

| File | What it is |
|---|---|
| `metadata.xlsx` | All the metadata, one sheet per kind of resource (below) |
| `project_metadata.csv` | KG project metadata (LiveData): title, description, resources, licence, category, maintainer, authors and emails, tags, publication date, size, credits |
| `language_metadata.csv` | Language metadata (LiveKnowledge, type Namespace): the language teleontology, with version, prefix, publisher, annotator, owner, licence, reused namespaces, language, domain, reference UKC version |
| `knowledge_metadata.csv` | Knowledge metadata (LiveKnowledge, type Schema): the knowledge teleontology and the teleology, one column each, with the `Dat…` fields of the lecture |
| `data_metadata.csv` | Data resources, one row each: the 7 source datasets, the cleaned tables (Phase 2), the linked tables (Phase 3) and the KG (Phase 4), with source, credit, licence, format, record count and fields |
| `authors.csv` | Names and university emails of the authors, read by the script |
| `build_metadata.py` | Writes the files above |

The CSV files are the same sheets as `metadata.xlsx`, so changes can be seen in a diff.

## Build

```
python Metadata/build_metadata.py [--date YYYY-MM-DD]
```

Run from the repository root (Windows: `python "Metadata\build_metadata.py"`). Needs `openpyxl`
and `rdflib` (both in `requirements.txt`). `--date` is the publication date of the project sheet
(default: today).

The script reads the values that change with the project from the files themselves, so the sheets
stay in step with them:

| Value | Read from |
|---|---|
| Title, description, version, counts of etypes and properties, reused namespaces | `owl:Ontology` header and declarations of the three OWL files |
| Triples, entities and etypes of the KG | `Phase 4 - Entity Definition/kg/trentino_hikes_kg.ttl` |
| Description of each cleaned table | `rdfs:comment` of its etype in the language teleontology |
| Records and fields of each table | the CSV files of `data/cleaned` (Phase 2) and `data/linked` (Phase 3) |
| Data snapshot dates | `raw/download_log.json` (Phase 1) |
| Authors and emails | `authors.csv` |

The fixed values (keywords, domain, publisher, licences, sources and credits) are constants at the
top of the script.

## Licences

| Resource | Licence |
|---|---|
| KG and data (cleaned and linked tables) | Open Database License (ODbL) 1.0, as required for data derived from OpenStreetMap |
| Language teleontology, knowledge teleontology, teleology | Creative Commons Attribution 4.0 (CC BY 4.0) |
| Code | Apache License 2.0 (`LICENSE`) |

The sources keep their own licences (ODbL, CC BY 4.0, Copernicus attribution), and their credits
are in the project and data sheets, as in the main README.
