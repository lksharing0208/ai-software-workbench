#!/usr/bin/env python3
"""Safe handoff state primitives shared by interactive and automated workflows.

Python 3.9+, standard library only. This module does not execute model or CLI work.
"""
from __future__ import annotations

import contextlib
import copy
import hashlib
import json
import os
import re
import tempfile
import time
from pathlib import Path
from typing import Any, Iterator, Optional


class HandoffStateError(RuntimeError):
    """Base error for handoff state operations."""


class HandoffConflictError(HandoffStateError):
    """Raised when a compare-and-swap precondition does not match."""


class HandoffValidationError(HandoffStateError):
    """Raised when a state patch violates the state contract."""


_ALLOWED_PATCH_FIELDS = {
    "title", "stage", "task_status", "gate_status", "artifacts", "validation",
    "last_hop", "next_hop", "frozen_decisions", "repos", "retry_control",
    "vertical_domain",
}
_PROTECTED_PATCH_FIELDS = {
    "writer_lease", "authorization", "review_policy", "handoff", "schema_version",
    "task_id", "project", "mode", "risk_level",
}
_IDENTITY_FIELDS = {
    "runtime_model_id", "resolved_model_id", "identity_verified", "identity_status",
    "identity_source", "identity_evidence_sha256", "run_id", "session_id",
}
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_TASK_ID_RE = re.compile(r"^TASK-[0-9]{8}-[A-Z0-9-]+$")


def canonical_json_bytes(value: Any) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def read_json(path: Path, *, missing: Any = None) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return missing
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise HandoffValidationError(f"Invalid JSON state file: {path}: {exc}") from exc


def read_state_with_sha(path: Path) -> tuple[dict[str, Any], str]:
    try:
        raw = path.read_bytes()
    except FileNotFoundError as exc:
        raise HandoffValidationError(f"State file does not exist: {path}") from exc
    try:
        value = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise HandoffValidationError(f"Invalid state JSON: {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise HandoffValidationError(f"State root must be a JSON object: {path}")
    return value, sha256_bytes(raw)


def atomic_write_bytes(path: Path, content: bytes) -> None:
    """Write in the same directory and atomically replace the target."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    temp_path = Path(temp_name)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_path, path)
        if os.name != "nt":
            try:
                dir_fd = os.open(str(path.parent), os.O_RDONLY)
                try:
                    os.fsync(dir_fd)
                finally:
                    os.close(dir_fd)
            except OSError:
                pass
    finally:
        try:
            temp_path.unlink(missing_ok=True)
        except OSError:
            pass


def atomic_write_text(path: Path, content: str) -> None:
    atomic_write_bytes(path, content.encode("utf-8"))


def atomic_write_json(path: Path, value: Any) -> None:
    atomic_write_bytes(path, canonical_json_bytes(value))


@contextlib.contextmanager
def exclusive_file_lock(lock_path: Path, timeout_seconds: float = 10.0) -> Iterator[None]:
    """Cross-process advisory lock for one local filesystem/worktree."""
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    handle = lock_path.open("a+b")
    try:
        handle.seek(0, os.SEEK_END)
        if handle.tell() == 0:
            handle.write(b"\0")
            handle.flush()
        start = time.monotonic()
        acquired = False
        if os.name == "nt":
            import msvcrt
            while time.monotonic() - start < timeout_seconds:
                try:
                    handle.seek(0)
                    msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                    acquired = True
                    break
                except OSError:
                    time.sleep(0.05)
        else:
            import fcntl
            while time.monotonic() - start < timeout_seconds:
                try:
                    fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                    acquired = True
                    break
                except BlockingIOError:
                    time.sleep(0.05)
        if not acquired:
            raise HandoffConflictError(f"Timed out acquiring state lock: {lock_path}")
        try:
            yield
        finally:
            if os.name == "nt":
                import msvcrt
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
    finally:
        handle.close()


def _resolve_handoffs(project_root: Path, handoff_root: Optional[Path] = None) -> Path:
    root = Path(project_root).resolve()
    candidate = root / "handoffs" if handoff_root is None else Path(handoff_root)
    resolved = (candidate if candidate.is_absolute() else root / candidate).resolve()
    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise HandoffValidationError("handoff_root must resolve inside project_root") from exc
    return resolved


def _display_state_path(project_root: Path, handoffs: Path, task_id: str) -> str:
    try:
        prefix = handoffs.relative_to(project_root).as_posix()
    except ValueError:
        prefix = handoffs.as_posix()
    return f"{prefix}/{task_id}/state.json"


def _validate_task_id(task_id: str) -> None:
    if not isinstance(task_id, str) or not _TASK_ID_RE.fullmatch(task_id):
        raise HandoffValidationError("task_id must match TASK-YYYYMMDD-TOPIC")


def _read_active_pointer(path: Path) -> dict[str, Any]:
    value = read_json(path, missing={"active_task_id": None, "state_path": None})
    if not isinstance(value, dict) or "active_task_id" not in value:
        raise HandoffValidationError(f"ACTIVE_TASK must be a JSON object with active_task_id: {path}")
    active_id = value.get("active_task_id")
    if active_id in (None, ""):
        value["active_task_id"] = None
    else:
        _validate_task_id(active_id)
    return value


def initialize_state_if_absent(
    project_root: Path, task_id: str, state: dict[str, Any], *,
    handoff_root: Optional[Path] = None,
) -> bool:
    """Create state once; never rebuild it or steal another task's active pointer."""
    _validate_task_id(task_id)
    handoffs = _resolve_handoffs(project_root, handoff_root)
    state_path = handoffs / task_id / "state.json"
    active_path = handoffs / "ACTIVE_TASK.json"
    with exclusive_file_lock(handoffs / ".state.lock"):
        if state_path.exists():
            return False
        pointer = _read_active_pointer(active_path)
        current_id = pointer.get("active_task_id")
        if current_id not in (None, "") and not isinstance(current_id, str):
            raise HandoffValidationError("ACTIVE_TASK.active_task_id must be a string or null")
        if current_id not in (None, "") and not (handoffs / current_id / "state.json").is_file():
            raise HandoffValidationError(f"ACTIVE_TASK points to a missing task state: {current_id}")
        initial = copy.deepcopy(state)
        initial.setdefault("handoff", {})
        initial["handoff"].setdefault("state_revision", 1)
        initial["handoff"].setdefault("previous_state_sha", None)
        atomic_write_json(state_path, initial)
        if initial.get("task_status") not in {"COMPLETED", "CANCELLED"} and current_id in (None, ""):
            try:
                atomic_write_json(active_path, {
                    "active_task_id": task_id,
                    "state_path": _display_state_path(project_root, handoffs, task_id),
                    "updated_at": initial.get("updated_at"),
                })
            except BaseException:
                try:
                    state_path.unlink(missing_ok=True)
                except OSError as rollback_error:
                    raise HandoffStateError(
                        f"ACTIVE_TASK initialization failed and new state rollback failed: {state_path}"
                    ) from rollback_error
                raise
        return True


def _deep_merge(target: dict[str, Any], patch: dict[str, Any]) -> dict[str, Any]:
    result = copy.deepcopy(target)
    for key, value in patch.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = copy.deepcopy(value)
    return result


def _validate_patch(patch: dict[str, Any]) -> None:
    if not isinstance(patch, dict) or not patch:
        raise HandoffValidationError("State patch must be a non-empty JSON object")
    forbidden = set(patch) & _PROTECTED_PATCH_FIELDS
    if forbidden:
        raise HandoffValidationError(f"Protected state fields require dedicated operations: {sorted(forbidden)}")
    unsupported = set(patch) - _ALLOWED_PATCH_FIELDS
    if unsupported:
        raise HandoffValidationError(f"Unsupported state patch fields: {sorted(unsupported)}")
    repos_patch = patch.get("repos")
    if isinstance(repos_patch, dict):
        for repo_name, repo_patch in repos_patch.items():
            if isinstance(repo_patch, dict) and "sha" in repo_patch:
                raise HandoffValidationError(f"Frozen repository SHA cannot be changed by an ordinary patch: {repo_name}")
    for hop_name in ("last_hop", "next_hop"):
        hop = patch.get(hop_name)
        if isinstance(hop, dict):
            fields = set(hop) & _IDENTITY_FIELDS
            if fields:
                raise HandoffValidationError(
                    f"Identity fields require the trusted provider/runtime identity adapter: {sorted(fields)}"
                )


def patch_state(
    project_root: Path, task_id: str, patch: dict[str, Any], *,
    expected_state_revision: int, expected_state_sha: str,
    expected_active_task_id: Any = ..., new_active_task_id: Any = ...,
    handoff_root: Optional[Path] = None,
) -> tuple[dict[str, Any], str]:
    """CAS field patch; preserves unknown fields and leaves ACTIVE_TASK untouched by default."""
    _validate_patch(patch)
    if expected_state_revision < 1 or not _SHA256_RE.fullmatch(expected_state_sha):
        raise HandoffValidationError("A positive expected revision and 64-character state SHA-256 are required")
    if (expected_active_task_id is ...) != (new_active_task_id is ...):
        raise HandoffValidationError("ACTIVE_TASK CAS requires both expected_active_task_id and new_active_task_id")
    _validate_task_id(task_id)
    if new_active_task_id not in (..., None):
        _validate_task_id(new_active_task_id)

    handoffs = _resolve_handoffs(project_root, handoff_root)
    state_path = handoffs / task_id / "state.json"
    active_path = handoffs / "ACTIVE_TASK.json"
    with exclusive_file_lock(handoffs / ".state.lock"):
        state, current_sha = read_state_with_sha(state_path)
        current_revision = state.get("handoff", {}).get("state_revision", 1)
        if current_revision != expected_state_revision:
            raise HandoffConflictError(f"State revision conflict: expected {expected_state_revision}, found {current_revision}")
        if current_sha != expected_state_sha:
            raise HandoffConflictError("State SHA conflict: state changed since it was read")

        pointer = None
        if expected_active_task_id is not ...:
            pointer = _read_active_pointer(active_path)
            current_id = pointer.get("active_task_id")
            if current_id != expected_active_task_id:
                raise HandoffConflictError(f"ACTIVE_TASK conflict: expected {expected_active_task_id!r}, found {current_id!r}")
        elif patch.get("task_status") in {"COMPLETED", "CANCELLED"}:
            pointer = _read_active_pointer(active_path)
            if pointer.get("active_task_id") == task_id:
                raise HandoffValidationError("Completing the active task requires an explicit ACTIVE_TASK CAS clear or switch")

        updated = _deep_merge(state, patch)
        if new_active_task_id is not ...:
            current_id = pointer.get("active_task_id") if pointer else None
            if new_active_task_id == task_id and updated.get("task_status") in {"COMPLETED", "CANCELLED"}:
                raise HandoffValidationError("Cannot activate a terminal task")
            if new_active_task_id not in (None, task_id, current_id):
                target_path = handoffs / str(new_active_task_id) / "state.json"
                if not target_path.is_file():
                    raise HandoffValidationError(f"Cannot activate missing task state: {new_active_task_id}")
                target = read_json(target_path)
                if target.get("task_status") in {"COMPLETED", "CANCELLED"}:
                    raise HandoffValidationError(f"Cannot activate terminal task: {new_active_task_id}")
            if current_id == task_id and new_active_task_id != current_id:
                if updated.get("task_status") not in {"PAUSED", "COMPLETED", "CANCELLED", "FAILED"}:
                    raise HandoffConflictError("Current active task must be paused or terminal before switching ACTIVE_TASK")
            elif current_id not in (None, task_id) and new_active_task_id != current_id:
                old = read_json(handoffs / str(current_id) / "state.json", missing={})
                if old.get("task_status") not in {"PAUSED", "COMPLETED", "CANCELLED", "FAILED"}:
                    raise HandoffConflictError("Current active task must be paused or terminal before switching ACTIVE_TASK")
            if new_active_task_id is None and updated.get("task_status") not in {"PAUSED", "COMPLETED", "CANCELLED", "FAILED"}:
                raise HandoffValidationError("ACTIVE_TASK can only be cleared for a paused or terminal task")

        previous_sha = current_sha
        original_state_bytes = state_path.read_bytes()
        updated.setdefault("handoff", {})
        updated["handoff"]["state_revision"] = current_revision + 1
        updated["handoff"]["previous_state_sha"] = previous_sha
        updated["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        try:
            atomic_write_json(state_path, updated)
            updated_sha = sha256_bytes(state_path.read_bytes())
            if new_active_task_id is not ...:
                now = updated["updated_at"]
                new_pointer = (
                    {"active_task_id": None, "state_path": None, "updated_at": now}
                    if new_active_task_id is None else
                    {"active_task_id": new_active_task_id,
                     "state_path": _display_state_path(project_root, handoffs, new_active_task_id),
                     "updated_at": now}
                )
                atomic_write_json(active_path, new_pointer)
        except BaseException:
            try:
                atomic_write_bytes(state_path, original_state_bytes)
            except BaseException as rollback_error:
                raise HandoffStateError(
                    f"State transaction failed and rollback failed; manual recovery required: {state_path}"
                ) from rollback_error
            raise
        return updated, updated_sha


def compare_and_swap_active_task(
    project_root: Path, *, expected_active_task_id: Optional[str],
    new_active_task_id: Optional[str], handoff_root: Optional[Path] = None,
) -> None:
    """Explicit ACTIVE_TASK switch/clear. Evidence refresh never calls this."""
    if new_active_task_id is not None:
        _validate_task_id(new_active_task_id)
    handoffs = _resolve_handoffs(project_root, handoff_root)
    active_path = handoffs / "ACTIVE_TASK.json"
    with exclusive_file_lock(handoffs / ".state.lock"):
        pointer = _read_active_pointer(active_path)
        current_id = pointer.get("active_task_id")
        if current_id != expected_active_task_id:
            raise HandoffConflictError(f"ACTIVE_TASK conflict: expected {expected_active_task_id!r}, found {current_id!r}")
        if new_active_task_id is not None:
            if current_id not in (None, new_active_task_id):
                old = read_json(handoffs / current_id / "state.json", missing={})
                if old.get("task_status") not in {"PAUSED", "COMPLETED", "CANCELLED", "FAILED"}:
                    raise HandoffConflictError("Current active task must be paused or terminal before switching ACTIVE_TASK")
            target_path = handoffs / new_active_task_id / "state.json"
            if not target_path.is_file():
                raise HandoffValidationError(f"Cannot activate missing task state: {new_active_task_id}")
            target = read_json(target_path)
            if target.get("task_status") in {"COMPLETED", "CANCELLED"}:
                raise HandoffValidationError(f"Cannot activate terminal task: {new_active_task_id}")
            new_pointer = {
                "active_task_id": new_active_task_id,
                "state_path": _display_state_path(project_root, handoffs, new_active_task_id),
                "updated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            }
        else:
            if current_id is not None:
                old = read_json(handoffs / current_id / "state.json", missing={})
                if old.get("task_status") not in {"PAUSED", "COMPLETED", "CANCELLED", "FAILED"}:
                    raise HandoffConflictError("Current active task must be paused or terminal before clearing ACTIVE_TASK")
            new_pointer = {"active_task_id": None, "state_path": None,
                           "updated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        atomic_write_json(active_path, new_pointer)
