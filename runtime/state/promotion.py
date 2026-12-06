"""Host-only, single-file candidate promotion; never writes a live checkout.

The candidate must be private to the trusted host. This is not a sandbox,
repository-level arbitration, recovery journal or a production GoalExecutor.
"""
from __future__ import annotations

import hashlib
import os
import re
import stat
import uuid
from contextlib import ExitStack
from pathlib import Path, PurePosixPath

from runtime.state.lease import LeaseConflict, _exclusive_lock, _read_json
from runtime.state.paths import checked_path
from runtime.security.content_scan import scan_text

_MAX_BYTES = 4 * 1024 * 1024


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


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


def promote_candidate(manager, grant, relative: str, *, expected_sha256: str | None,
                      replacement: bytes | None) -> str | None:
    """Replace/create/delete one file under the lease lock, with final token check.

    Caller is trusted host code, not a Worker. No parent creation or batch grant.
    A failure after rename requires reconciliation; callers must not retry blindly.
    """
    if os.name != "posix" or not hasattr(os, "O_NOFOLLOW"):
        raise LeaseConflict("Directory-handle promotion is unavailable on this host.")
    path = PurePosixPath(relative)
    if (not path.parts or path.is_absolute() or path.as_posix() != relative or
            any(p in {".", "..", ".git", "handoffs", "automation"} or "\\" in p or ":" in p
                for p in path.parts)):
        raise LeaseConflict("Unsafe candidate path.")
    if expected_sha256 is not None and not re.fullmatch(r"[0-9a-f]{64}", expected_sha256):
        raise LeaseConflict("Expected SHA-256 is invalid.")
    if replacement is not None:
        if not isinstance(replacement, bytes) or len(replacement) > _MAX_BYTES:
            raise LeaseConflict("Replacement is not bounded bytes.")
        if scan_text(replacement.decode("utf-8", errors="strict")):
            raise LeaseConflict("Sensitive candidate content blocked.")
    elif expected_sha256 is None:
        raise LeaseConflict("Deletion requires an existing expected digest.")
    manager._state_path(grant.task_id)  # validate task ID before forming a path
    root = manager.project_root / "automation" / "artifacts" / grant.task_id / "candidate"
    if Path(grant.workspace_root) != root or checked_path(manager.project_root, root) != root:
        raise LeaseConflict("Only the task's private candidate directory is eligible.")
    target = root.joinpath(*path.parts)
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    with _exclusive_lock(manager._lock_path()), ExitStack() as stack:
        state, _ = _read_json(manager._state_path(grant.task_id))
        def authorize():
            manager._validate_current(state, grant.task_id, grant.lease_id,
                                      grant.fencing_token, target, root)
        authorize()
        # Open each directory without following symlinks; pin its file descriptor.
        fd = os.open(manager.project_root, flags)
        stack.callback(os.close, fd)
        for part in ("automation", "artifacts", grant.task_id, "candidate", *path.parts[:-1]):
            fd = os.open(part, flags, dir_fd=fd)
            stack.callback(os.close, fd)
        name = path.name
        current, mode = _read_target(fd, name)
        if current != expected_sha256:
            raise LeaseConflict("Candidate content drift; reconciliation required.")
        if replacement is None:
            authorize()  # linearization point under the shared lease lock
            os.unlink(name, dir_fd=fd)
            os.fsync(fd)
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
            os.replace(temp, name, src_dir_fd=fd, dst_dir_fd=fd)
            os.fsync(fd)
        finally:
            try:
                os.unlink(temp, dir_fd=fd)
            except FileNotFoundError:
                pass
        return _digest(replacement)
