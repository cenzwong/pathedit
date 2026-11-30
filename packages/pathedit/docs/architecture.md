# Architecture

The PATH model is independent of curses, configuration files, and terminal handling. The CLI creates the model, dispatches read-only or non-interactive commands, and starts the curses editor when requested. The shell function runs the CLI in command substitution and exports the returned raw PATH only after a successful exit.

```mermaid
flowchart LR
  S[Parent shell] --> F[Managed Bash/Zsh function]
  F -->|command substitution| C[Python CLI]
  C --> M[PATH model]
  M --> T[Curses editor]
  T -->|terminal I/O| D["/dev/tty"]
  C -->|raw PATH only| F
  F -->|export PATH| S
  C -->|confirmed persistent block| R[Existing rc file]
```

There are no runtime dependencies beyond Python. Packaging uses a `src` layout and exposes `pathedit` through the project script entry point.

## Important boundary

Child processes cannot modify a parent shell. In emit mode PathEdit saves the original stdout descriptor, directs curses to the controlling terminal, restores file descriptors, and only then writes the PATH to the captured stdout. Failure and cancellation return a non-zero status, so the shell function does not export a value.
