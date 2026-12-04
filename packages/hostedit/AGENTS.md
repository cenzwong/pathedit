# HostEdit development guidance

- Python 3.11+, `src` layout, standard-library runtime only; keep HostEdit independently installable and do not depend on PathEdit.
- The first release supports Linux and macOS and edits only the native hosts file. The default path is `/etc/hosts`; `--file` is an explicit path override for isolated use and tests.
- Preserve comments, blank lines, spelling, and unrecognized lines. Do not perform DNS lookups, network configuration, or maintain a separate data store.
- Validate IP literals and host-name tokens. Show duplicate names and edit only the explicitly selected line.
- Always show the complete diff and obtain confirmation before writing. Refuse symlinks, hard links, unsafe targets, and concurrent changes. Preserve owner and mode. Never invoke `sudo` or change privileges.
- Keep all file-update tests on isolated temporary files; never read or write the maintainer's `/etc/hosts` in tests.
- Do not publish the distribution or change publisher settings without explicit authorization.
