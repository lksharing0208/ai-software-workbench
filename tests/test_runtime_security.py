from __future__ import annotations

import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from runtime.security.content_scan import redact_sensitive_text, scan_text, summarize_findings
from runtime.security.policy import (
    DecisionStatus, Operation, PolicyContext, evaluate_operation,
)
from runtime.security.sandbox import (
    CapabilityStatus, SandboxCapability, SandboxRequiredError,
    _issue_sandbox_capability, require_sandbox,
)


class ContentScanTests(unittest.TestCase):
    def test_detects_multiple_secret_classes_without_returning_values(self) -> None:
        fake_token = "ghp_" + ("A" * 40)
        content = "\n".join([
            "Authorization: Bearer abcdefghijklmnopqrstuvwxyz123456",
            "api_key = " + ("B" * 28),
            fake_token,
            "-----BEGIN PRIVATE KEY-----",
            "https://user:password-value-123@host.invalid/path",
        ])
        findings = scan_text(content)
        kinds = {item.kind for item in findings}
        self.assertIn("authorization_header", kinds)
        self.assertIn("credential_assignment", kinds)
        self.assertIn("github_token", kinds)
        self.assertIn("private_key", kinds)
        self.assertIn("credential_url", kinds)
        summary = summarize_findings(findings)
        self.assertNotIn(fake_token, summary)
        self.assertNotIn("password-value-123", summary)

    def test_redaction_removes_detected_secret_values(self) -> None:
        fake_token = "ghp_" + ("C" * 40)
        redacted = redact_sensitive_text("token=" + ("D" * 24) + "\n" + fake_token)
        self.assertNotIn(fake_token, redacted)
        self.assertNotIn("D" * 24, redacted)


class PolicyTests(unittest.TestCase):
    def test_authorized_workspace_write_is_allowed(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            target = root / "src" / "Main.java"
            target.parent.mkdir()
            target.write_text("class Main {}", encoding="utf-8")
            context = PolicyContext(
                project_root=root,
                allowed_actions=frozenset({"write_workspace"}),
                allowed_paths=(root,),
                risk_level="L2",
            )
            decision = evaluate_operation(Operation.WRITE_WORKSPACE, context, target)
            self.assertEqual(DecisionStatus.ALLOW, decision.status)

    def test_path_outside_project_root_is_denied(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "project"
            outside = Path(temp) / "outside"
            root.mkdir()
            outside.mkdir()
            context = PolicyContext(
                project_root=root,
                allowed_actions=frozenset({"write_workspace"}),
                allowed_paths=(outside,),
                risk_level="L2",
            )
            decision = evaluate_operation(Operation.WRITE_WORKSPACE, context, outside / "x.py")
            self.assertEqual(DecisionStatus.DENY, decision.status)

    def test_unknown_risk_and_unauthorized_action_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            context = PolicyContext(
                project_root=root, allowed_actions=frozenset({"read_source"}),
                allowed_paths=(root,), risk_level="UNKNOWN",
            )
            decision = evaluate_operation(Operation.READ_SOURCE, context, root)
            self.assertEqual(DecisionStatus.DENY, decision.status)

    def test_high_risk_write_requires_human_approval(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            context = PolicyContext(
                project_root=root,
                allowed_actions=frozenset({"write_workspace"}),
                allowed_paths=(root,),
                risk_level="L3",
            )
            decision = evaluate_operation(Operation.WRITE_WORKSPACE, context, root)
            self.assertEqual(DecisionStatus.REQUIRE_APPROVAL, decision.status)

    def test_git_push_is_hard_denied_even_if_task_authorized(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            context = PolicyContext(
                project_root=root,
                allowed_actions=frozenset({"git_push"}),
                risk_level="L1",
            )
            decision = evaluate_operation(Operation.GIT_PUSH, context)
            self.assertEqual(DecisionStatus.DENY, decision.status)


class SandboxTests(unittest.TestCase):
    def test_unknown_capability_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            unknown = SandboxCapability(
                status=CapabilityStatus.UNKNOWN, provider="none", platform="unknown",
                workspace_root=str(root.resolve()),
            )
            with self.assertRaises(SandboxRequiredError):
                require_sandbox(unknown, root, "write_workspace")

    def test_runtime_issued_capability_is_bound_to_workspace_and_operation(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            now = datetime.now(timezone.utc)
            capability = _issue_sandbox_capability(
                provider="test-only",
                platform="linux",
                workspace_root=root,
                verified_at=now.isoformat(),
                expires_at=(now + timedelta(minutes=5)).isoformat(),
                proof=b"synthetic unit test proof",
                operations=frozenset({"review"}),
            )
            require_sandbox(capability, root, "review", now=now)
            with self.assertRaises(SandboxRequiredError):
                require_sandbox(capability, root, "write_workspace", now=now)

    def test_network_enabled_attestation_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            now = datetime.now(timezone.utc)
            capability = _issue_sandbox_capability(
                provider="test-only", platform="linux", workspace_root=root,
                verified_at=now.isoformat(), expires_at=(now + timedelta(minutes=5)).isoformat(),
                proof=b"proof", operations=frozenset({"write_workspace"}), network_access=True,
            )
            with self.assertRaises(SandboxRequiredError):
                require_sandbox(capability, root, "write_workspace", now=now)

    def test_capability_cannot_be_forged_by_replacing_signature(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            now = datetime.now(timezone.utc)
            issued = _issue_sandbox_capability(
                provider="test-only", platform="linux", workspace_root=root,
                verified_at=now.isoformat(), expires_at=(now + timedelta(minutes=5)).isoformat(),
                proof=b"proof", operations=frozenset({"review"}),
            )
            forged = SandboxCapability(**{**issued.__dict__, "signature": "0" * 64})
            with self.assertRaises(SandboxRequiredError):
                require_sandbox(forged, root, "review", now=now)


if __name__ == "__main__":
    unittest.main()
