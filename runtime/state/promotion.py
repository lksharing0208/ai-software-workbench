"""Host-only, single-file candidate promotion with persistent recovery journal (P04 / P05).

The candidate tree is private to the trusted host and partitioned by repo_id when
provided. Every promotion records an fsynced intent before atomic replace/unlink
and an fsynced result afterward. Unresolved intents block subsequent promotions
until reconciled against real on-disk SHA-256 digests.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import stat
import uuid
from contextlib import ExitStack
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any, Optional

from runtime.security.content_scan import scan_text
from runtime.state.lease import LeaseConflict, _exclusive_lock, _read_json
from runtime.state.paths import checked_path

_MAX_BYTES = 4 * 1024 * 1024
_REPO_ID_RE = re.compile(r"^[A-Za-z0-9._-]+$")


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z")


@dataclass(frozen=True)
class ReconciliationEntry:
    journal_id: str
    repo_id: Optional[str]
    relative_path: str
    operation: str
    expected_before_sha256: Optional[str]
    target_after_sha256: Optional[str]
    actual_sha256: Optional[str]
    classification: str  # NOT_APPLIED | APPLIED | CONFLICT


class PromotionJournal:
    """Append-only fsynced intent/result journal for single-file candidate promotion."""

    def __init__(self, project_root: Path, task_id: str) -> None:
        self.project_root = Path(project_root).resolve()
        self.task_id = task_id
        self.journal_dir = checked_path(
            self.project_root,
            self.project_root / "automation" / "artifacts" / task_id / "journals",
        )
        self.journal_path = checked_path(
            self.project_root,
            self.journal_dir / "promotion-journal.jsonl",
        )

    def _append(self, record: dict[str, Any]) -> None:
        self.journal_dir.mkdir(parents=True, exist_ok=True)
        line = (json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8")
        fd = os.open(
            str(self.journal_path),
            os.O_WRONLY | os.O_CREAT | os.O_APPEND | getattr(os, "O_NOFOLLOW", 0),
            0o600,
        )
        try:
            os.write(fd, line)
            os.fsync(fd)
        finally:
            os.close(fd)
        try:
            dir_fd = os.open(str(self.journal_dir), os.O_RDONLY)
            try:
                os.fsync(dir_fd)
            finally:
                os.close(dir_fd)
        except OSError:
            pass

    def record_intent(
        self,
        *,
        journal_id: str,
        repo_id: Optional[str],
        relative_path: str,
        operation: str,
        expected_before_sha256: Optional[str],
        target_after_sha256: Optional[str],
        fencing_token: int,
        plan_sha256: Optional[str],
    ) -> None:
        self._append({
            "kind": "intent",
            "journal_id": journal_id,
            "task_id": self.task_id,
            "repo_id": repo_id,
            "relative_path": relative_path,
            "operation": operation,
            "expected_before_sha256": expected_before_sha256,
            "target_after_sha256": target_after_sha256,
            "fencing_token": fencing_token,
            "plan_sha256": plan_sha256,
            "timestamp": _utc_now(),
        })

    def record_result(
        self,
        *,
        journal_id: str,
        status: str,
        actual_after_sha256: Optional[str],
        note: str = "",
    ) -> None:
        self._append({
            "kind": "result",
            "journal_id": journal_id,
            "task_id": self.task_id,
            "status": status,
            "actual_after_sha256": actual_after_sha256,
            "note": note,
            "timestamp": _utc_now(),
        })

    def unresolved_intents(self) -> list[dict[str, Any]]:
        if not self.journal_path.is_file():
            return []
        intents: dict[str, dict[str, Any]] = {}
        completed: set[str] = set()
        for raw_line in self.journal_path.read_text(encoding="utf-8").splitlines():
            if not raw_line.strip():
                continue
            entry = json.loads(raw_line)
            jid = entry.get("journal_id")
            if entry.get("kind") == "intent" and jid:
                intents[jid] = entry
            elif entry.get("kind") in {"result", "reconciled"} and jid:
                completed.add(jid)
        return [item for jid, item in intents.items() if jid not in completed]

    def record_reconciliation(
        self,
        *,
        journal_id: str,
        classification: str,
        operator: str,
        note: str = "",
    ) -> None:
        """Explicitly close a reconciled intent after host/human verification (SR-05)."""
        if classification not in {"NOT_APPLIED", "APPLIED", "CONFLICT"}:
            raise LeaseConflict("Invalid reconciliation classification.")
        if not operator.strip():
            raise LeaseConflict("Reconciliation requires an explicit operator identity.")
        unresolved_ids = {item["journal_id"] for item in self.unresolved_intents()}
        if journal_id not in unresolved_ids:
            raise LeaseConflict(f"Journal intent {journal_id} is not unresolved.")
        self._append({
            "kind": "reconciled",
            "journal_id": journal_id,
            "task_id": self.task_id,
            "classification": classification,
            "operator": operator.strip(),
            "note": note,
            "timestamp": _utc_now(),
        })

    def reconcile(self) -> list[ReconciliationEntry]:
        """Classify every unresolved intent using os.lstat + O_NOFOLLOW (SR-05)."""
        results: list[ReconciliationEntry] = []
        base = self.project_root / "automation" / "artifacts" / self.task_id / "candidate"
        for intent in self.unresolved_intents():
            repo_id = intent.get("repo_id")
            rel = intent["relative_path"]
            root = (base / repo_id) if repo_id else base
            target = root.joinpath(*PurePosixPath(rel).parts)
            expected_before = intent.get("expected_before_sha256")
            target_after = intent.get("target_after_sha256")

            actual: Optional[str] = None
            abnormal_object = False
            try:
                st = os.lstat(target)
                if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or st.st_size > _MAX_BYTES:
                    abnormal_object = True
                else:
                    fd = os.open(str(target), os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
                    with os.fdopen(fd, "rb") as handle:
                        data = handle.read(_MAX_BYTES + 1)
                        if len(data) > _MAX_BYTES:
                            abnormal_object = True
                        else:
                            actual = _digest(data)
            except FileNotFoundError:
                actual = None
            except OSError:
                abnormal_object = True

            if abnormal_object:
                classification = "CONFLICT"
            elif actual == target_after:
                classification = "APPLIED"
            elif actual == expected_before:
                classification = "NOT_APPLIED"
            else:
                classification = "CONFLICT"
            results.append(ReconciliationEntry(
                journal_id=intent["journal_id"],
                repo_id=repo_id,
                relative_path=rel,
                operation=intent["operation"],
                expected_before_sha256=expected_before,
                target_after_sha256=target_after,
                actual_sha256=actual,
                classification=classification,
            ))
        return results


def _read_target(directory: int, name: str) -> tuple[str | None, int]:
    try:
        fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
    except FileNotFoundError:
        return None, 0o644
    with os.fdopen(fd, "rb") as handle:
        info = os.fstat(handle.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > _MAX_BYTES:
            raise LeaseConflict("Candidate target is not a bounded single-link regular file.")
        data = handle.read(_MAX_BYTES + 1)
        if len(data) > _MAX_BYTES:
            raise LeaseConflict("Candidate target exceeds size limit.")
        return _digest(data), stat.S_IMODE(info.st_mode) & 0o777


def promote_candidate(
    manager,
    grant,
    relative: str,
    *,
    expected_sha256: str | None,
    replacement: bytes | None,
    repo_id: Optional[str] = None,
    expected_plan_sha256: Optional[str] = None,
    require_executing_status: bool = False,
) -> str | None:
    """Replace/create/delete one file under the lease lock, with final token check & journal.

    Caller is trusted host code, not a Worker. No parent creation or batch grant.
    Unresolved journal intents block subsequent promotions until reconciled.
    """
    if os.name != "posix" or not hasattr(os, "O_NOFOLLOW"):
        raise LeaseConflict("Directory-handle promotion is unavailable on this host.")
    if repo_id is not None and (not repo_id or not _REPO_ID_RE.fullmatch(repo_id) or repo_id in {".", ".."}):
        raise LeaseConflict("Invalid repository identifier for candidate promotion.")
    path = PurePosixPath(relative)
    if (
        not path.parts
        or path.is_absolute()
        or path.as_posix() != relative
        or any(
            p in {".", "..", ".git", "handoffs", "automation"} or "\\" in p or ":" in p
            for p in path.parts
        )
    ):
        raise LeaseConflict("Unsafe candidate path.")
    if expected_sha256 is not None and not re.fullmatch(r"[0-9a-f]{64}", expected_sha256):
        raise LeaseConflict("Expected SHA-256 is invalid.")
    if replacement is not None:
        if not isinstance(replacement, bytes) or len(replacement) > _MAX_BYTES:
            raise LeaseConflict("Replacement is not bounded bytes.")
        try:
            decoded_text = replacement.decode("utf-8", errors="strict")
        except UnicodeDecodeError as exc:
            raise LeaseConflict("Non-UTF-8 or undeclared binary candidate content blocked.") from exc
        if scan_text(decoded_text):
            raise LeaseConflict("Sensitive candidate content blocked.")
        target_after_sha: Optional[str] = _digest(replacement)
        op_name = "create" if expected_sha256 is None else "replace"
    elif expected_sha256 is None:
        raise LeaseConflict("Deletion requires an existing expected digest.")
    else:
        target_after_sha = None
        op_name = "delete"

    manager._state_path(grant.task_id)  # validate task ID before forming a path
    base_candidate = manager.project_root / "automation" / "artifacts" / grant.task_id / "candidate"
    root = (base_candidate / repo_id) if repo_id else base_candidate
    if Path(grant.workspace_root) != root or checked_path(manager.project_root, root) != root:
        raise LeaseConflict("Only the task's private candidate directory is eligible.")

    journal = PromotionJournal(manager.project_root, grant.task_id)
    target = root.joinpath(*path.parts)
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW

    with _exclusive_lock(manager._lock_path()), ExitStack() as stack:
        unresolved = journal.unresolved_intents()
        if unresolved:
            raise LeaseConflict(
                f"Unresolved promotion journal intent ({unresolved[0]['journal_id']}) exists; "
                "reconciliation required before further promotion."
            )

        state, _ = _read_json(manager._state_path(grant.task_id))
        if expected_plan_sha256 is not None and state.get("plan_sha256") != expected_plan_sha256:
            raise LeaseConflict("Frozen plan SHA-256 does not match task state.")
        if require_executing_status and state.get("task_status") not in {"EXECUTING", "APPROVED"}:
            raise LeaseConflict(
                f"Task status {state.get('task_status')} is not eligible for candidate promotion."
            )

        def authorize() -> None:
            manager._validate_current(
                state, grant.task_id, grant.lease_id, grant.fencing_token, target, root
            )

        authorize()

        # Open each directory without following symlinks; pin its file descriptor.
        fd = os.open(manager.project_root, flags)
        stack.callback(os.close, fd)
        dir_parts = ["automation", "artifacts", grant.task_id, "candidate"]
        if repo_id:
            dir_parts.append(repo_id)
        dir_parts.extend(path.parts[:-1])
        for part in dir_parts:
            fd = os.open(part, flags, dir_fd=fd)
            stack.callback(os.close, fd)

        name = path.name
        current, mode = _read_target(fd, name)
        if current != expected_sha256:
            raise LeaseConflict("Candidate content drift; reconciliation required.")

        journal_id = uuid.uuid4().hex
        if replacement is None:
            authorize()  # linearization point under the shared lease lock
            journal.record_intent(
                journal_id=journal_id,
                repo_id=repo_id,
                relative_path=relative,
                operation=op_name,
                expected_before_sha256=expected_sha256,
                target_after_sha256=None,
                fencing_token=grant.fencing_token,
                plan_sha256=state.get("plan_sha256"),
            )
            os.unlink(name, dir_fd=fd)
            os.fsync(fd)
            journal.record_result(journal_id=journal_id, status="committed", actual_after_sha256=None)
            return None

        temp = ".promotion-" + uuid.uuid4().hex
        out = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=fd)
        try:
            with os.fdopen(out, "wb") as handle:
                handle.write(replacement)
                handle.flush()
                os.fchmod(handle.fileno(), mode)
                os.fsync(handle.fileno())
            if _read_target(fd, name)[0] != expected_sha256:
                raise LeaseConflict("Candidate changed during preparation.")
            authorize()  # check expiry again after all slow preparation
            journal.record_intent(
                journal_id=journal_id,
                repo_id=repo_id,
                relative_path=relative,
                operation=op_name,
                expected_before_sha256=expected_sha256,
                target_after_sha256=target_after_sha,
                fencing_token=grant.fencing_token,
                plan_sha256=state.get("plan_sha256"),
            )
            os.replace(temp, name, src_dir_fd=fd, dst_dir_fd=fd)
            os.fsync(fd)
            journal.record_result(
                journal_id=journal_id, status="committed", actual_after_sha256=target_after_sha
            )
        finally:
            try:
                os.unlink(temp, dir_fd=fd)
            except FileNotFoundError:
                pass
        return target_after_sha
