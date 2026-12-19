"""Verification tests for gravitas-codex."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CLI_PATH = REPO_ROOT / "skills" / "gravitas" / "scripts" / "gravitas_cli.py"


class GravitasCodexTests(unittest.TestCase):
    def test_required_files_exist(self) -> None:
        required = [
            REPO_ROOT / "README.md",
            REPO_ROOT / "AGENTS.md",
            REPO_ROOT / "install.ps1",
            REPO_ROOT / "install.sh",
            REPO_ROOT / "skills" / "gravitas" / "SKILL.md",
            REPO_ROOT / "skills" / "gravitas" / "agents" / "openai.yaml",
            REPO_ROOT / "skills" / "gravitas" / "schemas" / "contract.json",
            REPO_ROOT / "skills" / "gravitas-highstakes" / "SKILL.md",
            REPO_ROOT / "skills" / "gravitas-highstakes" / "agents" / "openai.yaml",
            CLI_PATH,
        ]
        for path in required:
            self.assertTrue(path.is_file(), f"Missing required file: {path}")

    def test_openai_yaml_conventions(self) -> None:
        for skill, token in [("gravitas", "$gravitas"), ("gravitas-highstakes", "$gravitas-highstakes")]:
            yaml_text = (REPO_ROOT / "skills" / skill / "agents" / "openai.yaml").read_text(encoding="utf-8")
            self.assertIn("display_name:", yaml_text)
            self.assertIn("default_prompt:", yaml_text)
            self.assertIn(token, yaml_text)
            self.assertIn("allow_implicit_invocation: true", yaml_text)

    def test_doctor_and_decide(self) -> None:
        doctor = subprocess.run(
            [sys.executable, str(CLI_PATH), "doctor"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(doctor.returncode, 0, doctor.stderr)
        doc_json = json.loads(doctor.stdout)
        self.assertTrue(doc_json["gravitas_core_detected"])
        self.assertIsNotNone(doc_json["cli_entrypoint"])

        decide = subprocess.run(
            [sys.executable, str(CLI_PATH), "decide", "--signals", '{"files": 3, "shared": true}'],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(decide.returncode, 0, decide.stderr)
        dec_json = json.loads(decide.stdout)
        self.assertIn("planning", dec_json)

    def test_init_validator_status_verify_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            contract_path = ws / "contract.json"
            session_dir = ws / ".gravitas" / "sessions" / "test-codex-session"
            contract = {
                "mode": "implement",
                "objective": "verify codex gravitas roundtrip",
                "acceptance_criteria": [
                    {"id": "AC1", "statement": "smoke command passes", "validators": ["smoke"]}
                ],
                "validators": [
                    {"id": "smoke", "command": [sys.executable, "-c", "print('ok')"], "criterion_ids": ["AC1"]}
                ],
                "allowed_write_scope": [str(ws)],
            }
            contract_path.write_text(json.dumps(contract), encoding="utf-8")

            env = dict(os.environ)
            env.pop("CODEX_THREAD_ID", None)

            init_res = subprocess.run(
                [sys.executable, str(CLI_PATH), "init", "--session-dir", str(session_dir), "--contract", str(contract_path)],
                capture_output=True,
                text=True,
                env=env,
                check=False,
            )
            self.assertEqual(init_res.returncode, 0, init_res.stderr)

            val_res = subprocess.run(
                [
                    sys.executable,
                    str(CLI_PATH),
                    "validator",
                    "--session-dir",
                    str(session_dir),
                    "--validator-id",
                    "smoke",
                    "--criterion-id",
                    "AC1",
                    "--cwd",
                    str(ws),
                    "--",
                    sys.executable,
                    "-c",
                    "print('ok')",
                ],
                capture_output=True,
                text=True,
                env=env,
                check=False,
            )
            self.assertEqual(val_res.returncode, 0, val_res.stderr)

            verify_res = subprocess.run(
                [sys.executable, str(CLI_PATH), "verify", "--session-dir", str(session_dir)],
                capture_output=True,
                text=True,
                env=env,
                check=False,
            )
            self.assertEqual(verify_res.returncode, 0, verify_res.stderr)
            self.assertTrue(json.loads(verify_res.stdout)["valid"])

            notify_cli = REPO_ROOT / "skills" / "gravitas" / "scripts" / "codex_notify_check.py"
            notify_ok = subprocess.run(
                [sys.executable, str(notify_cli), "--session-dir", str(session_dir), "--strict"],
                capture_output=True,
                text=True,
                env=env,
                check=False,
            )
            self.assertEqual(notify_ok.returncode, 0, notify_ok.stderr)
            self.assertTrue(json.loads(notify_ok.stdout)["ok"])

    def test_hardening_assets_and_notify_incomplete(self) -> None:
        rules_path = REPO_ROOT / "rules" / "gravitas.rules"
        hook_path = REPO_ROOT / "templates" / "pre-commit"
        notify_cli = REPO_ROOT / "skills" / "gravitas" / "scripts" / "codex_notify_check.py"
        self.assertTrue(rules_path.is_file())
        self.assertTrue(hook_path.is_file())
        self.assertIn("prefix_rule(", rules_path.read_text(encoding="utf-8"))
        self.assertIn("codex_notify_check.py", hook_path.read_text(encoding="utf-8"))

        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            contract_path = ws / "contract.json"
            session_dir = ws / ".gravitas" / "sessions" / "incomplete-session"
            contract = {
                "mode": "implement",
                "objective": "incomplete check",
                "acceptance_criteria": [
                    {"id": "AC1", "statement": "unverified criterion", "validators": ["smoke"]}
                ],
                "validators": [
                    {"id": "smoke", "command": [sys.executable, "-c", "print('ok')"], "criterion_ids": ["AC1"]}
                ],
            }
            contract_path.write_text(json.dumps(contract), encoding="utf-8")
            env = dict(os.environ)
            env.pop("CODEX_THREAD_ID", None)
            init_res = subprocess.run(
                [sys.executable, str(CLI_PATH), "init", "--session-dir", str(session_dir), "--contract", str(contract_path)],
                capture_output=True,
                text=True,
                env=env,
                check=False,
            )
            self.assertEqual(init_res.returncode, 0, init_res.stderr)

            notify_fail = subprocess.run(
                [sys.executable, str(notify_cli), "--session-dir", str(session_dir), "--strict"],
                capture_output=True,
                text=True,
                env=env,
                check=False,
            )
            self.assertEqual(notify_fail.returncode, 1)
            payload = json.loads(notify_fail.stdout)
            self.assertFalse(payload["ok"])
            self.assertEqual(payload["pending_criteria"], ["AC1"])


if __name__ == "__main__":
    unittest.main()
