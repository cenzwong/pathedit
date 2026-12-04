# HostEdit

**Your hosts, under your control.**

Part of [The Edit Series](../../README.md). HostEdit is implemented but unpublished.

## Scope

HostEdit inspects and edits the native hosts file on Linux and macOS. It reads `/etc/hosts` by default. Windows and platform-specific resolver files are out of scope.

The tool lists and searches parsed IPv4 and IPv6 entries, including canonical names, aliases, and inline comments. Its editor stages additions, edits, and removals while preserving untouched lines, blank lines, comments, spelling, and line endings. Unrecognized lines remain in place and cannot be edited as entries.

Duplicate names are shown in list output and the editor. Editing or removing an entry affects only the selected line, even when a name appears more than once.

## Use

The distribution is `hostedit-cli`, the Python import package is `hostedit_cli`, and the command is `hostedit`.

From a checkout:

```bash
uv run --package hostedit-cli hostedit list
uv run --package hostedit-cli hostedit list --search localhost
uv run --package hostedit-cli hostedit edit
```

Use `--file PATH` before the subcommand to inspect another hosts file. This is useful for isolated previews and tests:

```bash
uv run --package hostedit-cli hostedit --file ./hosts.example list --json
```

The `edit` command opens a terminal editor. Press `S` to stage a proposal, review the complete diff, then confirm the write. `Q` discards staged changes. No write occurs on cancel.

## Safety and limitations

- HostEdit never performs DNS lookups, changes network configuration, or stores a second copy of hosts data.
- Host names must be non-empty whitespace-free tokens; addresses must be IP literals.
- It refuses symlinks, non-regular files, files with multiple hard links, read-only files, and concurrent edits.
- Writes use an atomic replacement in the same directory and preserve the original owner and mode. A permission failure is reported without invoking `sudo` or changing privileges. The caller must start HostEdit with the privileges they intend to use.
- HostEdit edits only the path supplied to it. The default is `/etc/hosts`; no other resolver or network settings are touched.
- Runtime dependencies are limited to the Python standard library. Python 3.11 or newer is required.

## Uninstall

Remove the installed `hostedit-cli` tool with its installer:

```bash
uv tool uninstall hostedit-cli
# or
pipx uninstall hostedit-cli
```

Uninstalling HostEdit does not revert hosts-file edits; edit the file again to reverse a saved change.
