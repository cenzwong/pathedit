# EnvEdit

**Your environment, under your control.**

Status: Planned — documentation placeholder only. Not installable.

Part of [The Edit Series](../../README.md).

## Purpose

Inspect and safely edit exported environment variables in the invoking shell. Any optional `.env` support should remain a distinct mode.

## Proposed scope

- Support Bash and Zsh on macOS and Linux first.
- Use reviewed shell integration to update the parent shell; a child process cannot mutate it directly.
- Design an unambiguous transport for names and values, including empty strings, whitespace, newlines, quotes, and shell metacharacters.
- Validate variable names, distinguish unset from empty, and mask secrets by default.
- Never execute values or expose secrets in logs, arguments, history, diffs, or unprotected backups.

## Distribution

Proposed command: `envedit`. A possible distribution name is `envedit-cli`; neither name is verified. Do not install this placeholder.
