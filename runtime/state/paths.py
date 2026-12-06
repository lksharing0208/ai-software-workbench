"""Canonical state paths for the independent automation track.

This guards trusted-host state I/O; it is not an OS sandbox and does not
authorize concurrent untrusted processes to change directories.
"""
from pathlib import Path


def checked_path(root: Path, path: Path) -> Path:
    root = Path(root).resolve()
    path = Path(path)
    try:
        parts = path.relative_to(root).parts
    except ValueError as exc:
        raise ValueError("Automation path escapes its trusted root.") from exc
    current = root
    for part in parts:
        if part in ("..", "."):
            raise ValueError("Automation path contains traversal.")
        current = current / part
        if current.is_symlink() or getattr(current, "is_junction", lambda: False)():
            raise ValueError("Automation paths must not contain links or junctions.")
        if current.resolve() != current:
            raise ValueError("Automation path resolves through an alias.")
        if current.is_file() and current.stat().st_nlink != 1:
            raise ValueError("Automation state files must not be hard-linked.")
    return path


def automation_root(project_root: Path, candidate: Path, kind: str) -> Path:
    if kind not in ("handoffs", "plans", "artifacts"):
        raise ValueError("Unknown automation state root.")
    root = Path(project_root).resolve()
    expected = root / "automation" / kind
    value = Path(candidate)
    value = value if value.is_absolute() else root / value
    if value != expected:
        raise ValueError("Automation state root must be automation/" + kind)
    return checked_path(root, value)
