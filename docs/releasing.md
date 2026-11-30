# Releasing

Each package has its own version and release lifecycle. The repository root is not a distributable package.

For an authorized package release:

1. Build only the selected active package into a clean, package-specific directory, for example `uv build --package pathedit --no-sources --out-dir dist/pathedit`.
2. Inspect wheel and sdist metadata and contents. Install them in isolated environments and verify the package command.
3. Verify the version is unused and confirm repository ownership and any trusted-publisher configuration.
4. Create a package-scoped tag only as part of an approved release plan (for example, `pathedit/vX.Y.Z`).
5. Publish only the validated artifacts and only with explicit authorization.

Never publish a wildcard from a shared or stale artifact directory. Normal CI builds artifacts but does not publish them. The GitHub repository rename may require external publisher settings to be updated; this repository cannot confirm that state.
