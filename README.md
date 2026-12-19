# GRAVITAS for Codex

A Codex-native translation of **GRAVITAS** (Engineering Reliability Runtime) — bringing contract-first execution, scoped edits, hash-linked evidence ledgers, failure resolution tracking, and high-stakes checkpoints to **OpenAI Codex**.

## How Antigravity `gravitas-native` Maps to Codex

| Antigravity (`gravitas-native`) | Codex (`gravitas-codex`) |
|---|---|
| `skills/gravitas/SKILL.md` | `skills/gravitas/SKILL.md` + `agents/openai.yaml` |
| `skills/gravitas-highstakes/SKILL.md` | `skills/gravitas-highstakes/SKILL.md` + `agents/openai.yaml` |
| `rules/gravitas-invariants.md` | `AGENTS.md` (installable to `~/.codex/AGENTS.md` or per-repo) |
| `scripts/gravitas_cli.py` & `validator_runner.py` | `skills/gravitas/scripts/gravitas_cli.py` & `validator_runner.py` (with `CODEX_THREAD_ID` & `$CODEX_HOME` support) |
| `hooks.json` (`PreToolUse`, `PostToolUse`, `Stop`) | Enforced by discipline (`AGENTS.md` + `$gravitas` + `gravitas_cli.py status/verify`); Codex uses `rules/*.rules` + `config.toml` for sandboxing instead of tool hooks |

## Installation

### Windows (PowerShell)

```powershell
# Install skills only (into $env:CODEX_HOME\skills or ~\.codex\skills)
.\install.ps1

# Also install/append global AGENTS.md invariants
.\install.ps1 -IncludeAgentsMd
```

### macOS / Linux (Bash)

```bash
# Install skills only
./install.sh

# Also install/append global AGENTS.md invariants
./install.sh --with-agents-md
```

## Quick Verification

```bash
python ~/.codex/skills/gravitas/scripts/gravitas_cli.py doctor
```

## Running Tests

```bash
python -m unittest discover -s tests -v
```
