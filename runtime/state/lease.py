from __future__ import annotations

import contextlib
import datetime as dt
import hashlib
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterator, Optional, Sequence

from runtime.state.paths import automation_root, checked_path


_TASK_ID_RE = re.compile(r"^TASK-[0-9]{8}-[A-Z0-9-]+$")


class LeaseError(RuntimeError):
    pass


class LeaseConflict(LeaseError):
    pass


@dataclass(frozen=True)
class LeaseGrant:
    task_id: str
    lease_id: str
    fencing_token: int
    owner: str
    workspace_root: str
    scope: tuple[str, ...]
    expires_at: str
    state_revision: int
    state_sha256: str


@contextlib.contextmanager
def _exclusive_lock(path: Path) -> Iterator[None]:
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = path.open("a+b")
    try:
        if os.name == "nt":
            import msvcrt
            handle.seek(0, os.SEEK_END)
            if handle.tell() == 0:
                handle.write(b"\0")
                handle.flush()
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
            try:
                yield
            finally:
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
    finally:
        handle.close()


def _read_json(path: Path) -> tuple[dict[str, Any], bytes]:
    raw = path.read_bytes()
    value = json.loads(raw.decode("utf-8"))
    if not isinstance(value, dict):
        raise LeaseError("Task state must be a JSON object.")
    return value, raw


def _atomic_write_json(path: Path, value: dict[str, Any]) -> bytes:
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    fd, temp_name = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(raw)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_name, path)
        try:
            directory_fd = os.open(str(path.parent), os.O_RDONLY)
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
        except OSError:
            pass
    except BaseException:
        try:
            os.unlink(temp_name)
        except OSError:
            pass
        raise
    return raw


def _timestamp(value: str) -> dt.datetime:
    try:
        parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (TypeError, ValueError) as exc:
        raise LeaseError("Lease timestamp is invalid.") from exc
    if parsed.tzinfo is None:
        raise LeaseError("Lease timestamp must include a timezone.")
    return parsed.astimezone(dt.timezone.utc)


def _is_within(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except (OSError, ValueError):
        return False


def _process_start_token(pid: int) -> Optional[str]:
    if pid <= 0:
        return None
    if sys.platform.startswith("linux"):
        try:
            stat = Path(f"/proc/{pid}/stat").read_text(encoding="utf-8")
            tail = stat[stat.rfind(")") + 2:].split()
            return tail[19]
        except (OSError, IndexError):
            return None
    if os.name == "nt":
        try:
            import ctypes
            from ctypes import wintypes
            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
            kernel32.OpenProcess.restype = wintypes.HANDLE
            kernel32.GetProcessTimes.argtypes = [
                wintypes.HANDLE, ctypes.POINTER(wintypes.FILETIME), ctypes.POINTER(wintypes.FILETIME),
                ctypes.POINTER(wintypes.FILETIME), ctypes.POINTER(wintypes.FILETIME),
            ]
            kernel32.GetProcessTimes.restype = wintypes.BOOL
            kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
            kernel32.CloseHandle.restype = wintypes.BOOL
            handle = kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
            if not handle:
                return None
            creation = wintypes.FILETIME()
            exit_time = wintypes.FILETIME()
            kernel_time = wintypes.FILETIME()
            user_time = wintypes.FILETIME()
            try:
                ok = kernel32.GetProcessTimes(
                    handle, ctypes.byref(creation), ctypes.byref(exit_time),
                    ctypes.byref(kernel_time), ctypes.byref(user_time),
                )
                if not ok:
                    return None
                return f"{creation.dwHighDateTime:08x}{creation.dwLowDateTime:08x}"
            finally:
                kernel32.CloseHandle(handle)
        except (AttributeError, OSError):
            return None
    if sys.platform == "darwin":
        try:
            result = subprocess.run(
                ["ps", "-o", "lstart=", "-p", str(pid)],
                stdin=subprocess.DEVNULL, capture_output=True, text=True,
                timeout=2, check=False, shell=False,
            )
            value = result.stdout.strip()
            return value or None
        except (OSError, subprocess.TimeoutExpired):
            return None
    return None


def _process_identity_alive(pid: int, expected_start_token: Optional[str]) -> Optional[bool]:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        pass
    except OSError:
        return None
    current = _process_start_token(pid)
    if expected_start_token is None or current is None:
        return None
    return current == expected_start_token


class LeaseManager:
    """Fenced writer leases for automation/handoffs only; never touches assistant handoffs/."""

    def __init__(
        self,
        project_root: Path,
        state_root: Path = Path("automation/handoffs"),
        workspace_roots: Sequence[Path] = (),
    ) -> None:
        self.project_root = Path(project_root).resolve()
        try:
            self.state_root = automation_root(self.project_root, state_root, "handoffs")
        except ValueError as exc:
            raise LeaseError(str(exc)) from exc
        self.workspace_roots = tuple(Path(item).resolve() for item in (workspace_roots or (self.project_root,)))
        if not self.workspace_roots:
            raise LeaseError("At least one trusted workspace root is required.")

    def _state_path(self, task_id: str) -> Path:
        if not _TASK_ID_RE.fullmatch(task_id):
            raise LeaseError("task_id must match TASK-YYYYMMDD-TOPIC.")
        path = self.state_root / task_id / "state.json"
        try:
            automation_root(self.project_root, self.state_root, "handoffs")
            return checked_path(self.project_root, path)
        except ValueError as exc:
            raise LeaseError(str(exc)) from exc

    def _lock_path(self) -> Path:
        try:
            automation_root(self.project_root, self.state_root, "handoffs")
            return checked_path(self.project_root, self.state_root / ".lease.lock")
        except ValueError as exc:
            raise LeaseError(str(exc)) from exc

    def _assert_no_other_writer(self, task_id: str) -> None:
        # Conservative first implementation: serialize every automation writer
        # in this project state root. Expired foreign tasks require reconciliation.
        for directory in self.state_root.iterdir():
            if directory.name == task_id or not _TASK_ID_RE.fullmatch(directory.name):
                continue
            other = self._state_path(directory.name)
            if not other.is_file():
                raise LeaseConflict("Another automation task has incomplete state.")
            state, _ = _read_json(other)
            if state.get("task_id") != directory.name:
                raise LeaseConflict("Another automation task has inconsistent state identity.")
            lease = state.get("writer_lease")
            if not isinstance(lease, dict) or lease.get("status") != "free":
                raise LeaseConflict("Another automation task has a held, expired or unknown writer lease.")

    @staticmethod
    def _revision(state: dict[str, Any]) -> int:
        handoff = state.get("handoff")
        if not isinstance(handoff, dict):
            raise LeaseError("Task state is missing handoff metadata.")
        revision = handoff.get("state_revision")
        if not isinstance(revision, int) or revision < 1:
            raise LeaseError("Task state revision is invalid.")
        return revision

    @staticmethod
    def _commit_state(path: Path, state: dict[str, Any], previous_raw: bytes) -> tuple[int, str]:
        handoff = state.setdefault("handoff", {})
        handoff["previous_state_sha"] = hashlib.sha256(previous_raw).hexdigest()
        handoff["state_revision"] = int(handoff.get("state_revision", 0)) + 1
        state["updated_at"] = dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z")
        new_raw = _atomic_write_json(path, state)
        return handoff["state_revision"], hashlib.sha256(new_raw).hexdigest()

    def acquire(
        self,
        task_id: str,
        *,
        expected_revision: int,
        expected_sha256: str,
        owner: str,
        workspace_root: Path,
        scope: Sequence[Path],
        ttl_seconds: int = 900,
    ) -> LeaseGrant:
        if not owner.strip() or ttl_seconds < 30 or ttl_seconds > 86400:
            raise LeaseError("owner is required and lease TTL must be between 30 and 86400 seconds.")
        state_path = self._state_path(task_id)
        workspace = Path(workspace_root).resolve()
        if not any(_is_within(workspace, root) for root in self.workspace_roots):
            raise LeaseError("Workspace root is not in the project Adapter's trusted repository allowlist.")
        normalized_scope: list[str] = []
        for item in scope:
            resolved = Path(item).resolve() if Path(item).is_absolute() else (workspace / item).resolve()
            try:
                relative = resolved.relative_to(workspace)
            except ValueError as exc:
                raise LeaseError("Writer scope escapes the approved workspace.") from exc
            normalized_scope.append(relative.as_posix() or ".")
        if not normalized_scope:
            raise LeaseError("Writer lease requires a non-empty file scope.")

        with _exclusive_lock(self._lock_path()):
            self._assert_no_other_writer(task_id)
            state, raw = _read_json(self._state_path(task_id))
            if state.get("task_id") not in {None, task_id}:
                raise LeaseConflict("Task state task_id does not match the requested lease.")
            revision = self._revision(state)
            current_sha = hashlib.sha256(raw).hexdigest()
            if revision != expected_revision or current_sha != expected_sha256:
                raise LeaseConflict("Task state CAS conflict while acquiring writer lease.")
            lease = state.get("writer_lease") or {"status": "free"}
            status = lease.get("status", "free")
            now = dt.datetime.now(dt.timezone.utc)
            if status in {"held", "expired"}:
                expires = _timestamp(lease.get("expires_at", ""))
                if expires > now:
                    raise LeaseConflict("Writer lease is held and has not expired.")
                if lease.get("host_id") != socket.gethostname():
                    raise LeaseConflict("Expired lease belongs to another host; automatic reclamation is prohibited.")
                old_pid = lease.get("process_id")
                old_start = lease.get("process_start_token")
                if not isinstance(old_pid, int):
                    raise LeaseConflict("Expired lease has no verifiable process identity; manual recovery is required.")
                alive = _process_identity_alive(old_pid, old_start)
                if alive is not False:
                    raise LeaseConflict("Expired lease process is alive or cannot be verified; manual recovery is required.")
            elif status not in {"free", None}:
                raise LeaseConflict("Unknown writer lease status; refusing to acquire.")

            handoff = state.setdefault("handoff", {})
            token = max(int(handoff.get("lease_fencing_token", 0)), int(lease.get("fencing_token", 0))) + 1
            lease_id = str(uuid.uuid4())
            acquired_at = now.isoformat().replace("+00:00", "Z")
            expires_at = (now + dt.timedelta(seconds=ttl_seconds)).isoformat().replace("+00:00", "Z")
            state["writer_lease"] = {
                "status": "held",
                "lease_id": lease_id,
                "fencing_token": token,
                "owner": owner,
                "host_id": socket.gethostname(),
                "process_id": os.getpid(),
                "process_start_token": _process_start_token(os.getpid()),
                "workspace_id": hashlib.sha256(str(workspace).encode("utf-8")).hexdigest(),
                "scope": normalized_scope,
                "acquired_at": acquired_at,
                "heartbeat_at": acquired_at,
                "expires_at": expires_at,
            }
            handoff["lease_fencing_token"] = token
            new_revision, new_sha = self._commit_state(state_path, state, raw)
            return LeaseGrant(
                task_id=task_id, lease_id=lease_id, fencing_token=token, owner=owner,
                workspace_root=str(workspace), scope=tuple(normalized_scope),
                expires_at=expires_at, state_revision=new_revision, state_sha256=new_sha,
            )

    def _mutate(
        self,
        task_id: str,
        lease_id: str,
        fencing_token: int,
        *,
        heartbeat_ttl_seconds: Optional[int] = None,
        release: bool = False,
    ) -> LeaseGrant:
        state_path = self._state_path(task_id)
        with _exclusive_lock(self._lock_path()):
            state, raw = _read_json(state_path)
            lease = state.get("writer_lease") or {}
            if lease.get("status") != "held" or lease.get("lease_id") != lease_id:
                raise LeaseConflict("Writer lease is no longer current.")
            if lease.get("fencing_token") != fencing_token:
                raise LeaseConflict("Writer lease fencing token is stale.")
            now = dt.datetime.now(dt.timezone.utc)
            if _timestamp(lease.get("expires_at", "")) <= now:
                raise LeaseConflict("Writer lease has expired.")
            if release:
                lease.update({"status": "free", "lease_id": None, "released_at": now.isoformat().replace("+00:00", "Z")})
            else:
                if heartbeat_ttl_seconds is None or heartbeat_ttl_seconds < 30 or heartbeat_ttl_seconds > 86400:
                    raise LeaseError("Heartbeat TTL must be between 30 and 86400 seconds.")
                lease["heartbeat_at"] = now.isoformat().replace("+00:00", "Z")
                lease["expires_at"] = (now + dt.timedelta(seconds=heartbeat_ttl_seconds)).isoformat().replace("+00:00", "Z")
            state["writer_lease"] = lease
            revision, digest = self._commit_state(state_path, state, raw)
            return LeaseGrant(
                task_id=task_id, lease_id=lease_id, fencing_token=fencing_token,
                owner=str(lease.get("owner", "")), workspace_root="",
                scope=tuple(lease.get("scope", [])), expires_at=str(lease.get("expires_at", "")),
                state_revision=revision, state_sha256=digest,
            )

    def heartbeat(self, task_id: str, lease_id: str, fencing_token: int, ttl_seconds: int = 900) -> LeaseGrant:
        return self._mutate(task_id, lease_id, fencing_token, heartbeat_ttl_seconds=ttl_seconds)

    def release(self, task_id: str, lease_id: str, fencing_token: int) -> LeaseGrant:
        return self._mutate(task_id, lease_id, fencing_token, release=True)

    def retarget_lease(
        self,
        task_id: str,
        lease_id: str,
        fencing_token: int,
        *,
        owner: str,
        workspace_root: Path,
        scope: Sequence[Path],
        ttl_seconds: int = 900,
    ) -> LeaseGrant:
        """Atomically retarget a held lease's workspace/scope under lock without ever releasing to free (CR-02)."""
        if not owner.strip() or ttl_seconds < 30 or ttl_seconds > 86400:
            raise LeaseError("owner is required and lease TTL must be between 30 and 86400 seconds.")
        state_path = self._state_path(task_id)
        workspace = Path(workspace_root).resolve()
        if not any(_is_within(workspace, root) for root in self.workspace_roots):
            raise LeaseError("Workspace root is not in the project Adapter's trusted repository allowlist.")
        normalized_scope: list[str] = []
        for item in scope:
            resolved = Path(item).resolve() if Path(item).is_absolute() else (workspace / item).resolve()
            try:
                relative = resolved.relative_to(workspace)
            except ValueError as exc:
                raise LeaseError("Writer scope escapes the approved workspace.") from exc
            normalized_scope.append(relative.as_posix() or ".")
        if not normalized_scope:
            raise LeaseError("Writer lease requires a non-empty file scope.")

        with _exclusive_lock(self._lock_path()):
            state, raw = _read_json(state_path)
            lease = state.get("writer_lease") or {}
            if lease.get("status") != "held" or lease.get("lease_id") != lease_id:
                raise LeaseConflict("Writer lease is no longer held by this worker.")
            if lease.get("fencing_token") != fencing_token:
                raise LeaseConflict("Writer lease fencing token is stale.")
            now = dt.datetime.now(dt.timezone.utc)
            if _timestamp(lease.get("expires_at", "")) <= now:
                raise LeaseConflict("Writer lease has expired.")

            handoff = state.setdefault("handoff", {})
            next_token = max(int(handoff.get("lease_fencing_token", 0)), int(fencing_token)) + 1
            now_iso = now.isoformat().replace("+00:00", "Z")
            expires_at = (now + dt.timedelta(seconds=ttl_seconds)).isoformat().replace("+00:00", "Z")
            lease.update({
                "status": "held",
                "fencing_token": next_token,
                "owner": owner,
                "workspace_id": hashlib.sha256(str(workspace).encode("utf-8")).hexdigest(),
                "scope": normalized_scope,
                "heartbeat_at": now_iso,
                "expires_at": expires_at,
            })
            state["writer_lease"] = lease
            handoff["lease_fencing_token"] = next_token
            new_revision, new_sha = self._commit_state(state_path, state, raw)
            return LeaseGrant(
                task_id=task_id,
                lease_id=lease_id,
                fencing_token=next_token,
                owner=owner,
                workspace_root=str(workspace),
                scope=tuple(normalized_scope),
                expires_at=expires_at,
                state_revision=new_revision,
                state_sha256=new_sha,
            )

    def assert_current(
        self,
        task_id: str,
        lease_id: str,
        fencing_token: int,
        target_path: Path,
        workspace_root: Path,
    ) -> None:
        state_path = self._state_path(task_id)
        with _exclusive_lock(self._lock_path()):
            state, _ = _read_json(self._state_path(task_id))
            self._validate_current(state, task_id, lease_id, fencing_token, target_path, workspace_root)

    @staticmethod
    def _validate_current(
        state: dict[str, Any], task_id: str, lease_id: str, fencing_token: int,
        target_path: Path, workspace_root: Path,
    ) -> None:
        if state.get("task_id") not in {None, task_id}:
            raise LeaseConflict("Task state task_id does not match the requested lease.")
        lease = state.get("writer_lease") or {}
        if lease.get("status") != "held" or lease.get("lease_id") != lease_id:
            raise LeaseConflict("Writer lease is not held by this worker.")
        if lease.get("fencing_token") != fencing_token:
            raise LeaseConflict("Writer lease fencing token is stale.")
        if _timestamp(lease.get("expires_at", "")) <= dt.datetime.now(dt.timezone.utc):
            raise LeaseConflict("Writer lease expired; worker must stop.")
        workspace = Path(workspace_root).resolve()
        if hashlib.sha256(str(workspace).encode("utf-8")).hexdigest() != lease.get("workspace_id"):
            raise LeaseConflict("Workspace does not match the writer lease.")
        resolved = Path(target_path).resolve()
        try:
            relative = resolved.relative_to(workspace)
        except ValueError as exc:
            raise LeaseConflict("Write target escapes the leased workspace.") from exc
        scope = [Path(item) for item in lease.get("scope", [])]
        if not any(relative == item or item in relative.parents for item in scope):
            raise LeaseConflict("Write target is outside the writer lease scope.")
