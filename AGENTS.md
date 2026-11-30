# The Edit Series development guidance

- Python 3.11+, standard-library-first runtime, independent `src`-layout packages.
- Keep active packages explicitly listed in the uv workspace; placeholders are documentation only.
- Preserve native configuration and unrelated user data; never execute user-provided values.
- Test filesystem and shell changes with isolated temporary paths and shells.
- Use uv from the repository root for shared development tools and package-specific builds.
- Read package-specific `AGENTS.md` before changing an active package.
- Do not publish packages, create release tags, or change external publisher settings without explicit authorization.
