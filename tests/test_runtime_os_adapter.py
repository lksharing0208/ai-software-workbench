from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from runtime.os_adapter import ExecutionBlocked, ExecutionSpec, ProcessSupervisor, _safe_environment, _validate_argv
from runtime.security.sandbox import SandboxRequiredError


class OsAdapterTests(unittest.TestCase):
    def test_permission_bypass_flags_are_rejected(self) -> None:
        with self.assertRaises(ExecutionBlocked):
            _validate_argv(["codex", "exec", "--yolo", "do work"])
        with self.assertRaises(ExecutionBlocked):
            _validate_argv(["agy", "--dangerously-skip-permissions"])

    def test_danger_full_access_is_rejected(self) -> None:
        with self.assertRaises(ExecutionBlocked):
            _validate_argv(["codex", "exec", "--sandbox", "danger-full-access"])

    def test_environment_is_allowlisted(self) -> None:
        with self.assertRaises(ExecutionBlocked):
            _safe_environment((), {"UNTRUSTED_CUSTOM_ENV": "value"})

    def test_execution_requires_sandbox_attestation(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            spec = ExecutionSpec(
                argv=["python", "-c", "print('should not run')"],
                cwd=root,
                workspace_root=root,
                timeout_seconds=10,
                operation="write_workspace",
                sandbox=None,
            )
            with self.assertRaises(SandboxRequiredError):
                ProcessSupervisor().run(spec)

    def test_process_cwd_must_be_inside_approved_worktree(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "worktree"
            outside = Path(temp) / "outside"
            root.mkdir()
            outside.mkdir()
            spec = ExecutionSpec(
                argv=["python", "-c", "print('should not run')"],
                cwd=outside,
                workspace_root=root,
                timeout_seconds=10,
                operation="write_workspace",
                sandbox=None,
            )
            with self.assertRaises(ExecutionBlocked):
                ProcessSupervisor().run(spec)


if __name__ == "__main__":
    unittest.main()
