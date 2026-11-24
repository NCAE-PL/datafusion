# Adding a runner

See the [Runner API reference](../api/runner.md) for the shared contract and constructor, and the [Reader API reference](../api/reader.md) for the extraction and transformation layer.

1. Inspect a comparable runner and reader in `src/datafusion/runners/` and `src/datafusion/readers/`; implement the extraction or transformation and its tests. The concrete reader pages in the [Reader API reference](../api/reader.md) show the existing implementations. Use `Runner` (see [Architecture](architecture.md)) where the shared abstraction fits, rather than assuming every command uses it.
2. Add and validate any source configuration in `src/datafusion/configs/`, register its section in the aggregate `Config` and add the corresponding included YAML. Consider whether global values must be injected and whether the `Runner` config union needs updating.
3. Add or update database models where persistent data is needed and create and review an Alembic migration. Not every runner requires a new table. See [Database and migrations](database.md).
4. Register the command in `[project.scripts]` in `pyproject.toml` and expose appropriate configuration options. Update operator documentation ([runner commands](../reference/runners.md), [datasets](../reference/datasets.md)) and tests, then verify its `--help` and behavior with representative inputs.
