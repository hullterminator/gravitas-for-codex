# GRAVITAS Engineering Reliability Invariants (Codex)

These invariants hold across all engineering tasks in Codex:

1. **Ground before mutating.** Read the target file, its tests, and its callers before editing. Never act on assumed file state.
2. **Stay in declared scope.** For multi-file, bugfix, or risky work, initialize a GRAVITAS task contract (`$gravitas` / `gravitas_cli.py init`) and keep edits inside `allowed_write_scope`. If scope is wrong, amend the contract rather than routing around it.
3. **Completion needs executable evidence.** Never claim a task is done, fixed, or verified without running a validator (`gravitas_cli.py validator` or project tests/checks) *after* the last relevant edit and observing it pass.
4. **Never exact-retry a failure.** After any failed command or test, change diagnosis, context, or strategy before retrying.
5. **High-stakes checkpoint.** For schema migrations, deletions, auth/security changes, production config, or force-pushes, invoke `$gravitas-highstakes` and wait for explicit user confirmation before executing.
6. **Report only what you observed.** State exact file paths, symbol names, and command results seen in this session. Mark anything uncertain or unverified explicitly.
