# Semantic Hub

[![Tests](https://github.com/nesichc87/Semantic-Hub/actions/workflows/tests.yml/badge.svg)](https://github.com/nesichc87/Semantic-Hub/actions/workflows/tests.yml)

Prototype implementation of the **Semantic Hub** concept described in:

> **[The Semantic Hub – Unifying Fragmented Semantic Dictionaries for Industry 4.0 and AAS](https://wwwlehre.dhbw-stuttgart.de/~rentschler/Publications/ETFA2026__The_Semantic_Hub_extended.pdf)**  
> Markus Rentschler et al.
>

<img width="1491" height="669" alt="image" src="https://github.com/user-attachments/assets/cc3e382a-f274-4ac4-bd37-4bc9de84b12d" />

This repository implements the **Retrieval Service** of the Semantic Hub concept (resolver, REST API, source catalog, web frontend and demo page). The Semantic Wikibase and the IDTA Semantic Repository described in the paper are not part of it. The project was started as a private, open project and is not part of a funded project.

The goal is an open and extensible service that resolves semantic identifiers from different semantic dictionaries through one API, keeps their provenance, and also returns them in an IEC 61360-oriented form as used by Concept Descriptions in the **Asset Administration Shell (AAS)**.

🚧 Early development / work in progress

---

## What it does

- **Resolve** a semantic identifier exactly (case-sensitive, nothing is guessed), e.g. `GET /api/resolve/kbl:Component`; properties can be resolved like concepts, e.g. `kbl:Component:Part_number`
- **Suggest** matching identifiers for a search term across all sources, ranked across sources (exact, prefix, substring), ignoring case, spaces, underscores and hyphens
- **Two output formats**: `original` (source-oriented) and `iec61360` (IEC 61360-oriented; not a complete or conformant implementation), both with the equivalents of a term and, for units, their symbol, quantity kind and classification code where the source states them clearly
- **Common internal model** between the sources and the output formats, so a new source reuses the existing formatters and API
- **Sources as configuration**: generic source types for RDF (Turtle, JSON-LD, RDF/XML), XML Schema and tables (xlsx, csv); a new source needs no source-specific code
- **Source catalog**: users propose sources (if an admin allows it), admins approve, reject, reload, disable or delete them; a preview checks a location before it is added; shipped seed sources are activated by an admin
- **Sources from a JSON-LD context**: a context such as the one of the UN Transparency Protocol (UNTP) is analysed into the vocabularies it refers to; each one opens in the preview and can be added as a source
- **Overlap report** (filterable by source in the frontend): confirmed pairs from equivalences between sources (e.g. QUDT units linked to the SI Reference Point), external references per namespace and candidates with the same name; adding a source with the same location twice needs an explicit confirmation
- **Web frontend** (React, German and English): search and resolution, sources, adding sources, seed sources, overlaps and settings
- **User accounts and login**: local accounts; administration pages are only available to admins
- **Demo page** under `/ui/` (no external dependencies, German and English) and **Swagger UI** under `/docs`, both usable offline
- **Robust**: a source that cannot be loaded does not break the others (suggestions skip it, resolution returns 503)

## Sources

| Source | Based on | Status |
|---|---|---|
| KBL | KBL XSD v2.5 SR-1 | seed source (generic XSD type), limited scope |
| VEC | VEC 2.2.0 OWL ontology | seed source (generic RDF type), limited scope |
| QUDT | QUDT unit vocabulary (units only) | seed source (generic RDF type), limited scope |
| DPPO | Digital Product Passport Ontology 0.1 | seed source (generic RDF type), limited scope |
| SI | SI Reference Point 1.0.0 (units only) | seed source (generic RDF type), limited scope |
| ECLASS | ECLASS 16.0 Asset | under evaluation |

Supported constructs, identifier schemes, limitations and licenses of the source data: [docs/sources.md](docs/sources.md). No source data is included in this repository.

## Quickstart

Requires Python 3.13. To run it in Docker instead, see [Deployment](docs/development.md#deployment).

```
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Then open the demo page at `http://127.0.0.1:8000/ui/` or the Swagger UI at `http://127.0.0.1:8000/docs`.

```
GET /api/resolve/vec:PartVersion?format=iec61360
GET /api/suggest?query=metre
```

Run the tests (they also run on every push via GitHub Actions):

```
python -m pytest
```

No source is active after the first start: an admin activates the shipped seed sources (QUDT, DPPO, VEC, KBL, SI) on the page "Seed sources" of the web application, or, for an installation without the frontend, they are listed in `SEMANTIC_HUB_SEED_SOURCES` before the first start (see [docs/development.md](docs/development.md#source-catalog-database)). Active sources load their data from the internet once and then from a file cache, so later starts also work offline (see [docs/development.md](docs/development.md#running-the-demo-offline)).

## Documentation

- [Architecture](docs/architecture.md) – layers, request flow, source interface, registry, resolver, formatters, user accounts and login, project structure
- [Semantic sources](docs/sources.md) – KBL, VEC, QUDT, DPPO, SI, ECLASS: scope and limitations
- [REST API](docs/api.md) – endpoints, responses and error codes
- [Development](docs/development.md) – setup, tests, user accounts, frontend, demo script, deployment with Docker
- [Architecture decisions](docs/adr/README.md) – reasons for the main design decisions and the alternatives considered

## Planned

- A notice on the page "Seed sources" when a new release ships a changed configuration of an active seed source, with an update in one step (until then: disable, delete and activate it again)
- QUDT quantity kinds as terms of their own and further unit values (e.g. conversion multiplier)
- DPPO properties whose domain is a union of classes (`owl:unionOf`) in the properties of these classes; they can already be resolved on their own
- ECLASS, once integration approach and licensing are clarified
- Review and extension of the IEC 61360-oriented output, using further sources
- AAS-compatible semantic information

## Reference

Rentschler, M. et al.: *The Semantic Hub – Unifying Fragmented Semantic Dictionaries for Industry 4.0 and AAS.* ETFA 2026.
[Extended version (PDF)](https://wwwlehre.dhbw-stuttgart.de/~rentschler/Publications/ETFA2026__The_Semantic_Hub_extended.pdf)

The paper proposes an open infrastructure for integrating heterogeneous semantic resources and describes a Retrieval Service consisting of components including a Registry, Resolver and Formatter. This repository implements the Retrieval Service and uses these concepts as the architectural basis. The internal semantic model between the sources and the formatters is an addition of this implementation.

## License

Licensed under the [Apache License 2.0](LICENSE). The local copy of Swagger UI in `app/static/swagger/` is also licensed under the Apache License 2.0 (see the `LICENSE` file there). The web application bundles KaTeX (MIT License) to show formulas.
