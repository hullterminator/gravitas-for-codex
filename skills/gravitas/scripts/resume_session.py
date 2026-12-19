#!/usr/bin/env python3
"""Emit the minimum durable context needed to resume a Gravitas session."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from evidence_chain import active_failures, resolution_records
from session_context import resolve_cli_session_root, resolve_session_target


def find_session_dir(workspace: str | None = None) -> Path | None:
    sessions = resolve_cli_session_root(workspace)
    if not sessions.exists():
        return None
    available = [path for path in sessions.iterdir() if path.is_dir()]
    return max(available, key=lambda path: path.stat().st_mtime) if available else None


def load_json(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def load_jsonl(path: Path) -> list:
    entries = []
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                entries.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return entries


def resume_context(session_dir: Path) -> dict:
    """Minimum durable context plus the full handoff summary."""
    from gravitas_context import summarize_session

    state = load_json(session_dir / "state.json")
    contract = load_json(session_dir / "contract.json")
    evidence = load_jsonl(session_dir / "evidence.jsonl")
    failures = load_jsonl(session_dir / "failures.jsonl")
    unresolved = active_failures(failures, resolution_records(evidence))
    context = {
        "task_id": state.get("task_id", session_dir.name),
        "objective": contract.get("objective"),
        "mode": contract.get("mode"),
        "phase": state.get("phase"),
        "completed_criteria": state.get("completed_criteria", []),
        "pending_criteria": state.get("pending_criteria", []),
        "files_touched": state.get("files_touched", []),
        "read_files": state.get("read_files", []),
        "verification_targets": state.get("verification_targets", []),
        "known_failures": [
            failure.get("error", failure.get("reason", "unknown"))
            for failure in unresolved
        ],
        "next_action": state.get("next_action"),
    }
    context["summary"] = summarize_session(session_dir)
    return context


def main():
    parser = argparse.ArgumentParser(description="Show compact context for a resumed Gravitas session")
    parser.add_argument("--session-dir")
    parser.add_argument("--conversation-id")
    parser.add_argument("--workspace")
    args = parser.parse_args()
    session_dir = resolve_session_target(args.session_dir, args.conversation_id, args.workspace)
    if not session_dir:
        print("No Gravitas session found.", file=sys.stderr)
        return 1
    print(json.dumps(resume_context(session_dir), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
