# EnvEdit

**Your environment, under your control.**

Status: **Implemented, unpublished.**

EnvEdit inspects and edits exported environment variables in the current Bash or Zsh shell on macOS and Linux. It changes only the invoking shell after an explicit save and confirmation.

## Use

EnvEdit is not published yet. From a checkout, prepare the workspace and install the shell function into the selected startup file:

```bash
uv sync --all-packages --group dev
uv run --package envedit-cli envedit init --shell bash
# or use --shell zsh
```

The installer shows the marked integration block and asks before changing the startup file. Start a new shell or source the file, then run `envedit` to open the editor.

The editor supports filtering names, adding variables, replacing values, unsetting variables, undo/redo, and explicit Save or Cancel. Enter inserts a newline while editing a value; F2 accepts the value. Save shows a name-only preview and asks before applying changes. Cancel leaves the current shell unchanged.

List variables without opening the editor:

```bash
envedit list
envedit list --json
```

Likely credentials are masked by default. Press `R` in the editor to reveal them on screen temporarily, or use `envedit list --show-secrets` when you explicitly want values printed. Editing a secret starts with a blank, masked input so its old value is not exposed.

Remove only EnvEdit's marked integration block with `envedit uninstall`. Both install and uninstall preserve unrelated startup-file contents. The default files are `~/.bashrc` for Bash and `$ZDOTDIR/.zshrc` (or `~/.zshrc`) for Zsh.

## Scope and safety

- Only exported variables from the invoking process environment are available. Unexported shell variables are not visible.
- Values exist in memory and the interactive terminal; EnvEdit does not write variable values to disk, shell history, command arguments, or logs.
- Parent-shell updates use a versioned NUL-delimited stream, not shell code or `eval`. The shell stages and validates the complete stream before applying it and attempts rollback if a shell assignment fails.
- Set-to-empty and unset remain distinct. Environment values may contain spaces, tabs, quotes, newlines, and shell metacharacters; NUL bytes are not supported by operating-system environments.
- There is no `.env` file mode or persistent variable-value store.
- Shell integration internals and their reserved variable names are excluded from the editable snapshot.

The distribution is named `envedit-cli`, the Python module is `envedit_cli`, and the command is `envedit`. The separate [PyPI project named `envedit`](https://pypi.org/project/envedit/) owns the `envedit` Python import namespace ([source repository](https://github.com/supercoolin/envedit)). The `envedit-cli` name was available when checked on 2026-12-04; check again before any release.

## Development

EnvEdit requires Python 3.11+ and has no runtime dependencies. From the repository root:

```bash
uv sync --all-packages --group dev
uv run --all-packages pytest packages/envedit/tests
uv run ruff check packages/envedit
uv build --package envedit-cli --no-sources --out-dir dist/envedit
```

See [package safety guidance](AGENTS.md) and [project scope](../../PROJECT.md).
