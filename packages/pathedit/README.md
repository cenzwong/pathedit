# PathEdit

**Your PATH, under your control.**

PathEdit is a lightweight terminal PATH editor for macOS and Linux. Inspect, add, remove, reorder, and deduplicate entries interactively, without maintaining a separate configuration file.
<img width="1173" height="652" alt="image" src="https://github.com/user-attachments/assets/886da454-a139-4ca0-b13f-bd0ca9b04227" />

[View the recorded TUI demo](docs/demo.cast) (captured from the working application).

## Install

```bash
uv tool install pathedit
```

Or use `pipx install pathedit`. PathEdit requires Python 3.11+ and has no runtime dependencies.

## First run

Run `pathedit`. On first use it offers to add a small, managed function to your Bash or Zsh startup file. Review the proposed block before accepting, then open a new terminal or source that file. The function is needed because a child process cannot modify its parent shell's environment.

The editor changes the current shell session when you save. It does not persist PATH unless you choose **P** and confirm the exact configuration change. A persistent PATH snapshot can interact with mise, uv, virtual environments, Conda, and other runtime managers.

## Keys

| Key | Action |
| --- | --- |
| ↑ / ↓ | Select entry |
| A / E / D | Add / edit / delete |
| K / J | Move selected entry up / down |
| U | Remove exact duplicates, keeping the first |
| X | Remove missing directories after confirmation |
| / / C | Search / clear search |
| Z / Y | Undo / redo |
| S | Save for this shell session |
| P | Save persistently after preview and confirmation |
| Q / Esc | Cancel |
| ? | Show key help |

Entry status is shown as text: `OK`, `MISSING`, `DUPLICATE`, `INVALID`, `RELATIVE`, `EMPTY`, or heuristic `DYNAMIC?`.

## CLI

```text
pathedit list [--json]
pathedit check [--json]
pathedit add DIR [--prepend]
pathedit remove DIR
pathedit dedupe
pathedit clean
pathedit init [--shell bash|zsh] [--rc-file FILE]
pathedit uninstall [--shell bash|zsh] [--rc-file FILE]
```

The shell function applies mutating commands to the current shell. Without integration, those commands explain why they cannot update the parent shell. `list` and `check` are read-only.

## Uninstall

Run `pathedit uninstall` to preview and remove the integration block, then `uv tool uninstall pathedit`. Persistent PATH settings are managed separately and require a separate confirmation to remove.

## Compatibility and safety

- Bash and Zsh on macOS and Linux.
- No telemetry, network calls during PATH editing, daemon, or runtime dependencies.
- Does not use `eval`, normalize existing paths, or remove missing entries without confirmation.
- Empty and relative entries are identified; essential system paths and an empty PATH receive a confirmation before applying.
- `--emit-path` is an internal shell transport option. Its stdout contains only the raw PATH; terminal interaction uses the controlling terminal.

Windows, Fish, and source-aware persistent edits are outside the initial release.

## Development

```bash
uv sync --all-packages --group dev
uv run --all-packages pytest
uv run ruff check .
uv build --package pathedit --no-sources --out-dir dist/pathedit
```

Run these from the repository root. Mise is optional; `mise run setup`, `mise run test`, `mise run lint`, and `mise run build` provide shortcuts. See the [package contribution notes](CONTRIBUTING.md), [architecture](docs/architecture.md), and [shell integration](docs/shell-integration.md).
