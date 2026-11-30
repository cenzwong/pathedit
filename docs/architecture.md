# Architecture

The repository is a workspace for independent distributions. The root coordinates development tools and documentation; it is not installable. Each active package declares its runtime metadata and build configuration and can be built or installed on its own.

```mermaid
flowchart TD
  U[User] --> S[The Edit Series]
  S --> P[PathEdit — active]
  S --> E[EnvEdit — planned]
  S --> F[Other documented ideas]
  P --> N[Native shell configuration]
  E -. future .-> N
```

The uv workspace explicitly includes only `packages/pathedit`. Planned directories have no `pyproject.toml`, source, or executable. Shared tooling does not create a shared runtime framework: each utility remains independently installable and versioned.

See [design principles](design-principles.md) and [package lifecycle](package-lifecycle.md).
