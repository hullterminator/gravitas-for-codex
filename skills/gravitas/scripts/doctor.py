#!/usr/bin/env python3
"""Report GRAVITAS for Codex installation and runtime discovery state."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
from pathlib import Path


def sha256(path: Path) -> str | None:
    if not path.is_file():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    scripts_dir = Path(__file__).resolve().parent
    skill_root = scripts_dir.parent
    codex_home = Path(os.environ.get("CODEX_HOME") or (Path.home() / ".codex")).resolve(strict=False)
    installed_skill = codex_home / "skills" / "gravitas"
    installed_highstakes = codex_home / "skills" / "gravitas-highstakes"
    agents_md = codex_home / "AGENTS.md"

    result = {
        "gravitas_core_detected": (skill_root / "SKILL.md").is_file(),
        "core_path": str(skill_root),
        "canonical_skill_sha256": sha256(skill_root / "SKILL.md"),
        "codex_cli_detected": shutil.which("codex") is not None,
        "codex_home": str(codex_home),
        "installed_gravitas_skill": (installed_skill / "SKILL.md").is_file(),
        "installed_highstakes_skill": (installed_highstakes / "SKILL.md").is_file(),
        "global_agents_md_present": agents_md.is_file(),
        "cli_entrypoint": str(scripts_dir / "gravitas_cli.py") if (scripts_dir / "gravitas_cli.py").is_file() else None,
        "validator_runner": str(scripts_dir / "validator_runner.py") if (scripts_dir / "validator_runner.py").is_file() else None,
        "runtime_mode": "codex-cli-discipline (skill + AGENTS.md + CLI/validator_runner; no PreToolUse/Stop hooks)",
    }
    print(json.dumps(result, indent=2))
    return 0 if result["gravitas_core_detected"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
