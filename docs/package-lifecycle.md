# Package lifecycle

Projects move through documented states; only active packages with a `pyproject.toml` belong to the uv workspace.

1. **Exploratory / Planned:** README-only placeholder; no code, package metadata, command, or release.
2. **Active:** approved implementation with tests, independent package metadata, and standalone build/install checks.
3. **Released:** an authorized version is published with matching package documentation and release artifacts.

To activate a project, define its supported scope, verify distribution and command names, add package-specific metadata and tests, include it explicitly in workspace membership and CI, regenerate the root lockfile, and verify isolated artifacts. A release requires separate authorization. See [releasing](releasing.md).
