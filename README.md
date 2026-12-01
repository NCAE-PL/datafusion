# DataFusion

[![CI](https://github.com/NCAE-PL/datafusion/actions/workflows/ci.yml/badge.svg)](https://github.com/NCAE-PL/datafusion/actions/workflows/ci.yml)
[![Docs](https://img.shields.io/badge/docs-published-blue)](https://ncae-pl.github.io/datafusion/)
[![Python 3.12](https://img.shields.io/badge/python-3.12-blue)](https://www.python.org/downloads/)
[![PostGIS](https://img.shields.io/badge/PostGIS-enabled-green)](https://postgis.net/)

> A Python data-integration platform for Polish geospatial datasets — buildings, heating sources and solar potential — supporting climate analysis and energy-transition planning.

## ✨ Highlights

- 🏢 **BDOT10k** building import, 🗺️ **PRG** boundaries & addresses, 🔥 **CEEB** heating devices, 🔌 **KIUT** utility networks, ☀️ **PVGIS** solar potential
- 🔀 CEEB × BDOT merge, 📊 sampling-based estimation, 📑 Excel reports
- 🖥️ Qt GUI plus a CLI runner per pipeline step, 🐳 fully containerized with PostGIS

## 🚀 Quick start

With Docker and Compose installed and running, from the project root:

1. Follow [Preparation](docs/user-guide/preparation.md) to create `.env`, set the TERC code, and provide CEEB files.
2. Run:

   ```bash
   make docker-start
   ```

The pipeline pauses for a manual inventory handoff. See the [full pipeline guide](docs/user-guide/pipeline.md) for outputs, resuming and alternative commands. Prefer a window over a terminal? See the [GUI guide](docs/user-guide/gui.md). On Windows without WSL, see [Troubleshooting and Windows](docs/user-guide/troubleshooting.md). On CIS/NCBJ infrastructure, see the [CIS / NCBJ notes](docs/cis_gov.md).

## 🔄 Pipeline

```mermaid
flowchart LR
    A[bdot · borders · kiut · ceeb · prg] --> B[merge CEEB + heat structure]
    B --> C[postprocessing]
    C --> D[aggregates]
    A -.-> E[pvgis → pvgis_merger]
```

Run everything with `run`, or each step individually (`bdot`, `borders`, `kiut`, `ceeb`, `prg`, `pvgis`, `merge`, `postprocessing`, `report`) — see [Runner commands](docs/reference/runners.md).

## 📚 Documentation

| Guide | Contents |
|-------|----------|
| [User guide](docs/index.md) | [preparation](docs/user-guide/preparation.md), [pipeline](docs/user-guide/pipeline.md), [GUI](docs/user-guide/gui.md), [troubleshooting](docs/user-guide/troubleshooting.md) |
| [Reference](docs/reference/configuration.md) | [configuration](docs/reference/configuration.md), [datasets](docs/reference/datasets.md), [runners](docs/reference/runners.md), [mock data](docs/reference/mock-data.md) |
| [Developer guide](docs/developer/setup.md) | [setup](docs/developer/setup.md), [architecture](docs/developer/architecture.md), [database](docs/developer/database.md), [testing](docs/developer/testing.md) |

Run `make help` from the project root to list available Make targets.

## 🛠️ Tech stack

Python 3.12 · PostgreSQL + PostGIS · SQLAlchemy · GeoPandas/GDAL · Pydantic · Qt (PySide6) · Docker

## License

This project is licensed under the [MIT License](LICENSE). See [Contributing](CONTRIBUTING.md)
for development guidance and [Security](SECURITY.md) to report vulnerabilities.
