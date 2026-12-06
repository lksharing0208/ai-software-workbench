"""Host-owned cross-track and cross-task repository write arbitration (P03 / R01 / SR-02).

Never mutates Track A handoffs/. Inside the exclusive arbitration lock (closing
TOCTOU), read-only inspects Track A ACTIVE_TASK.json (across configured roots),
target repository HEAD/cleanliness, AND all linked Git worktrees sharing the
same git-common-dir before granting Track B a host-owned arbitration ticket.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import socket
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Sequence

from runtime.state.lease import (
    LeaseConflict,
    _atomic_write_json,
    _exclusive_lock,
    _process_identity_alive,
    _process_start_token,
    _read_json,
)
from runtime.state.paths import automation_root, checked_path


class ArbitrationConflict(LeaseConflict):
    """Raised when a shared repository cannot be safely written by Track B."""


@dataclass(frozen=True)
class ArbitrationTicket:
    repo_id: str
    repo_key: str
    task_id: str
    fencing_token: int
    host_id: str
    pid: int
    git_common_dir: Optional[str]
    remote_fingerprint: Optional[str]
    acquired_at: str


def _git_output(repo_path: Path, args: list[str]) -> Optional[str]:
    try:
        res = subprocess.run(
            ["git", "-C", str(repo_path), *args],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
            shell=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if res.returncode != 0:
        return None
    return res.stdout.strip()


def _linked_worktree_paths(repo_path: Path) -> list[Path]:
    """Return every non-bare worktree directory sharing repo_path's git-common-dir."""
    raw = _git_output(repo_path, ["worktree", "list", "--porcelain"])
    if raw is None:
        return [repo_path]
    worktrees: list[Path] = []
    current_wt: Optional[Path] = None
    is_bare = False
    for line in raw.splitlines() + [""]:
        if not line.strip():
            if current_wt is not None and not is_bare:
                worktrees.append(current_wt)
            current_wt = None
            is_bare = False
        elif line.startswith("worktree "):
            current_wt = Path(line[len("worktree "):].strip()).resolve()
        elif line.strip() == "bare":
            is_bare = True
    return worktrees or [repo_path]


def _repo_fingerprint(repo_id: str, repo_path: Path) -> tuple[str, Optional[str], Optional[str]]:
    resolved = Path(repo_path).resolve()
    common_dir_raw = _git_output(resolved, ["rev-parse", "--git-common-dir"])
    common_dir: Optional[str] = None
    if common_dir_raw:
        cd_path = Path(common_dir_raw)
        common_dir = str((cd_path if cd_path.is_absolute() else (resolved / cd_path)).resolve())
    remote_url = _git_output(resolved, ["remote", "get-url", "origin"])
    remote_fp = hashlib.sha256(remote_url.encode("utf-8")).hexdigest() if remote_url else None
    key_material = f"{repo_id}|{common_dir or str(resolved)}|{remote_fp or 'local'}"
    return hashlib.sha256(key_material.encode("utf-8")).hexdigest()[:32], common_dir, remote_fp


class RepositoryArbiter:
    """Authoritative host-level write arbiter across Track A and Track B."""

    def __init__(
        self,
        project_root: Path,
        state_root: Path = Path("automation/handoffs"),
        *,
        track_a_roots: Sequence[Path] = (),
    ) -> None:
        self.project_root = Path(project_root).resolve()
        self.state_root = automation_root(self.project_root, state_root, "handoffs")
        self.arb_dir = checked_path(self.project_root, self.state_root / ".repo-arbitration")
        roots: list[Path] = [self.project_root]
        for item in track_a_roots:
            resolved = Path(item).resolve()
            if resolved not in roots:
                roots.append(resolved)
        self._track_a_roots = tuple(roots)

    def _lock_file(self, repo_key: str) -> Path:
        return checked_path(self.project_root, self.arb_dir / f"{repo_key}.lock")

    def _record_file(self, repo_key: str) -> Path:
        return checked_path(self.project_root, self.arb_dir / f"{repo_key}.json")

    def _check_track_a_conflict_for_root(self, root: Path, repo_id: str) -> None:
        """Read-only inspection of Track A handoffs/ACTIVE_TASK.json; never writes Track A."""
        active_path = root / "handoffs" / "ACTIVE_TASK.json"
        if not active_path.is_file():
            return
        try:
            active = json.loads(active_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ArbitrationConflict(
                f"Track A ACTIVE_TASK.json at {root} is unreadable; fail-closed blocking Track B write."
            ) from exc
        if not isinstance(active, dict):
            raise ArbitrationConflict("Track A ACTIVE_TASK.json is malformed; blocking Track B write.")
        active_task_id = active.get("task_id") or active.get("active_task_id")
        active_status = str(active.get("task_status") or active.get("status") or "").upper()
        if not active_task_id or active_status in {"COMPLETED", "CANCELLED"}:
            return
        state_path = root / "handoffs" / str(active_task_id) / "state.json"
        if not state_path.is_file():
            raise ArbitrationConflict(
                f"Track A active task {active_task_id} has missing state; blocking Track B write on {repo_id}."
            )
        try:
            st = json.loads(state_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ArbitrationConflict(
                f"Track A active task {active_task_id} state is unreadable; blocking Track B write."
            ) from exc
        st_status = str(st.get("task_status") or "").upper()
        if st_status not in {"COMPLETED", "CANCELLED"}:
            raise ArbitrationConflict(
                f"Track A has active non-terminal task {active_task_id} ({st_status}); "
                f"Track B write on shared repository {repo_id} is blocked."
            )

    def _check_track_a_conflict(self, repo_id: str, repo_path: Path) -> None:
        roots = list(self._track_a_roots)
        resolved_repo = Path(repo_path).resolve()
        if resolved_repo not in roots:
            roots.append(resolved_repo)
        for root in roots:
            self._check_track_a_conflict_for_root(root, repo_id)

    def _check_git_cleanliness(self, repo_id: str, repo_path: Path, expected_sha: Optional[str]) -> None:
        resolved = Path(repo_path).resolve()
        if not (resolved / ".git").exists():
            return
        # Check target repo AND every linked worktree sharing the same git-common-dir (SR-02)
        for wt_path in _linked_worktree_paths(resolved):
            if not wt_path.exists():
                continue
            status = _git_output(wt_path, ["status", "--porcelain=v1", "-uall"])
            if status is None:
                raise ArbitrationConflict(
                    f"Cannot inspect git status for {repo_id} worktree {wt_path}; failing closed."
                )
            if status:
                raise ArbitrationConflict(
                    f"Repository {repo_id} worktree ({wt_path}) has uncommitted or untracked changes; "
                    "refusing Track B write to protect user workspace."
                )
        if expected_sha:
            head = _git_output(resolved, ["rev-parse", "HEAD"])
            if head != expected_sha:
                raise ArbitrationConflict(
                    f"Repository {repo_id} HEAD ({head}) drifted from frozen baseline ({expected_sha})."
                )

    def acquire(
        self,
        *,
        repo_id: str,
        repo_path: Path,
        task_id: str,
        fencing_token: int,
        expected_sha: Optional[str] = None,
    ) -> ArbitrationTicket:
        if not repo_id.strip() or not task_id.strip() or fencing_token < 1:
            raise ArbitrationConflict("Invalid arbitration parameters.")

        repo_key, common_dir, remote_fp = _repo_fingerprint(repo_id, repo_path)
        self.arb_dir.mkdir(parents=True, exist_ok=True)
        lock_file = self._lock_file(repo_key)
        record_file = self._record_file(repo_key)

        # Perform Track A check, multi-worktree cleanliness check, and lock record check
        # inside the same exclusive lock critical section to eliminate TOCTOU (SR-02).
        with _exclusive_lock(lock_file):
            self._check_track_a_conflict(repo_id, repo_path)
            self._check_git_cleanliness(repo_id, repo_path, expected_sha)

            if record_file.is_file():
                existing, _ = _read_json(record_file)
                if existing.get("status") == "held":
                    same_owner = (
                        existing.get("task_id") == task_id
                        and existing.get("fencing_token") == fencing_token
                    )
                    if not same_owner:
                        other_host = existing.get("host_id")
                        other_pid = existing.get("process_id")
                        other_start = existing.get("process_start_token")
                        if other_host != socket.gethostname():
                            raise ArbitrationConflict(
                                f"Repository {repo_id} is locked by another host ({other_host}); "
                                "cross-host concurrent write is prohibited."
                            )
                        alive = (
                            _process_identity_alive(other_pid, other_start)
                            if isinstance(other_pid, int)
                            else None
                        )
                        if alive is not False:
                            raise ArbitrationConflict(
                                f"Repository {repo_id} is actively held by task {existing.get('task_id')} "
                                f"(pid={other_pid})."
                            )
            now = dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z")
            record = {
                "status": "held",
                "repo_id": repo_id,
                "repo_key": repo_key,
                "task_id": task_id,
                "fencing_token": fencing_token,
                "host_id": socket.gethostname(),
                "process_id": os.getpid(),
                "process_start_token": _process_start_token(os.getpid()),
                "git_common_dir": common_dir,
                "remote_fingerprint": remote_fp,
                "acquired_at": now,
            }
            _atomic_write_json(record_file, record)
            return ArbitrationTicket(
                repo_id=repo_id,
                repo_key=repo_key,
                task_id=task_id,
                fencing_token=fencing_token,
                host_id=record["host_id"],
                pid=record["process_id"],
                git_common_dir=common_dir,
                remote_fingerprint=remote_fp,
                acquired_at=now,
            )

    def release(self, ticket: ArbitrationTicket) -> None:
        lock_file = self._lock_file(ticket.repo_key)
        record_file = self._record_file(ticket.repo_key)
        with _exclusive_lock(lock_file):
            if not record_file.is_file():
                return
            existing, _ = _read_json(record_file)
            if (
                existing.get("task_id") != ticket.task_id
                or existing.get("fencing_token") != ticket.fencing_token
            ):
                raise ArbitrationConflict("Cannot release repository arbitration held by a different token.")
            existing["status"] = "free"
            existing["released_at"] = dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z")
            _atomic_write_json(record_file, existing)
