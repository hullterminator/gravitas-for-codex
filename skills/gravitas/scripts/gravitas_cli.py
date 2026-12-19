#!/usr/bin/env python3
"""Unified Gravitas CLI wrapper for Codex skill scripts.

Provides the documented subcommands (`init`, `status`, `resume`, `decide`,
`validators`, `validator`, `repro`, `edge-cases`, `summarize`,
`resolve-failure`, `verify`, `doctor`) directly from the skill directory.
"""
from __future__ import annotations

import argparse
import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from evidence_chain import append_evidence, backfill_anchors, verify_with_anchor
from gravitas_context import summarize_session
from gravitas_policy import decide as policy_decide, policy_record_for_contract
from gravitas_verify import discover_validators, escalation_plan, expand_cases
from impact_graph import build_impact_graph
from session_context import resolve_session_target


def _default_session_dir(
    explicit: str | None,
    workspace: str | None = None,
    conversation_id: str | None = None,
) -> Path:
    resolved = resolve_session_target(explicit, conversation_id, workspace)
    if resolved is None:
        target_desc = f"conversation {conversation_id!r}" if conversation_id else "session directory"
        raise SystemExit(f"No {target_desc} found.")
    return resolved


def _cmd_decide(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="gravitas decide")
    parser.add_argument("--signals", default="{}", help="JSON object of planning signals")
    parser.add_argument("--contract", help="Optional contract.json path")
    args = parser.parse_args(argv)
    signals = json.loads(args.signals)
    if args.contract:
        contract = json.loads(Path(args.contract).read_text(encoding="utf-8"))
        record = policy_record_for_contract(contract, signals)
    else:
        record = policy_decide(signals)
    print(json.dumps(record, indent=2))
    return 0


def _cmd_validators(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="gravitas validators")
    parser.add_argument("--root", default=".")
    parser.add_argument("--changed", nargs="*", default=[])
    parser.add_argument("--depth", default="targeted", choices=["targeted", "impact", "full"])
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    catalog = discover_validators(root)
    graph, _targets = build_impact_graph(root, args.changed) if args.changed else ({}, [])
    related = {
        k: v.get("tests", []) + v.get("callers", []) + v.get("config", [])
        for k, v in graph.items()
    }
    plan = escalation_plan(catalog, verification_depth=args.depth, changed=args.changed, related=related)
    print(json.dumps({"catalog": catalog, "plan": plan}, indent=2))
    return 0


def _cmd_edge_cases(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="gravitas edge-cases")
    parser.add_argument("--seeds", required=True, help="JSON array of seed values")
    args = parser.parse_args(argv)
    seeds = json.loads(args.seeds)
    if not isinstance(seeds, list):
        raise SystemExit("--seeds must be a JSON array")
    print(json.dumps(expand_cases(seeds), indent=2))
    return 0


def _cmd_summarize(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="gravitas summarize")
    parser.add_argument("--session-dir")
    parser.add_argument("--conversation-id")
    parser.add_argument("--workspace")
    args = parser.parse_args(argv)
    session_dir = _default_session_dir(args.session_dir, args.workspace, args.conversation_id)
    print(json.dumps(summarize_session(session_dir), indent=2))
    return 0


def _cmd_resolve_failure(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="gravitas resolve-failure")
    parser.add_argument("--session-dir", required=True)
    parser.add_argument("--fingerprint", required=True)
    parser.add_argument("--reason", required=True)
    parser.add_argument("--file", dest="files", action="append", default=[])
    parser.add_argument("--criterion-id", dest="criterion_ids", action="append", default=[])
    args = parser.parse_args(argv)

    session_dir = Path(args.session_dir).resolve(strict=False)
    if not session_dir.is_dir():
        raise SystemExit(f"Session directory does not exist: {session_dir}")

    resolution_id = f"res-{uuid.uuid4().hex[:12]}"
    timestamp = datetime.now(timezone.utc).isoformat()
    required_reads = args.files if args.files else ["*"]

    record = {
        "source": "failure_resolution",
        "fingerprint": args.fingerprint,
        "resolution_id": resolution_id,
        "reason": args.reason,
        "timestamp": timestamp,
        "required_reads": required_reads,
        "criterion_ids": args.criterion_ids,
    }
    saved = append_evidence(session_dir, record)

    marker = {
        "fingerprint": args.fingerprint,
        "resolved": True,
        "resolution_id": resolution_id,
        "reason": args.reason,
        "timestamp": timestamp,
        "required_reads": required_reads,
        "criterion_ids": args.criterion_ids,
    }
    failures_path = session_dir / "failures.jsonl"
    with open(failures_path, "a", encoding="utf-8") as f:
        f.write(json.dumps(marker) + "\n")

    print(json.dumps({
        "resolution_id": resolution_id,
        "fingerprint": args.fingerprint,
        "event_hash": saved.get("event_hash"),
        "required_reads": required_reads,
        "criterion_ids": args.criterion_ids,
    }, indent=2))
    return 0


def _cmd_verify(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="gravitas verify")
    parser.add_argument("--session-dir")
    parser.add_argument("--conversation-id")
    parser.add_argument("--workspace")
    parser.add_argument("--backfill-anchors", action="store_true")
    args = parser.parse_args(argv)
    session_dir = _default_session_dir(args.session_dir, args.workspace, args.conversation_id)
    if args.backfill_anchors:
        ok, message = backfill_anchors(session_dir)
    else:
        ok, message = verify_with_anchor(session_dir)
    print(json.dumps({"valid": ok, "message": message, "session_dir": str(session_dir)}, indent=2))
    return 0 if ok else 1


def _delegate(module_name: str, argv: list[str]) -> int:
    saved = sys.argv
    try:
        sys.argv = [module_name, *argv]
        mod = __import__(module_name)
        ret = mod.main()
        return int(ret) if isinstance(ret, int) else 0
    finally:
        sys.argv = saved


def _cmd_doctor(argv: list[str]) -> int:
    return _delegate("doctor", argv)


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in ("-h", "--help"):
        print(
            "usage: gravitas_cli.py <subcommand> [args...]\n\n"
            "subcommands: init, status, resume, decide, validators, validator, "
            "repro, edge-cases, summarize, resolve-failure, verify, doctor"
        )
        return 0
    sub, rest = args[0], args[1:]
    if sub == "init":
        return _delegate("init_session", rest)
    if sub == "status":
        return _delegate("session_status", rest)
    if sub == "resume":
        return _delegate("resume_session", rest)
    if sub == "validator":
        return _delegate("validator_runner", rest)
    if sub == "repro":
        return _delegate("repro_runner", rest)
    if sub == "decide":
        return _cmd_decide(rest)
    if sub == "validators":
        return _cmd_validators(rest)
    if sub == "edge-cases":
        return _cmd_edge_cases(rest)
    if sub == "summarize":
        return _cmd_summarize(rest)
    if sub == "resolve-failure":
        return _cmd_resolve_failure(rest)
    if sub == "verify":
        return _cmd_verify(rest)
    if sub == "doctor":
        return _cmd_doctor(rest)
    print(f"Unknown gravitas subcommand: {sub!r}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
