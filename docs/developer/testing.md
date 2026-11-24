# Testing and contributing

Install the development environment with `make install-dev` after meeting the [local setup prerequisites](setup.md). It installs development dependencies and pre-commit hooks; with uv it syncs all extras. CI instead uses `uv sync --python 3.12 --extra dev`.

Tests live in `tests/unit/` and `tests/integration/`. Unit tests use fixtures and mock configuration; integration tests require PostgreSQL/PostGIS and appropriate database settings. CI starts a PostGIS service and applies Alembic migrations before running the suite. Do not point tests or migration commands at a database containing data you need to keep.

=== "uv"

    ```bash
    uv run --no-sync pytest tests/unit/
    uv run --no-sync pytest tests/unit/runners/test_gui_runner.py --collect-only -q
    make test
    make lint
    ```

=== "pip"

    ```bash
    source .venv/bin/activate
    pytest tests/unit/
    pytest tests/unit/runners/test_gui_runner.py --collect-only -q
    make test
    make lint
    ```

`make test` runs pytest with coverage; `make lint` checks Ruff lint and formatting. GUI tests can additionally require a usable Qt platform plugin; integration and external-service workflows need their services and test data. During this documentation pass the GUI test collection command succeeded; the complete test suite and live database tests were not run.

For a contribution, keep changes focused, add or update tests, run the relevant checks, and update documentation and migrations when behavior or schema changes. For Python changes follow the repository's `AGENTS.md` type-checking and formatting instructions as well. Review migrations before applying them; see [Database and migrations](database.md). Site configuration lives in `zensical.toml`. Build the site using `make docs-build` (strict build into `site/`) after installing the docs extra; `make docs` starts the local preview.

## Documentation publishing

The documentation workflow builds on pull requests and pushes to `dev`; only successful `dev`-branch push builds upload `site/` and deploy it. In repository **Settings → Pages**, select **GitHub Actions** as the source and allow the `github-pages` environment deployment if protection rules require approval. The deployment job needs Pages write and OIDC token permissions. Project sites are served under a repository-name path; site links are relative so the same build works at that base path. The deployment URL appears in the GitHub Actions environment after publication.

Repository Pages settings, environment approvals and the public deployment could not be verified from this local documentation pass.
