"""Conversation-scoped session lookup shared by Gravitas Codex scripts.

Codex sessions may be keyed by ``CODEX_THREAD_ID`` or an explicit
``--conversation-id`` / ``--session-dir``. When a conversation ID is provided,
the runtime hashes that value for its on-disk directory name so concurrent
conversations cannot select an unrelated session.

Session storage location:
- When a workspace root is active (``--workspace``, git root, or existing
  ``.gravitas/sessions``), sessions live under ``<workspace>/.gravitas/sessions``.
- Otherwise (global chats with no workspace), sessions live under
  ``~/.gravitas/sessions``.
"""
from __future__ import annotations

import hashlib
import os
from datetime import date
from pathlib import Path

#: Default global fallback when no workspace root applies.
SESSION_ROOT = Path.home() / ".gravitas" / "sessions"
SKILL_ROOT = Path(__file__).resolve().parent.parent


def _is_non_project_dir(path: Path) -> bool:
    """True for home, drive roots, Windows OS dirs, or the skill directory."""
    try:
        resolved = path.resolve(strict=False)
    except OSError:
        return True
    if len(resolved.parts) <= 1:
        return True
    if resolved == Path.home().resolve(strict=False):
        return True
    if resolved == SKILL_ROOT.resolve(strict=False):
        return True
    if os.name == "nt":
        for env_key in ("WINDIR", "SystemRoot"):
            raw_sys = os.environ.get(env_key)
            if raw_sys:
                sys_dir = Path(raw_sys).resolve(strict=False)
                if resolved == sys_dir or sys_dir in resolved.parents:
                    return True
    return False


def workspace_root_for_payload(payload: object) -> Path | None:
    """Return the active project workspace root from a payload, if any."""
    if not isinstance(payload, dict):
        return None
    raw_roots = payload.get("workspacePaths") or payload.get("workspace_paths") or []
    if isinstance(raw_roots, list):
        for item in raw_roots:
            if isinstance(item, str) and item.strip():
                candidate = Path(item).resolve(strict=False)
                if not _is_non_project_dir(candidate):
                    return candidate
    raw_cwd = payload.get("cwd")
    if isinstance(raw_cwd, str) and raw_cwd.strip():
        candidate = Path(raw_cwd).resolve(strict=False)
        if candidate.is_dir() and not _is_non_project_dir(candidate):
            return candidate
    return None


def session_root_for_payload(payload: object = None) -> Path:
    """Resolve the ``.gravitas/sessions`` root for a payload."""
    ws = workspace_root_for_payload(payload)
    if ws is not None:
        return ws / ".gravitas" / "sessions"
    return SESSION_ROOT


def resolve_cli_session_root(workspace: str | Path | None = None) -> Path:
    """Resolve ``.gravitas/sessions`` for CLI tools invoked by the agent/user."""
    if workspace:
        return Path(workspace).resolve(strict=False) / ".gravitas" / "sessions"
    cwd = Path.cwd().resolve(strict=False)
    if not _is_non_project_dir(cwd) and (
        (cwd / ".gravitas" / "sessions").is_dir() or (cwd / ".git").exists()
    ):
        return cwd / ".gravitas" / "sessions"
    return SESSION_ROOT


def session_workspace_from_dir(session_dir: Path) -> Path | None:
    """If ``session_dir`` sits at ``<workspace>/.gravitas/sessions/<id>``, return ``<workspace>``."""
    resolved = session_dir.resolve(strict=False)
    if resolved.parent.name == "sessions" and resolved.parent.parent.name == ".gravitas":
        candidate = resolved.parent.parent.parent
        if candidate != Path.home().resolve(strict=False) and not _is_non_project_dir(candidate):
            return candidate
    return None


def conversation_key(payload: object) -> str | None:
    """Return a stable, filesystem-safe key for a conversation/thread ID."""
    raw = None
    if isinstance(payload, dict):
        raw = (
            payload.get("conversationId")
            or payload.get("conversation_id")
            or payload.get("threadId")
            or payload.get("thread_id")
        )
    if not raw:
        raw = os.environ.get("CODEX_THREAD_ID")
    if not isinstance(raw, str) or not raw:
        return None
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]
    return f"conversation-{digest}"


def expected_session_dir(payload: object) -> Path | None:
    """Return the deterministic session directory path for a conversation payload."""
    key = conversation_key(payload)
    if not key:
        return None
    return session_root_for_payload(payload) / key


def session_dir_for_payload(payload: object, *, create: bool = False) -> Path | None:
    """Resolve a conversation-scoped session, falling back only for legacy input."""
    session_root = session_root_for_payload(payload)
    key = conversation_key(payload)
    if key:
        candidate = session_root / key
        if session_root != SESSION_ROOT:
            global_candidate = SESSION_ROOT / key
            if not candidate.is_dir() and global_candidate.is_dir():
                return global_candidate
            if not (candidate / "contract.json").exists() and (global_candidate / "contract.json").exists():
                return global_candidate
        if create:
            candidate.mkdir(parents=True, exist_ok=True)
        return candidate if candidate.is_dir() else None

    if not session_root.exists():
        if not create:
            return None
        key = f"legacy-{date.today().isoformat()}"
        candidate = session_root / key
        candidate.mkdir(parents=True, exist_ok=True)
        return candidate

    sessions = sorted(
        (path for path in session_root.iterdir() if path.is_dir()),
        key=lambda path: path.stat().st_mtime,
        reverse=True,
    )
    if sessions:
        return sessions[0]
    if create:
        candidate = session_root / f"legacy-{date.today().isoformat()}"
        candidate.mkdir(parents=True, exist_ok=True)
        return candidate
    return None


def resolve_session_target(
    session_dir: str | Path | None = None,
    conversation_id: str | None = None,
    workspace: str | Path | None = None,
) -> Path | None:
    """Resolve an explicit session dir, conversation ID, or newest workspace session."""
    if session_dir:
        return Path(session_dir).resolve(strict=False)
    root = resolve_cli_session_root(workspace)
    effective_id = conversation_id or os.environ.get("CODEX_THREAD_ID")
    if effective_id:
        key = conversation_key({"conversationId": effective_id})
        if key:
            ws_candidate = root / key
            if (ws_candidate / "contract.json").exists() or ws_candidate.is_dir():
                return ws_candidate
            global_candidate = SESSION_ROOT / key
            if (global_candidate / "contract.json").exists() or global_candidate.is_dir():
                return global_candidate
            return None
    if not root.exists():
        return None
    sessions = [path for path in root.iterdir() if path.is_dir()]
    return max(sessions, key=lambda path: path.stat().st_mtime) if sessions else None
