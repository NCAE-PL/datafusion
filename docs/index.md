# DataFusion

DataFusion integrates Polish geospatial and complementary datasets to support analysis of buildings, heating sources and solar potential. It provides command-line runners and a GUI backed by PostgreSQL and PostGIS.

## Which guide do you need?

- **User guide** — prepare your data once, then run the whole thing. Start with [preparation](user-guide/preparation.md), then choose the [full pipeline](user-guide/pipeline.md) (`make docker-run`) or the [GUI workflow](user-guide/gui.md) (`make docker-gui`). [Troubleshooting and Windows](user-guide/troubleshooting.md) covers reruns and the Windows-without-WSL alternative.
- **Reference** — look things up: [configuration](reference/configuration.md), [datasets](reference/datasets.md), [individual runner commands](reference/runners.md), and an optional [mock-data walkthrough](reference/mock-data.md) for testing without real data.
- **Developer guide** — work on the code: [local setup](developer/setup.md), [architecture](developer/architecture.md), [adding a runner](developer/adding-runners.md), [database and migrations](developer/database.md), and [testing and contributing](developer/testing.md).
- **Design rationale** — why the pipeline works this way: [stage-by-stage reasoning](reference/design-rationale.md) behind KIUT, BDOT10k, CEEB, integration, sampling, and estimation.

DataFusion was originally built for zefir / zefir-lib and local-government analyses, so many processing choices favor that optimization use case. The [design rationale](reference/design-rationale.md) explains those trade-offs.