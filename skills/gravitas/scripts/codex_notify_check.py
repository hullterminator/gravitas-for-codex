#!/usr/bin/env python3
"""Read-only Codex `notify` (turn-ended) checker for GRAVITAS sessions.

Checks the active GRAVITAS session (resolved from --session-dir, --workspace,
or CODEX_THREAD_ID) and prints a concise JSON status summary including any
unsatisfied acceptance criteria, unresolved failures, or ledger integrity issues.

Intended to be chained from Codex config.toml `notify = [...]`. Never mutates
repository state or session files.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from evidence_chain import verify_with_anchor
from session_context import resolve_session_target


def check_session(session_dir: Path) -> dict:
    contract_path = session_dir / "contract.json"
    if not contract_path.is_file():
        return {"session_dir": str(session_dir), "status": "no_contract", "ok": True}

    contract = json.loads(contract_path.read_text(encoding="utf-8"))
    chain_ok, chain_msg = verify_with_anchor(session_dir)

    criteria_ids: list[str] = []
    for idx, item in enumerate(contract.get("acceptance_criteria", []), 1):
        if isinstance(item, dict) and item.get("id"):
            criteria_ids.append(str(item["id"]))
        else:
            criteria_ids.append(f"AC{idx}")

    passed: set[str] = set()
    evidence_path = session_dir / "evidence.jsonl"
    if evidence_path.is_file():
        for line in evidence_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            if rec.get("verdict") == "PASS":
                for cid in rec.get("criterion_ids") or []:
                    passed.add(str(cid))

    pending = [cid for cid in criteria_ids if cid not in passed]
    ok = bool(chain_ok) and not pending
    return {
        "session_dir": str(session_dir),
        "status": "ok" if ok else "incomplete",
        "ok": ok,
        "chain_valid": chain_ok,
        "chain_message": chain_msg,
        "satisfied_criteria": sorted(passed),
        "pending_criteria": pending,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check GRAVITAS session status on Codex turn-ended")
    parser.add_argument("--session-dir")
    parser.add_argument("--conversation-id")
    parser.add_argument("--workspace")
    parser.add_argument("--strict", action="store_true", help="Exit 1 when incomplete or chain invalid")
    args, _unknown = parser.parse_known_args(argv)

    session_dir = resolve_session_target(args.session_dir, args.conversation_id, args.workspace)
    if session_dir is None:
        print(json.dumps({"status": "no_session", "ok": True}))
        return 0

    result = check_session(session_dir)
    print(json.dumps(result))
    if not result["ok"]:
        msg = (
            f"[GRAVITAS] Session incomplete: pending={result['pending_criteria']} "
            f"chain_valid={result['chain_valid']}"
        )
        print(msg, file=sys.stderr)
        return 1 if args.strict else 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
