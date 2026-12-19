#!/usr/bin/env bash
set -euo pipefail

INCLUDE_AGENTS_MD=false
CODEX_HOME="${CODEX_HOME:-$HOME/.codex}"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --with-agents-md) INCLUDE_AGENTS_MD=true; shift ;;
    --codex-home) CODEX_HOME="$2"; shift 2 ;;
    *) echo "Unknown option: $1" >&2; exit 2 ;;
  esac
done

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILLS_DST="$CODEX_HOME/skills"
mkdir -p "$SKILLS_DST"

for skill in gravitas gravitas-highstakes; do
  rm -rf "$SKILLS_DST/$skill"
  cp -R "$REPO_ROOT/skills/$skill" "$SKILLS_DST/$skill"
  echo "Installed skill: $SKILLS_DST/$skill"
done

if [[ "$INCLUDE_AGENTS_MD" == "true" ]]; then
  DST_AGENTS="$CODEX_HOME/AGENTS.md"
  if [[ -f "$DST_AGENTS" ]]; then
    if grep -q "GRAVITAS Engineering Reliability Invariants" "$DST_AGENTS"; then
      echo "AGENTS.md already contains GRAVITAS invariants: $DST_AGENTS"
    else
      cp "$DST_AGENTS" "$DST_AGENTS.bak"
      printf '\n' >> "$DST_AGENTS"
      cat "$REPO_ROOT/AGENTS.md" >> "$DST_AGENTS"
      echo "Appended GRAVITAS invariants to $DST_AGENTS (backup at $DST_AGENTS.bak)"
    fi
  else
    cp "$REPO_ROOT/AGENTS.md" "$DST_AGENTS"
    echo "Installed global AGENTS.md: $DST_AGENTS"
  fi
fi

echo "Done. Run: python3 \"$SKILLS_DST/gravitas/scripts/gravitas_cli.py\" doctor"
