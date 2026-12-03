from __future__ import annotations

import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from runtime.cli.antigravity import AntigravityAdapter
from runtime.cli.base import CliCapabilities
from runtime.cli.codex import CodexAdapter
from runtime.security.sandbox import _issue_sandbox_capability


class CliAdapterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.workspace = Path(self.temp.name)
        now = datetime.now(timezone.utc)
        self.sandbox = _issue_sandbox_capability(
            provider="test-only", platform="linux", workspace_root=self.workspace,
            verified_at=now.isoformat(), expires_at=(now + timedelta(minutes=5)).isoformat(),
            proof=b"synthetic unit test proof",
            operations=frozenset({"review", "write_workspace", "agy_auto"}),
        )

    def tearDown(self) -> None:
        self.temp.cleanup()

    def agy_settings(self) -> Path:
        from runtime.cli.antigravity import AntigravityAdapter
        path = self.workspace / "settings.json"
        path.write_text(json.dumps({"permissions": {"deny": sorted(AntigravityAdapter.REQUIRED_DENY_RULES)}}), encoding="utf-8")
        return path

    def test_codex_reviewer_is_read_only_and_never_bypasses_approval(self) -> None:
        adapter = CodexAdapter()
        caps = CliCapabilities(
            engine="codex", executable="codex", version="codex 1.0.0", available=True,
            supported_flags=frozenset({"--sandbox", "--ask-for-approval", "--ephemeral", "--json", "--cd", "--model", "--config"}),
        )
        argv = adapter.build_exec_argv(
            caps, workspace_root=self.workspace, prompt="Review the frozen diff",
            model_id="requested-model", role="reviewer", sandbox=self.sandbox,
        )
        self.assertIn("read-only", argv)
        self.assertIn("never", argv)
        self.assertNotIn("--dangerously-bypass-approvals-and-sandbox", argv)
        self.assertNotIn("--yolo", argv)
        self.assertIn("sandbox_workspace_write.network_access=false", argv)

    def test_codex_writer_uses_workspace_write_only(self) -> None:
        adapter = CodexAdapter()
        caps = CliCapabilities(
            engine="codex", executable="codex", version="codex 1.0.0", available=True,
            supported_flags=frozenset({"--sandbox", "--ask-for-approval", "--ephemeral", "--json", "--cd", "--model", "--config"}),
        )
        argv = adapter.build_exec_argv(
            caps, workspace_root=self.workspace, prompt="Implement the approved change",
            model_id="requested-model", role="implementer", sandbox=self.sandbox,
        )
        self.assertIn("workspace-write", argv)
        self.assertNotIn("danger-full-access", argv)

    def test_agy_writer_requires_verified_auto_mode_and_sandbox(self) -> None:
        adapter = AntigravityAdapter()
        caps = CliCapabilities(
            engine="antigravity", executable="agy", version="agy 1.5.0", available=True,
            supported_flags=frozenset({"--mode", "--model", "--effort", "--print", "--output-format", "--print-timeout", "--sandbox"}),
            sandbox_status="UNKNOWN", auto_mode_status="UNKNOWN",
        )
        with self.assertRaises(RuntimeError):
            adapter.build_print_argv(
                caps, workspace_root=self.workspace, prompt="Implement", model_id="requested-model",
                effort="xhigh", role="implementer", timeout_seconds=600, sandbox=self.sandbox,
                settings_path=self.agy_settings(),
            )

    def test_agy_missing_permission_deny_rules_fail_closed(self) -> None:
        adapter = AntigravityAdapter()
        path = self.workspace / "weak-settings.json"
        path.write_text(json.dumps({"permissions": {"deny": ["command(sudo)"]}}), encoding="utf-8")
        ok, missing = adapter.validate_permission_settings(path)
        self.assertFalse(ok)
        self.assertIn("unsandboxed(*)", missing)

    def test_agy_reviewer_uses_plan_mode_and_sandboxed_review_scope(self) -> None:
        adapter = AntigravityAdapter()
        caps = CliCapabilities(
            engine="antigravity", executable="agy", version="agy 1.5.0", available=True,
            supported_flags=frozenset({"--mode", "--model", "--effort", "--print", "--output-format", "--print-timeout", "--sandbox", "--agent"}),
            sandbox_status="UNKNOWN", auto_mode_status="UNKNOWN",
        )
        argv = adapter.build_print_argv(
            caps, workspace_root=self.workspace, prompt="Review only", model_id="requested-model",
            effort="high", role="reviewer", timeout_seconds=600, sandbox=self.sandbox,
            settings_path=self.agy_settings(), agent_name="reviewer",
        )
        self.assertIn("plan", argv)
        self.assertIn("--sandbox", argv)
        self.assertNotIn("--dangerously-skip-permissions", argv)


if __name__ == "__main__":
    unittest.main()
