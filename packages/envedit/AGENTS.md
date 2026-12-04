# EnvEdit development guidance

- Python 3.11+, `src` layout, standard-library runtime only; EnvEdit must install independently and must not depend on PathEdit.
- Initial support is Bash and Zsh on macOS and Linux. Edit only exported variables received from the invoking shell; `.env` files and persistent value storage are out of scope.
- Distinguish unset from set-to-empty. Validate shell variable names before applying changes and mask likely secrets by default.
- Never pass variable values in argv, shell history, logs, or unprotected files. Never use `eval` or source generated values. Keep terminal UI on `/dev/tty` and stdout reserved for the private shell transport.
- Parent-shell edits require the managed integration and explicit Save. Cancel or a failed transport must leave the invoking shell unchanged.
- Keep Bash and Zsh integration blocks marked, reviewable, idempotent, and safely removable. Preserve unrelated startup-file contents.
- Test model, protocol, and shell integration with isolated environments and startup files. Do not use the maintainer's real environment or startup files.
- Do not publish the distribution or change package publisher settings without explicit authorization.
