# ADR-0001: Use Native Project Management

**Status:** Accepted

## Context

The repository is hosted on GitHub. A file-based task board would duplicate issue and project state, create merge conflicts, and require custom task lifecycle and archival maintenance. The repository currently has no legacy task board to preserve.

## Decision

Use GitHub Issues as work orders and an appropriate native GitHub Project as the execution queue. Discover the project from the repository owner with the official `gh` CLI and inspect its fields and workflow before changing issue state. Keep product knowledge in repository documentation, implementation history in Git, and task state in GitHub.

For `cenzwong/the-edit-series`, the authoritative project is [The Edit Series development](https://github.com/users/cenzwong/projects/2), project number `2`, linked to the repository. It is private and has an `Execution board` view grouped by the native Status field (`Todo`, `In Progress`, and `Done`). Only refined, actionable issues belong on the project; README-only plans remain product direction.

Do not maintain a parallel local task board or create a second project when an appropriate project already exists. If the project cannot be discovered or its state cannot be updated, report the access blocker and leave execution state unchanged.

## Consequences

- Agents need authenticated GitHub access to select and coordinate work.
- A repository clone alone does not contain the full execution history.
- Closed issues and linked pull requests preserve work outcomes; durable architectural knowledge remains in the repository.
- Issue assignment is not an atomic lock, so concurrent work still requires explicit coordination.
