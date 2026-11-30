# Design principles

- Native configuration remains the source of truth.
- Each tool is useful and installable on its own.
- Prefer the standard library and avoid runtime dependencies unless a real need justifies them.
- Preview persistent changes, require suitable confirmation, preserve unrelated content, and make managed changes reversible.
- Do not execute configuration values or introduce a daemon, database, or mandatory service.
- Keep the product catalog honest: a placeholder is not an installable or released project.
