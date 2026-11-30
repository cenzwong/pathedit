# Contributing

PathEdit aims to remain a small, dependable Unix utility. Prefer the standard library and avoid introducing runtime dependencies or new configuration files.

## Setup

```bash
uv sync --group dev
```

Mise is optional and can install the Python and uv versions from `mise.toml`.

## Checks

```bash
uv run pytest
uv run ruff check .
uv build
```

Shell configuration tests must use temporary files. Never run integration tests against a contributor's real startup configuration. Pseudo-terminal tests should verify both Bash and Zsh where available.

## Design constraints

- Preserve PATH order, original spelling, relative entries, and empty components.
- Never use `eval`, silently normalize paths, or remove entries just because they are missing.
- Keep the model independent of curses and shell configuration.
- Keep captured stdout clean in `--emit-path` mode.
- Do not add P2 platform or feature support to the initial release.
