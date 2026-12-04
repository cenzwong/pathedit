# Agent Operating Instructions

## Project Context

- Read [PROJECT.md](PROJECT.md), the relevant package README, and any package-level `AGENTS.md` before changing a package.
- Preserve native operating-system configuration semantics and unrelated user data.
- Keep planned and exploratory package directories documentation-only until implementation is explicitly scoped.

## Project Management

- Provider: GitHub.
- Repository: `cenzwong/the-edit-series`.
- Use GitHub Issues as work orders and [The Edit Series development](https://github.com/users/cenzwong/projects/2) (owner `cenzwong`, project number `2`) as the execution queue. The private project is linked to this repository and has an `Execution board` view grouped by native Status. Verify it with `gh project view 2 --owner cenzwong --format json`; inspect fields and items before acting.
- Do not create a parallel filesystem task board, mirror issue state locally, or create another project board when an appropriate one already exists.
- If project discovery or status updates fail because access is missing, stop project-state changes and report the required access. Do not silently fall back to local task files.
- The project uses the native `Status` options `Todo`, `In Progress`, and `Done`. Add only refined, actionable issues to the project; README-only package plans and speculative proposals are not executable work orders. A `Todo` item is eligible only after requirements, dependencies, blockers, and ownership are verified.
- Add an executable issue with `gh project item-add 2 --owner cenzwong --url ISSUE_URL`, then read back the project item before claiming it.
- Before starting, reread the issue, verify dependencies and ownership, assign the authorised worker, set the native project status to In Progress, and read back the result. Assignment is not an atomic lock; coordinate shared-account work explicitly.
- Record progress and blockers in the issue. If blocked, record the blocker and unblock action, move the project status to Todo, and clear ownership only when releasing the work. A Todo item with an unresolved blocker is not eligible. Use native issue relationships for dependencies where supported; otherwise include explicit issue references.

## Execution and Completion

1. Read the project context and relevant package instructions.
2. Discover the native project board and select eligible work.
3. Verify requirements, dependencies, ownership, and permissions.
4. Implement the smallest coherent change and preserve unrelated work.
5. Run the relevant verification and record actual outcomes.
6. Consolidate durable decisions and constraints in their authoritative documentation.
7. Review the diff, generated files, and documentation references.
8. Submit changes through the repository's authorised GitHub workflow.
9. Close the issue only after its acceptance criteria, mandatory checks, documentation, review, and delivery requirements are complete; then verify the project state.

If blocked, explain the missing information, dependency, permission, or capability in the issue and identify the action needed to unblock it. Do not invent requirements or report partially verified work as complete.

## Repository and Tooling

- Prefer existing components and native tools. Avoid unnecessary packages, services, abstractions, generated artifacts, and duplicated documentation.
- Python packages use Python 3.11+, `src` layout, and standard-library-first runtime dependencies. Keep active packages explicitly listed in the uv workspace.
- Use uv from the repository root for shared development tools and package-specific builds. Mise is optional.
- Test filesystem and shell changes with isolated temporary paths and shells.
- Respect branch protection, required review, and release policy. Do not push, merge, publish, deploy, create release tags, rewrite shared history, or change external publisher settings without established authorization.
- Never execute user-provided configuration values. Do not commit credentials, secrets, or generated caches.
