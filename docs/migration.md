# Monorepo migration

Completed 2026-11-30 on the existing `cenzwong/the-edit-series` repository. The GitHub repository had already been renamed; the local `origin` URL already pointed to the new name. No tags or publishing workflow were present at the time of migration.

PathEdit moved from the repository root to `packages/pathedit`. Its import package, command name, version `0.1.0`, Python minimum (`>=3.11`), Hatchling backend, zero runtime dependencies, license, tests, shell integration, and user-facing behavior were preserved. The root is now a non-distributable uv workspace with PathEdit as its sole active member. Future ideas are README-only directories and are excluded from dependency resolution and builds.

Before migration, pytest collected 35 tests: 33 passed and 2 pseudo-terminal integration tests skipped in this environment. Ruff passed, and a `pathedit 0.1.0` wheel and sdist built successfully.

After migration, the same 35 tests collect (33 passed, 2 PTY-dependent tests skipped); Ruff lint and format checks pass; locked workspace sync succeeds; and independent wheel and sdist builds succeed. The wheel metadata retains the original distribution name, version, Python requirement, and empty runtime dependency list. Both artifacts were installed using isolated uv tool directories; `pathedit --help`, `list --json`, and `check --json` ran successfully. A committed local clone also installed successfully through the documented Git subdirectory URL and reported `pathedit 0.1.0`. The wheel and local Git subdirectory source were also installed with pipx in disposable `/tmp` environments. The sdist contains only the PathEdit package tree, README, and license. Zsh and remote CI execution were unavailable in this environment; the CI workflow now covers the matrix and isolated uv artifact smoke tests.

## Direct Git installation compatibility

The repository rename redirect does not preserve the former package-at-root layout. Direct Git users must install from `https://github.com/cenzwong/the-edit-series.git#subdirectory=packages/pathedit`, or pin a pre-migration revision. Existing PyPI installations and historical tags/releases remain unaffected. No root compatibility shim was added.
