# PathEdit development guidance

- Python 3.11+, `src` layout, standard-library runtime only.
- Keep PATH ordering and entry spelling intact. Deduplicate by exact string equality only.
- Never use `eval` or execute PATH entries. Validate values and preserve unrelated shell configuration.
- Keep TUI output on `/dev/tty`; stdout in `--emit-path` mode is reserved for the raw PATH.
- Bash and Zsh shell integration must be idempotent, reversible, and restricted to marked blocks.
- Test model and shell file operations with isolated temporary paths. Pseudo-terminal tests cover shell transport.
- Use uv from the repository root for shared dependencies and commands; mise is optional. Run `uv run --all-packages pytest packages/pathedit/tests`, `uv run ruff check .`, and `uv build --package pathedit --no-sources --out-dir dist/pathedit` before release changes.
- Do not publish packages or releases without explicit authorization.
