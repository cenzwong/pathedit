# Contributing

The Edit Series contains independent tools. Keep package runtime requirements and release artifacts independent, and add only active packages to the explicit uv workspace.

## Setup and checks

From the repository root, use Python 3.11+ and uv:

```bash
uv sync --locked --all-packages --group dev
uv run --locked --all-packages pytest
uv run --locked ruff check .
uv run --locked ruff format --check .
uv build --package pathedit --no-sources --out-dir dist/pathedit
```

Mise is optional. Its tasks wrap the same uv commands.

## Project rules

- Read the active package's `AGENTS.md` before changing it.
- Preserve native configuration formats and unrelated user content.
- Test file operations with isolated temporary paths and shell behavior in isolated shells.
- Keep placeholders documentation-only until a separate implementation is approved.
- Do not publish packages or create releases without explicit authorization.

See [architecture](docs/architecture.md), [package lifecycle](docs/package-lifecycle.md), and [release guidance](docs/releasing.md).
