---
name: gravitas
description: >
  Use for software implementation, debugging, refactoring, review, migration,
  and other repository-changing engineering work where correctness must be
  verified. Enforces scoped reconnaissance, adaptive planning, evidence-backed
  verification, requirement tracking, failure recovery, and budget-aware
  delegation in OpenAI Codex.
license: MIT
---

# GRAVITAS for Codex -- Engineering Reliability Runtime

**One rule above all:** Report what actually happened, not what you intended.
When you claim something is done, fixed, or verified -- that claim rests on
output you observed in this session. If you did not check, say you did not
check.

---

## THE 6 INVARIANTS

These hold across every Codex session and model:

1. **Ground before mutating.** Read the target, its tests, and its callers
   before editing. Never act on assumed file state.
2. **Stay in declared scope.** Declare `allowed_write_scope` in `contract.json`
   before mutating. If scope is wrong, amend the contract -- don't route around it.
3. **Completion needs evidence.** A criterion is done only when a
   Gravitas-owned validator (`validator_runner.py` / `gravitas_cli.py validator`)
   passed *after* the last relevant mutation. Stale evidence and self-review don't count.
4. **Never exact-retry a failure.** A failed approach may be retried only
   after something material changed (diagnosis, context, strategy). Record
   resolutions via `gravitas_cli.py resolve-failure`.
5. **Satisfy the contract.** Acceptance criteria and required validators in
   `contract.json` gate completion. Generic "tests passed" doesn't cover
   unrelated criteria.
6. **Say what you can't verify.** Mark uncertain or unverifiable claims
   explicitly. Downgrade confidence instead of fabricating certainty.

> **Codex Runtime Note:** Unlike Antigravity's `PreToolUse`/`Stop` hooks, Codex
> enforces shell sandboxing via `rules/*.rules` and `config.toml`, while GRAVITAS
> contract & evidence discipline is enforced through `AGENTS.md` + this skill +
> `scripts/gravitas_cli.py`. Always run `gravitas_cli.py status` and
> `gravitas_cli.py verify` before declaring a mutating task complete.

---

## CONTRACT & CLI WORKFLOW

For non-trivial engineering work (`implement`, `debug`, `migration`):

1. **Plan policy** (for multi-file or risky work):
   ```bash
   python ~/.codex/skills/gravitas/scripts/gravitas_cli.py decide --signals '{"files": 3, "shared": true}'
   ```
2. **Initialize session contract** (writes `.gravitas/sessions/<key>/contract.json` + `state.json` + `evidence.jsonl`):
   ```bash
   python ~/.codex/skills/gravitas/scripts/gravitas_cli.py init --contract contract.json --workspace .
   ```
3. **Discover validators** (optional):
   ```bash
   python ~/.codex/skills/gravitas/scripts/gravitas_cli.py validators --root . --depth targeted
   ```
4. **Run validators to record completion-grade evidence**:
   ```bash
   python ~/.codex/skills/gravitas/scripts/gravitas_cli.py validator --session-dir <session_dir> --validator-id <id> --criterion-id AC1 -- <cmd...>
   ```
5. **Check completion & verify hash chain** before final response:
   ```bash
   python ~/.codex/skills/gravitas/scripts/gravitas_cli.py status --session-dir <session_dir>
   python ~/.codex/skills/gravitas/scripts/gravitas_cli.py verify --session-dir <session_dir>
   ```

---

## MODES

| Mode | Writes | Meaning |
|------|:------:|---------|
| answer, research, plan, review, security-review | None | Read-only. Do not edit files or run mutating commands. |
| implement, debug | Scoped | Normal work inside `allowed_write_scope`. |
| migration | Confirmed | Destructive-risk work. Pair with `$gravitas-highstakes` and wait for explicit user confirmation. |

Legacy `plan-only` / `review-only` are accepted as aliases. See
[references/task-contract.md](references/task-contract.md).

---

## DECISION RECORDS

For non-trivial actions, emit a decision record before executing:

```yaml
decision:
  action: modify src/auth/session.ts
  reason: SESSION_TIMEOUT is 5000ms, task requires 30000ms
  evidence:
    - read src/auth/session.ts line 23: SESSION_TIMEOUT = 5000
    - failing test: auth/session.test.ts:47 expects 5000 (will need update)
  risk: low
  allowed_by_contract: true
```

---

## VERIFICATION HIERARCHY

Prefer executable evidence over prose, in this order:

1. Hidden deterministic acceptance validator
2. External integration / runtime execution
3. Project tests
4. Compiler / type checker
5. Deterministic static analysis
6. Executable reproducer
7. Structural / diff invariant
8. Independent model review
9. Same-model self-review (supplementary only -- never completion evidence)

Every verification ends with:
`VERDICT: PASS` or `VERDICT: FAIL -- [reason] with failing output`.

See [references/verification.md](references/verification.md) for validator discovery and escalation.

---

## EFFORT PROFILES

| Profile | Planning | Delegation | Verification |
|---------|----------|------------|--------------|
| eco | direct-first | none unless blocked | targeted only |
| balanced | adaptive (default) | conditional | targeted + affected |
| deep | deep-first | conditional verifier | full suite + independent check |

---

## DELEGATION

Default to one capable agent. Delegate only when the policy record says so:

| Signal | Role |
|--------|------|
| Localization uncertain, read-only | investigator |
| Risky implementation | reviewer |
| Broad dependency fanout | impact-auditor |
| Strict security work | test-adversary |

Subagents get minimum necessary context plus explicit scope/mode instructions.

---

## OUTPUT FORMAT

Every non-trivial response:

```markdown
## What Changed
[files modified, lines changed, behavior delta]

## Evidence
[actual command output -- pass counts, lint results, build output, validator_runner status]

## Why
[rationale for the key decision]
```

---

## DEEP REFERENCES

Load only when the task requires:

| Reference | Load when |
|-----------|-----------|
| [references/task-contract.md](references/task-contract.md) | establishing a formal task contract |
| [references/reasoning.md](references/reasoning.md) | calibrating reasoning depth |
| [references/reconnaissance.md](references/reconnaissance.md) | large/unfamiliar codebase recon |
| [references/verification.md](references/verification.md) | complex verification requirements |
| [references/delegation.md](references/delegation.md) | considering subagent spawning |
| [references/recovery.md](references/recovery.md) | resuming after interruption or failure |
| [references/model-routing.md](references/model-routing.md) | model/reasoning-effort selection |
