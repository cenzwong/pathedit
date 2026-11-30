# PathEdit — Project Implementation Handoff

## 1. Project overview

**Working name:** PathEdit  
**CLI command:** `pathedit`  
**Language:** Python  
**Target platforms:** macOS and Linux  
**Project type:** Open-source CLI utility  
**Proposed license:** MIT  
**Runtime dependencies:** Zero third-party dependencies

PathEdit is a lightweight, interactive terminal application for inspecting, editing, cleaning and managing the shell's `PATH` environment variable.

It should provide a user experience similar to the Windows Environment Variables Editor, but entirely within a terminal.

### Mission statement

> Your PATH, under your control.

### Project philosophy

- Standard-library-first.
- Python-native packaging.
- Minimal installation and configuration.
- No additional configuration files.
- No temporary files left behind.
- No background processes.
- No daemon.
- No unnecessary abstractions.
- No external runtime dependencies.
- Predictable and transparent behaviour.

PathEdit should feel like a missing native shell utility rather than an additional software ecosystem.

---

## 2. Expected user experience

### Installation

Once published to PyPI:

```bash
uv tool install pathedit
```

Alternative installation methods:

```bash
pipx install pathedit
```

```bash
pip install pathedit
```

No separate installation script should be necessary.

### First execution

```bash
pathedit
```

If shell integration has not been configured, display an onboarding prompt:

```text
Welcome to PathEdit

Shell integration is required to update your
current shell's PATH environment variable.

Detected shell: zsh
Configuration: ~/.zshrc

Enable shell integration? [Y/n]
```

Show the proposed configuration change before writing it.

If the user accepts:

1. Install a small shell function into the existing shell configuration.
2. Explain how to activate the integration by opening a new terminal or sourcing the appropriate configuration.
3. Do not create a separate `pathedit.sh` file.

Subsequent executions should launch the TUI directly.

The first execution cannot activate a newly installed shell function inside its parent shell automatically. Do not pretend otherwise.

### Subsequent executions

```bash
pathedit
```

The application should:

1. Read the current `PATH`.
2. Parse it into individual entries.
3. Display the entries in an interactive TUI.
4. Allow users to modify them.
5. Return the updated value to the parent shell when saved.
6. Exit cleanly.

---

## 3. Functional requirements

### P0 — Core MVP

| Feature | Description |
|---|---|
| Read PATH | Read the actual inherited environment variable |
| Interactive TUI | Display PATH as an ordered list |
| Add | Insert a directory |
| Delete | Remove a selected entry |
| Edit | Modify an existing entry |
| Move up | Increase entry priority |
| Move down | Decrease entry priority |
| Deduplicate | Remove exact duplicates, preserving the first occurrence |
| Validate | Identify missing or invalid directories |
| Save | Apply the updated PATH |
| Cancel | Discard all unsaved changes |
| Shell integration | Support Bash and Zsh |
| Installation | Support uv and pipx |
| Uninstallation | Cleanly remove managed shell integration |

### P1 — Additional usability

- Undo and redo.
- Search and filtering.
- Directory autocomplete.
- Remove all nonexistent directories with confirmation.
- Preview changes before saving.
- Persistent PATH editing.
- Non-interactive CLI commands.
- JSON output.
- Improved terminal resizing.
- Detection of potentially temporary environment entries.

### P2 — Future enhancements

- Fish shell support.
- Windows PowerShell support.
- PATH source tracing.
- Executable conflict detection.
- Environment variable editor beyond PATH.
- Import and export.
- Shell configuration source-aware editing.

Do not implement P2 features during the initial release.

---

## 4. TUI design

Use Python's standard-library `curses` module.

The interface should be simple, responsive and keyboard-driven.

```text
┌─ PathEdit ──────────────────────────────┐
│ PATH Editor                   10 entries │
├─────────────────────────────────────────┤
│                                         │
│   01  /opt/homebrew/bin             OK  │
│ > 02  /usr/local/bin                OK  │
│   03  /usr/bin                      OK  │
│   04  /bin                          OK  │
│   05  /usr/sbin                     OK  │
│   06  /sbin                         OK  │
│   07  /home/user/.local/bin         OK  │
│   08  /opt/old-python/bin      MISSING  │
│   09  /usr/local/bin         DUPLICATE  │
│   10  /opt/tools/bin                OK  │
│                                         │
├─────────────────────────────────────────┤
│ 1 duplicate · 1 missing · 0 changes     │
│                                         │
│ ↑↓ Navigate   K/J Reorder   A Add        │
│ E Edit        D Delete      U Deduplicate│
│ S Save        P Persist     Q Quit       │
└─────────────────────────────────────────┘
```

### Keyboard shortcuts

| Key | Action |
|---|---|
| Up / Down | Navigate |
| K | Move selected entry up |
| J | Move selected entry down |
| A | Add entry |
| E | Edit selected entry |
| D | Delete selected entry |
| U | Deduplicate |
| X | Remove missing directories |
| / | Search |
| Ctrl+Z | Undo |
| Ctrl+Y | Redo |
| S | Save to current shell |
| P | Save persistently |
| Q / Esc | Quit or cancel |
| ? | Help |

Features not yet implemented must not appear as working shortcuts.

### Visual status indicators

Use text labels as well as colours:

- `OK`: Existing directory.
- `MISSING`: Directory does not exist.
- `DUPLICATE`: Exact duplicate entry.
- `INVALID`: Entry exists but is not a directory or is otherwise invalid.
- `RELATIVE`: Relative directory.
- `EMPTY`: Empty PATH component, potentially representing the current working directory.
- `DYNAMIC?`: Heuristically identified temporary runtime path.

Do not rely solely on colour to communicate status.

The application must support scrolling and gracefully handle small terminal windows.

---

## 5. Architecture

### High-level architecture

```mermaid
flowchart TD
    A[Parent Shell: Bash or Zsh]
    B[PathEdit Shell Function]
    C[Python CLI]
    D[PATH Model]
    E[TUI Editor]
    F[Validation and Deduplication]
    G[Shell Configuration Manager]
    H[Updated PATH via stdout]
    I[Existing Shell Configuration]

    A --> B
    B --> C
    C --> D
    D --> E
    E --> F
    F --> D
    D --> H
    H --> B
    B -->|export PATH| A
    D -->|Optional persistent save| G
    G --> I
```

### Separation of responsibilities

The application should contain four principal components:

| Component | Responsibility |
|---|---|
| PATH model | PATH parsing, editing and validation |
| TUI | User interaction and rendering |
| CLI | Argument parsing and command dispatch |
| Shell integration | Applying and optionally persisting changes |

The PATH model must not depend on curses, shell configuration files or terminal interaction.

The TUI should operate on the PATH model rather than manipulating the environment directly.

---

## 6. The parent-shell limitation

On Unix-like operating systems, child processes cannot directly modify the environment of their parent process.

The following Python code is insufficient:

```python
os.environ["PATH"] = updated_path
```

It only modifies the environment of the Python process and its future children.

Consequently, the application requires minimal shell integration.

### Selected architecture: shell function and stdout

The shell function invokes the Python executable, captures the resulting PATH and exports it into the current shell.

Illustrative implementation:

```bash
pathedit() {
    local new_path

    new_path="$(command pathedit --emit-path "$@")" \
        || return $?

    export PATH="$new_path"
}
```

This is a simplified example, not the final shell integration implementation.

The production shell function must distinguish between commands that modify PATH and commands that merely display information.

For example:

- `pathedit` modifies PATH.
- `pathedit dedupe` modifies PATH.
- `pathedit list` only displays information.
- `pathedit --help` only displays information.
- `pathedit uninstall` removes shell integration.

The implementation must also consider how to invoke the installed executable if its directory is removed from PATH. A verified, absolute launcher path may be retained inside the managed shell function for this purpose.

### Critical requirements

- Do not use `eval`.
- Do not execute generated shell expressions.
- Do not write a separate shell script to transport the updated PATH.
- Do not launch a replacement shell.
- Do not modify another process through debugging or injection.
- Cancellation must leave the parent shell unchanged.

---

## 7. Terminal and stdout separation

This is a critical implementation detail.

During shell command substitution, stdout is captured by the parent shell. Therefore, TUI rendering must not be written into the captured output.

```mermaid
flowchart LR
    A[PathEdit Python Process]
    B[/dev/tty]
    C[User Terminal]
    D[stdout Pipe]
    E[Shell Function]
    F[Updated PATH]

    A -->|TUI rendering| B
    B --> C
    C -->|Keyboard input| B
    B --> A
    A -->|Raw PATH value| D
    D --> E
    E --> F
```

### Implementation strategy

For compatibility with conventional Python curses implementations:

1. Preserve the original stdout file descriptor using `os.dup()`.
2. Open `/dev/tty`.
3. Temporarily redirect terminal input and output file descriptors to the controlling terminal using `os.dup2()`.
4. Execute the curses application.
5. Restore the original file descriptors in a `finally` block.
6. Write the final raw PATH value to the preserved output channel only after successful completion.

This must be validated through actual pseudo-terminal integration tests on both macOS and Linux.

Do not assume that redirecting `sys.stdout` alone is sufficient because curses may operate at the native file-descriptor level.

### Output contract

| Channel | Content |
|---|---|
| Controlling terminal | TUI rendering and keyboard interaction |
| stdout in emit mode | Raw updated PATH only |
| stderr | Errors and diagnostics |
| Exit code | Success, cancellation or failure |

Suggested exit codes:

| Code | Meaning |
|---|---|
| 0 | Success |
| 1 | General failure |
| 2 | Invalid arguments |
| 3 | User cancelled |
| 4 | Terminal unavailable |
| 5 | Shell configuration failure |

The shell must only export PATH after a successful command.

The terminal must be restored after normal exit, cancellation, Ctrl+C and unexpected exceptions.

---

## 8. PATH data model

Represent PATH as an ordered list of entries.

```python
from dataclasses import dataclass


@dataclass
class PathEntry:
    value: str
```

```python
class PathModel:
    def add(self, value: str, index: int | None = None):
        ...

    def remove(self, index: int):
        ...

    def edit(self, index: int, value: str):
        ...

    def move(self, source: int, destination: int):
        ...

    def deduplicate(self):
        ...

    def validate(self):
        ...

    def serialize(self) -> str:
        ...
```

Keep the model small. Do not introduce an ORM, database or unnecessary class hierarchy.

### Reading PATH

```python
import os

raw_path = os.environ.get("PATH")

entries = (
    raw_path.split(os.pathsep)
    if raw_path is not None
    else []
)
```

An unset PATH and an empty PATH are different states. Preserve that distinction in the model.

### Deduplication

Deduplication must preserve ordering and the first occurrence.

```python
entries = list(dict.fromkeys(entries))
```

Example:

```text
Before:

/usr/local/bin
/usr/bin
/bin
/usr/local/bin

After:

/usr/local/bin
/usr/bin
/bin
```

Do not automatically resolve symbolic links or normalise existing PATH entries.

For example, these entries may be intentionally different:

```text
/bin
/usr/bin
```

Deduplication should use exact string equality by default.

### Validation rules

- Preserve the original entry values.
- Do not silently expand environment variables.
- Do not silently resolve symbolic links.
- Do not silently remove missing directories.
- Do not sort entries alphabetically.
- Do not remove relative or empty entries automatically.
- Reject newly entered directory values containing the platform PATH separator.
- Reject null characters and unsupported control characters.
- Warn before adding relative or empty entries.

For the initial release, explicitly reject saving PATH values containing newline or carriage-return characters rather than silently corrupting them through shell command substitution.

Directories do not need to exist when added. Users may intentionally configure directories that will be created later.

PATH ordering is semantically important.

---

## 9. Shell integration

### Supported shells

| Shell | Platform | Priority |
|---|---|---|
| Zsh | macOS / Linux | P0 |
| Bash | macOS / Linux | P0 |
| Fish | macOS / Linux | P2 |
| PowerShell | Windows | P2 |

### Configuration locations

Typical configuration files:

```text
Zsh:  ~/.zshrc
Bash: ~/.bashrc
```

The implementation must account for:

- `ZDOTDIR` for Zsh.
- Bash login versus interactive shell behaviour.
- Custom configuration locations.
- Missing configuration files.
- Symbolic links.
- Read-only configuration files.

Do not assume `$SHELL` necessarily represents the currently running shell.

Allow explicit overrides:

```bash
pathedit init --shell zsh
```

```bash
pathedit init --shell bash
```

```bash
pathedit init --shell zsh --rc-file ~/.zshrc
```

### Managed configuration block

Use clearly identifiable markers:

```bash
# >>> pathedit shell integration >>>

# Managed shell function goes here.

# <<< pathedit shell integration <<<
```

Installation must be:

- Idempotent.
- Reversible.
- Safe to repeat.
- Limited to the managed block.
- Explicitly approved by the user.

Do not rewrite or reformat unrelated shell configuration.

If the configuration file is missing, explain this and require permission before creating the standard shell configuration file.

If the managed markers are malformed, stop and report the problem.

---

## 10. Session and persistent saving

PathEdit must distinguish between editing the current shell and modifying future shell sessions.

### Session-only save

This is the default behaviour.

```text
Press S → Apply PATH to current shell
```

No configuration file is modified during the save operation.

The shell function receives the new value and exports it.

The changes disappear when the shell session ends, unless another mechanism persists them.

### Persistent save

```text
Press P → Save PATH persistently
```

The application displays a confirmation and preview before modifying the existing shell configuration.

For the initial persistent implementation, use an explicitly confirmed PATH snapshot inside a separately managed block:

```bash
# >>> pathedit persistent PATH >>>
export PATH='/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin'
# <<< pathedit persistent PATH <<<
```

Generate shell-safe quoting for every value.

The example must not be interpreted as permission to interpolate untrusted strings directly into shell code.

Python's `shlex.quote()` may be used for Bash/Zsh-compatible quoting, subject to integration tests.

### Dynamic PATH warning

The current PATH may include temporary entries introduced by:

- mise
- uv virtual environments
- Python virtual environments
- Conda
- pyenv
- nvm
- direnv
- Other runtime managers

Persisting a complete PATH snapshot may freeze these temporary entries or override dynamically generated paths during future shell startup.

Therefore:

1. Persistent saving must be opt-in.
2. Display the exact proposed changes.
3. Warn about likely dynamic entries.
4. Never silently persist temporary environment paths.
5. Explain that runtime managers may subsequently modify PATH again.
6. Do not claim that persistent snapshot editing is source-aware.

A future implementation may support persistent additions and removals relative to the dynamically generated PATH, but this is not required for the MVP.

### Configuration write safety

When modifying an existing shell configuration:

- Preserve unrelated content.
- Preserve permissions.
- Detect concurrent modifications.
- Refuse unsafe symbolic-link handling.
- Do not leave additional backups or state files.
- Use atomic replacement where appropriate.
- Clean up any staging file after success or failure.

The no-extra-files requirement permits short-lived atomic-write staging files, provided they are not retained.

---

## 11. CLI interface

The interactive TUI is the primary interface.

Non-interactive commands should reuse the same PATH model.

| Command | Behaviour |
|---|---|
| `pathedit` | Launch TUI |
| `pathedit edit` | Launch TUI |
| `pathedit list` | List current PATH entries |
| `pathedit add DIR` | Append directory |
| `pathedit add DIR --prepend` | Insert at beginning |
| `pathedit remove DIR` | Remove matching entries |
| `pathedit dedupe` | Remove exact duplicates |
| `pathedit check` | Report PATH issues |
| `pathedit clean` | Preview and remove missing entries |
| `pathedit init` | Install shell integration |
| `pathedit uninstall` | Remove managed shell integration |
| `pathedit --persist` | Launch editor in persistent-save mode |
| `pathedit --help` | Display help |
| `pathedit --version` | Display version |

Additional machine-readable interfaces:

```bash
pathedit list --json
```

```bash
pathedit check --json
```

Internal output protocol:

```bash
pathedit --emit-path
```

The internal emit mode must not contaminate stdout with help messages, logs, ANSI escape sequences or diagnostics.

Without shell integration, mutating commands must clearly explain that they cannot update the parent shell. They may offer onboarding or explicitly requested raw output.

---

## 12. Technology stack

| Component | Technology |
|---|---|
| Language | Python 3.11+ |
| CLI | argparse |
| TUI | curses |
| Environment | os |
| Paths | pathlib |
| Data model | dataclasses |
| Shell quoting | shlex |
| File operations | pathlib / tempfile / os |
| Serialization | json |
| Terminal integration | os / termios |
| Unit testing | unittest or pytest |
| Integration testing | pty / subprocess |
| Linting | Ruff |
| Dependency management | uv |
| Developer toolchain | mise |
| Build backend | Hatchling or uv_build |
| CI/CD | GitHub Actions |
| Distribution | PyPI |

Third-party development dependencies are acceptable.

Third-party runtime dependencies should not be introduced unless there is a compelling technical reason.

If Python's curses support is unavailable, report the missing capability cleanly rather than crashing.

---

## 13. Repository structure

```text
pathedit/
├── .github/
│   └── workflows/
│       ├── ci.yml
│       └── release.yml
├── src/
│   └── pathedit/
│       ├── __init__.py
│       ├── __main__.py
│       ├── cli.py
│       ├── model.py
│       ├── tui.py
│       ├── terminal.py
│       ├── validation.py
│       └── shell.py
├── tests/
│   ├── test_model.py
│   ├── test_validation.py
│   ├── test_cli.py
│   ├── test_shell.py
│   └── test_integration.py
├── docs/
│   ├── architecture.md
│   ├── shell-integration.md
│   └── diagrams/
│       ├── architecture.svg
│       └── terminal-flow.svg
├── .gitignore
├── .python-version
├── AGENTS.md
├── CONTRIBUTING.md
├── CHANGELOG.md
├── LICENSE
├── README.md
├── mise.toml
├── pyproject.toml
└── uv.lock
```

Avoid premature modularisation.

Files may be consolidated where it improves readability during the MVP.

Do not split the application into multiple repositories.

---

## 14. Packaging

Use standard Python packaging with a `src` layout.

Illustrative `pyproject.toml`:

```toml
[project]
name = "pathedit"
version = "0.1.0"
description = "A lightweight interactive PATH editor"
readme = "README.md"
requires-python = ">=3.11"
dependencies = []

[project.scripts]
pathedit = "pathedit.cli:main"

[dependency-groups]
dev = [
    "pytest",
    "ruff",
]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"
```

Confirm the final package name before publication.

The wheel must be installable and executable outside the repository directory.

Test installation using:

```bash
uv build
```

```bash
uv tool install .
```

```bash
uv tool install --force .
```

Also test installation from the built wheel using pipx.

---

## 15. Development environment

Use mise for toolchain management and uv natively for Python dependencies, virtual environments, execution and packaging.

Example `mise.toml`:

```toml
[tools]
python = "3.13"
uv = "latest"

[tasks.setup]
run = "uv sync --group dev"

[tasks.test]
run = "uv run pytest"

[tasks.lint]
run = "uv run ruff check ."

[tasks.format]
run = "uv run ruff format ."

[tasks.build]
run = "uv build"

[tasks.run]
run = "uv run pathedit"
```

Pin tested tool versions before the first stable release.

### Developer workflow with mise

```bash
mise install
mise run setup
mise run test
mise run run
```

### Developer workflow without mise

```bash
uv sync --group dev
uv run pytest
uv run pathedit
```

Mise must remain optional.

The repository's standard Python configuration must be usable independently of mise.

---

## 16. Testing strategy

### Unit tests

Cover:

- PATH parsing and serialization.
- Unset and empty PATH.
- Adding entries.
- Removing entries.
- Editing entries.
- Reordering entries.
- Exact duplicate detection.
- Order-preserving deduplication.
- Missing directories.
- Relative directories.
- Empty entries.
- Spaces in directory names.
- Unicode directory names.
- Shell metacharacters.
- Invalid PATH separators.
- Unsupported control characters.
- Cancellation without mutation.

### Shell integration tests

Use temporary, isolated shell configuration files rather than modifying the developer's real shell configuration.

Test:

- First installation.
- Repeated installation.
- Installation into nonempty configuration.
- Preservation of unrelated configuration.
- Removal of managed blocks.
- Shell-safe quoting.
- Malformed configuration markers.
- Read-only configuration.
- Concurrent modification handling.
- No residual staging files.
- Successful uninstallation.

### End-to-end pseudo-terminal tests

Launch Bash and Zsh inside pseudo-terminals.

Verify that:

1. The TUI appears correctly.
2. Keyboard input works.
3. PATH is updated inside the parent shell.
4. Cancellation does not update PATH.
5. TUI rendering does not contaminate captured stdout.
6. Non-mutating commands do not change PATH.
7. Ctrl+C restores terminal state.
8. Directory values containing spaces survive.
9. PATH changes do not unintentionally execute shell expressions.
10. Removing the CLI installation directory does not immediately make the integrated editor inaccessible.

### CI matrix

| Operating system | Shells |
|---|---|
| Ubuntu | Bash / Zsh |
| macOS | Bash / Zsh |

Test the minimum supported Python version and a recent supported version.

Windows support is explicitly outside the initial release scope.

---

## 17. Documentation requirements

The README should communicate the project within the first few seconds.

Recommended introduction:

> PathEdit is a lightweight terminal-based PATH editor for macOS and Linux. Inspect, add, remove, reorder and deduplicate PATH entries interactively, without maintaining separate configuration files.

Include:

- Installation with uv and pipx.
- TUI screenshot or terminal recording.
- Keyboard shortcuts.
- CLI reference.
- Explanation of the one-time shell integration.
- Session versus persistent saving.
- Architecture diagram.
- Compatibility information.
- Uninstallation instructions.
- Known limitations.
- Development instructions.

Include Mermaid diagrams in architecture documentation and standalone SVG diagrams where useful.

Do not rely on AI-generated screenshots to demonstrate functionality. Capture the actual working application.

---

## 18. Uninstallation

The user should be able to remove the integration before uninstalling the package:

```bash
pathedit uninstall
uv tool uninstall pathedit
```

The uninstall command should:

1. Identify managed shell integration blocks.
2. Preview the proposed removal.
3. Remove the integration after confirmation.
4. Ask separately whether to remove any persistent PATH configuration.
5. Preserve all unrelated configuration.
6. Leave no application-specific files behind.

Explain that the already loaded shell function may remain active until the user removes it from the current shell or starts a new session.

Do not silently delete a user's saved persistent PATH settings.

---

## 19. Security and safety requirements

PATH controls executable resolution and must be treated as security-sensitive configuration.

The application must:

- Never execute a directory entry as a command.
- Never use `eval` for applying PATH.
- Never invoke shell commands with unsafely interpolated user input.
- Warn before adding the current directory or an empty PATH component.
- Warn before applying a PATH that removes essential system directories.
- Warn when removing the installation directory of PathEdit itself.
- Require additional confirmation before applying a completely empty PATH.
- Preserve the current PATH when saving fails.
- Never require sudo for ordinary operation.
- Never collect telemetry.
- Never make network requests during ordinary PATH editing.

Potentially unusual paths should generally produce warnings rather than being prohibited without justification.

---

## 20. Implementation roadmap

### Milestone 1 — Core model

- Initialise the repository.
- Configure uv and mise.
- Implement PATH parsing and serialization.
- Implement add, remove, edit, reorder and deduplicate.
- Implement directory validation.
- Complete model unit tests.

### Milestone 2 — Terminal prototype

- Implement the curses TUI.
- Implement keyboard navigation.
- Implement editing operations.
- Implement save and cancel.
- Implement terminal restoration.
- Validate the stdout transport mechanism through a pseudo-terminal.

The terminal transport mechanism is a critical technical risk and must be proven before further UI development.

### Milestone 3 — Shell integration

- Implement Bash integration.
- Implement Zsh integration.
- Implement onboarding.
- Implement managed configuration blocks.
- Implement uninstallation.
- Complete shell integration tests.

### Milestone 4 — Release candidate

- Polish the TUI.
- Add non-interactive CLI commands.
- Add optional persistent saving.
- Complete documentation.
- Add GitHub Actions.
- Test wheel installation using uv and pipx.
- Capture real screenshots.

### Milestone 5 — Publication

- Verify package and project naming availability.
- Confirm repository ownership and publication permissions.
- Publish the initial PyPI release.
- Create a GitHub release.
- Publish installation instructions.

Do not publish to an external registry without the project owner's authorisation.

---

## 21. Definition of done

The initial release is complete when:

- [ ] The package installs using uv.
- [ ] The package installs using pipx.
- [ ] Running `pathedit` launches a working TUI after one-time onboarding.
- [ ] The actual inherited PATH is displayed.
- [ ] Entries can be added, edited and removed.
- [ ] Entries can be reordered.
- [ ] Exact duplicates can be removed automatically.
- [ ] Missing directories are identified.
- [ ] Saving updates the current parent shell.
- [ ] Cancelling preserves the original PATH.
- [ ] Persistent saving requires explicit approval.
- [ ] Bash and Zsh integration tests pass.
- [ ] macOS and Linux CI tests pass.
- [ ] No separate PATH configuration file is generated.
- [ ] No application-specific temporary files remain after execution.
- [ ] No third-party runtime dependency is required.
- [ ] Shell integration is reversible.
- [ ] Documentation accurately describes limitations.
- [ ] Installation and uninstallation are tested end to end.

---

## 22. Instructions to the coding agent

Build the smallest complete solution that satisfies the project's mission.

Prioritise:

1. Correctness.
2. Simplicity.
3. Shell compatibility.
4. User experience.
5. Safe configuration editing.
6. Maintainability.

Do not introduce:

- A database.
- A configuration directory.
- A daemon.
- A web interface.
- An application server.
- A plugin architecture.
- A custom package manager.
- A separate frontend.
- A Rust extension.
- Unnecessary third-party libraries.

Use the Python standard library wherever practical.

Before implementing a more complex abstraction, demonstrate why the simpler implementation is insufficient.

Use mise for toolchain management and uv for native Python workflows. Preserve compatibility with users who do not use mise.

Maintain a concise AGENTS.md documenting architectural constraints, testing requirements and development conventions.

The final product should be a small, dependable Unix utility.

**Installation should be simple. Operation should be intuitive. Uninstallation should be clean.**