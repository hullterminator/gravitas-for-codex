#!/usr/bin/env python3
"""Gravitas session status reporter.

Shows current session state, evidence coverage, and pending criteria.

Usage: python session_status.py [--session-dir PATH]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from evidence_chain import active_failures, resolution_records, verify_with_anchor
from gravitas_action import READ_TOOLS, canonical_tool
from gravitas_evidence import (
    criterion_states,
    declared_validator_pass,
    is_fresh,
    latest_validator_results,
)
from gravitas_policy import READ_ONLY_MODES, normalize_mode
from session_context import resolve_cli_session_root, resolve_session_target


def find_session_dir(workspace: str | None = None) -> Path | None:
    gravitas_dir = resolve_cli_session_root(workspace)
    if not gravitas_dir.exists():
        return None
    sessions = sorted(
        [p for p in gravitas_dir.iterdir() if p.is_dir()],
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    return sessions[0] if sessions else None


def load_jsonl(path: Path) -> list:
    if not path.exists():
        return []
    entries = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    entries.append(json.loads(line))
                except json.JSONDecodeError:
                    pass
    return entries


def main():
    parser = argparse.ArgumentParser(description="Show Gravitas session status")
    parser.add_argument("--session-dir", help="Explicit session directory path")
    parser.add_argument("--conversation-id", help="Antigravity conversation ID")
    parser.add_argument("--workspace", help="Explicit workspace root")
    args = parser.parse_args()

    session_dir = resolve_session_target(args.session_dir, args.conversation_id, args.workspace)
    if not session_dir:
        print("No active Gravitas session found.")
        sys.exit(0)

    state_path = session_dir / "state.json"
    state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {}
    contract_path = session_dir / "contract.json"
    contract = json.loads(contract_path.read_text(encoding="utf-8")) if contract_path.exists() else {}
    evidence = load_jsonl(session_dir / "evidence.jsonl")
    failures = load_jsonl(session_dir / "failures.jsonl")

    states = criterion_states(contract, evidence)
    passed = [cid for cid, info in states.items() if info["status"] == "PASS"]
    pending = [cid for cid, info in states.items() if info["status"] != "PASS"]
    resolutions = resolution_records(evidence)
    unresolved = active_failures(failures, resolutions)
    unresolved_non_read = [
        f for f in unresolved
        if canonical_tool(str(f.get("tool", ""))) not in READ_TOOLS
    ]

    print(f"Session: {session_dir.name}")
    print(f"Dir:     {session_dir}")
    print(f"Mode:    {contract.get('mode', 'uninitialized' if not contract else 'unknown')}")
    print(f"Phase:   {state.get('phase', 'unknown')}")
    print(f"Budget:  {contract.get('budget', 'balanced')}")
    print()
    print(f"Acceptance Criteria: {len(passed)}/{len(states)} satisfied")
    for cid, info in states.items():
        mark = "PASS" if info["status"] == "PASS" else info["status"]
        print(f"  [{mark}] {cid}: {info['statement']}")
    print()
    if state.get("files_touched"):
        print(f"Files touched: {len(state['files_touched'])}")
        for f in state["files_touched"]:
            print(f"  - {f}")
    if unresolved:
        print(f"\nKnown failures: {len(unresolved)}")
        for f in unresolved:
            print(f"  - {f.get('approach', f.get('tool', 'unknown'))}: {f.get('reason', f.get('error', ''))[:80]}")
    print()
    if not contract:
        print("Status: No contract initialized.")
        return

    mode = normalize_mode(contract.get("mode", "implement"))
    declared_validators = {
        validator.get("id"): validator
        for validator in contract.get("validators", [])
        if isinstance(validator, dict) and isinstance(validator.get("id"), str)
    }
    required_validators = contract.get("required_validators", [])
    is_read_only_unvalidated = (
        mode in READ_ONLY_MODES
        and not declared_validators
        and not required_validators
    )
    chain_valid, chain_reason = verify_with_anchor(session_dir)
    latest = latest_validator_results(evidence)
    missing_validators = [
        validator_id for validator_id, validator in declared_validators.items()
        if validator_id not in latest
        or not declared_validator_pass(latest[validator_id], validator)
        or not is_fresh(latest[validator_id], evidence)
    ]

    if pending:
        print(f"Next action: {state.get('next_action', 'Satisfy remaining criteria')}")
    elif not is_read_only_unvalidated and not contract.get("acceptance_criteria"):
        print("Next action: Contract declares no acceptance criteria.")
    elif not chain_valid:
        print(f"Next action: Evidence chain needs repair ({chain_reason})")
    elif not is_read_only_unvalidated and missing_validators:
        print("Next action: Run required validators: " + ", ".join(missing_validators))
    elif unresolved_non_read:
        print(f"Next action: Resolve {len(unresolved_non_read)} unresolved failure(s) before completion gate.")
    else:
        print("All criteria satisfied. Ready for completion gate.")


if __name__ == "__main__":
    main()
