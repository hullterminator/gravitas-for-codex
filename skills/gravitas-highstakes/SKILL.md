---
name: gravitas-highstakes
description: >
  Mandatory checkpoint skill for irreversible or high-stakes changes (schema
  migrations, file deletion, auth/security changes, production config,
  force-pushes). Use when a task risks hard-to-reverse damage.
license: MIT
---

# GRAVITAS High-Stakes Skill (Codex)

For high-stakes, hard-to-reverse actions, follow this skill **in addition to**
`$gravitas`. This skill enforces an explicit user confirmation checkpoint before
any destructive or irreversible mutation.

---

## Steps

### 1. State the Change and Risk Classification

Before doing anything, explicitly state:
- **What** you plan to change (specific files, tables, configs)
- **Why** this is high-stakes (what makes it hard to reverse)
- **What** could go wrong

Format:
```text
This is a high-stakes action because: [reason]
Plan:
  1. [specific step]
  2. [specific step]
Risk: [what could break]
```

### 2. Present the Plan + Adversarial Critique

- Write the numbered plan
- Run an adversarial critique (what could fail, rollback path, blast radius)
- Revise the plan based on the critique
- Present the revised plan to the user

### 3. Dry Run (if available)

If a dry-run, lint, schema validation, or read-only check is available, run it now:
- Database migration: `--dry-run` flag
- Config change: schema validation
- Code change: type check + lint
- Deployment: preview/diff check

### 4. STOP -- Wait for Explicit User Confirmation

**Do not execute the plan yet.** Present the plan and ask for confirmation:

```text
I've completed the reconnaissance, plan, and adversarial critique.
This is a high-stakes (irreversible/hard-to-reverse) action.

[Show the plan]

Do you want me to proceed with this plan? Please confirm explicitly.
```

Wait for the user's response. Do not proceed until they confirm.

### 5. Execute the Confirmed Plan

Only after explicit confirmation:
1. Execute each step in the plan
2. After each step, verify it succeeded
3. If any step fails, **stop immediately** -- do not continue with the plan

### 6. Re-Verify After Execution

After all steps complete:
1. Run post-change verification (`gravitas_cli.py validator` / test suite)
2. Re-read the changed files to confirm edits landed
3. Report what changed, observed evidence, and any follow-ups

---

## Abort Conditions

Stop and report to the user if:
- A dry-run reveals unexpected side effects
- The plan needs to change mid-execution
- A verification step fails
- The user requests changes to the plan at any point
