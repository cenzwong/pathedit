# Shell integration

PathEdit supports Bash and Zsh. `pathedit init` previews a managed function block and asks before updating the selected startup file. Zsh uses `$ZDOTDIR/.zshrc` when set; Bash uses `~/.bashrc`. Override detection with `--shell` and `--rc-file` when needed.

The function stores the resolved launcher path, so it remains callable if a later PATH edit removes the install directory. Read-only commands (`list`, `check`, help/version) run directly. Other commands run with `--emit-path`; stdout is captured and exported only after success. Curses uses `/dev/tty`, not the captured output stream.

`pathedit uninstall` previews and removes only its marked integration block. A persistent PATH snapshot uses a separate marked block and a separate confirmation. Both updates preserve unrelated file content and permissions, refuse symlink targets, detect concurrent changes, and use a short-lived atomic staging file that is removed after the operation.

The saved snapshot reflects the PATH at the time of confirmation. It is not source-aware and may contain temporary entries from environment managers. Review the preview carefully.
