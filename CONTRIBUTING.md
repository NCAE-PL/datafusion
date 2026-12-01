# Contributing

Thanks for your interest in improving DataFusion. Keep changes focused, and
open an issue first for large changes so the maintainers can discuss the
approach with you.

## Development setup

See the [developer setup guide](docs/developer/setup.md) for prerequisites and
environment setup. In brief:

```bash
make install-dev
```

## Before submitting a change

- Add or update tests for behavior changes.
- Update user or developer documentation when the change affects it.
- Review database migrations before applying or submitting them; see the
  [database and migrations guide](docs/developer/database.md).
- Run the relevant checks:

  ```bash
  make lint
  make test
  ```

Some tests require Docker services, external data, or a usable Qt platform.
See [testing and contributing](docs/developer/testing.md) for details.

## Pull requests

Describe the problem and solution, note any configuration or migration changes,
and include the checks you ran. Keep generated data, credentials, and local
environment files out of commits.
