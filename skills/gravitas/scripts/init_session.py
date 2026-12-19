#!/usr/bin/env python3
"""Gravitas session initializer.

Creates a session directory with:
- contract.json from the provided task contract
- state.json with initial state
- empty evidence.jsonl and failures.jsonl
- coverage.json

Usage: python init_session.py --contract contract.json [--conversation-id ID] [--session-dir DIR]
"""
from __future__ import annotations

import argparse
import base64
import binascii
import json
import re
import sys
from datetime import date, datetime, timezone
from pathlib import Path

from gravitas_policy import MODE_ALIASES, MODES
from session_context import conversation_key, resolve_cli_session_root


def criterion_ids(contract: dict) -> list[str]:
    result = []
    for index, criterion in enumerate(contract.get("acceptance_criteria", []), 1):
        result.append(criterion.get("id") if isinstance(criterion, dict) and criterion.get("id") else f"AC{index}")
    return result


def validate_contract(contract: object, parser: argparse.ArgumentParser) -> dict:
    if not isinstance(contract, dict):
        parser.error("contract must be a JSON object")
    mode = contract.get("mode")
    if mode not in MODES and mode not in MODE_ALIASES:
        parser.error(f"unknown mode {mode!r}; valid modes: {sorted(MODES)} and aliases: {sorted(MODE_ALIASES)}")
    if not isinstance(contract.get("objective"), str) or not contract["objective"].strip():
        parser.error("contract objective must be a non-empty string")
    if "acceptance_criteria" in contract and not isinstance(contract["acceptance_criteria"], list):
        parser.error("contract acceptance_criteria must be a list")
    if "allowed_write_scope" in contract:
        scope = contract["allowed_write_scope"]
        if not isinstance(scope, list):
            parser.error("contract allowed_write_scope must be a list")
        for entry in scope:
            if not isinstance(entry, str) or not entry.strip():
                parser.error("contract allowed_write_scope entries must be non-empty strings")
            if entry.strip() in {"*", "**"}:
                parser.error("contract allowed_write_scope must not contain wildcard '*'")
    if "validators" in contract:
        validators = contract["validators"]
        if not isinstance(validators, list):
            parser.error("contract validators must be a list")
        for idx, entry in enumerate(validators):
            if not isinstance(entry, dict):
                parser.error(f"contract validators[{idx}] must be an object")
            cmd = entry.get("command")
            if not isinstance(cmd, list) or not cmd or not all(isinstance(part, str) and part for part in cmd):
                parser.error(
                    f"contract validators[{idx}].command must be a non-empty list of strings"
                )
    return contract


def main():
    parser = argparse.ArgumentParser(description="Initialize a Gravitas session")
    parser.add_argument("--contract", help="Path to task contract JSON file (or '-' for stdin)")
    parser.add_argument("--task-id", help="Optional task ID (auto-generated if not provided)")
    parser.add_argument("--conversation-id", help="Antigravity conversation ID for isolated native-hook sessions")
    parser.add_argument("--session-dir", help="Explicit target session directory path")
    parser.add_argument("--workspace", help="Explicit workspace root for resolving .gravitas/sessions")
    parser.add_argument("--contract-json", help="Task contract as inline JSON string (or '-' for stdin)")
    parser.add_argument("--contract-base64", help="Task contract as base64-encoded UTF-8 JSON")
    parser.add_argument("--contract-stdin", action="store_true", help="Read task contract JSON from stdin")
    args = parser.parse_args()

    try:
        if args.contract:
            if args.contract == "-":
                contract = json.load(sys.stdin)
            else:
                with open(args.contract, encoding="utf-8") as f:
                    contract = json.load(f)
        elif args.contract_base64:
            decoded = base64.b64decode("".join(args.contract_base64.split()), validate=True).decode("utf-8")
            contract = json.loads(decoded)
        elif args.contract_stdin or args.contract_json == "-":
            contract = json.load(sys.stdin)
        elif args.contract_json:
            contract = json.loads(args.contract_json)
        elif (
            args.session_dir
            and (Path(args.session_dir).resolve(strict=False) / "contract.json").exists()
            and not (Path(args.session_dir).resolve(strict=False) / "state.json").exists()
        ):
            with open(Path(args.session_dir).resolve(strict=False) / "contract.json", encoding="utf-8") as f:
                contract = json.load(f)
        else:
            contract = {
                "mode": "implement",
                "objective": "Task objective not specified",
                "acceptance_criteria": [],
                "budget": "balanced",
            }
    except (OSError, json.JSONDecodeError, UnicodeDecodeError, binascii.Error, ValueError) as error:
        parser.error(f"could not load contract: {error}")
    contract = validate_contract(contract, parser)

    task_id = args.task_id or contract.get("task_id")
    if not task_id:
        obj_slug = contract.get("objective", "task")[:30].lower()
        obj_slug = "".join(c if c.isalnum() else "-" for c in obj_slug).strip("-") or "task"
        task_id = f"{obj_slug}-{date.today().isoformat()}"
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}", task_id) or task_id in {".", ".."}:
        parser.error("task ID must be 1-128 characters using letters, numbers, dot, underscore, or hyphen")

    session_key = conversation_key({"conversationId": args.conversation_id}) or task_id
    contract["session_key"] = session_key
    if args.session_dir:
        session_dir = Path(args.session_dir).resolve(strict=False)
    else:
        session_dir = resolve_cli_session_root(args.workspace) / session_key
    session_dir.mkdir(parents=True, exist_ok=True)

    with open(session_dir / "contract.json", "w", encoding="utf-8") as f:
        json.dump(contract, f, indent=2)

    initial_state = {
        "task_id": task_id,
        "session_key": session_key,
        "contract": "./contract.json",
        "phase": "recon",
        "completed_criteria": [],
        "pending_criteria": criterion_ids(contract),
        "files_touched": [],
        "known_failures": [],
        "read_files": [],
        "background_tasks": [],
        "impact_graph": {},
        "last_successful_action": None,
        "next_action": "Begin reconnaissance",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "last_updated": datetime.now(timezone.utc).isoformat(),
    }
    with open(session_dir / "state.json", "w", encoding="utf-8") as f:
        json.dump(initial_state, f, indent=2)

    (session_dir / "evidence.jsonl").touch()
    (session_dir / "failures.jsonl").touch()
    with open(session_dir / "coverage.json", "w", encoding="utf-8") as f:
        json.dump({criterion: "PENDING" for criterion in criterion_ids(contract)}, f, indent=2)

    result = {
        "session_id": session_key,
        "session_dir": str(session_dir),
        "mode": contract.get("mode", "implement"),
        "criteria_count": len(contract.get("acceptance_criteria", [])),
        "budget": contract.get("budget", "balanced"),
    }
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
