from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "build_handoff.py"


def run_git(repo: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True)


class BuildHandoffIntegrationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.repo = Path(self.temp.name)
        run_git(self.repo, "init", "-q")
        run_git(self.repo, "config", "user.email", "test@example.invalid")
        run_git(self.repo, "config", "user.name", "Handoff Test")
        (self.repo / "README.md").write_text("fixture\n", encoding="utf-8")
        run_git(self.repo, "add", "README.md")
        run_git(self.repo, "commit", "-m", "fixture")
        run_git(self.repo, "remote", "add", "origin", "https://example.invalid/owner/repo.git")

    def tearDown(self) -> None:
        self.temp.cleanup()

    def build(self, task_id: str, *extra: str) -> None:
        subprocess.run(
            [sys.executable, str(SCRIPT), "--project-root", str(self.repo), "--task-id", task_id, *extra],
            check=True, capture_output=True, text=True,
        )

    def test_secret_in_tracked_diff_blocks_evidence_creation(self) -> None:
        fake_token = "ghp_" + ("A" * 40)
        (self.repo / "README.md").write_text("api_key = \"" + ("B" * 28) + "\"\n" + fake_token + "\n", encoding="utf-8")
        result = subprocess.run(
            [sys.executable, str(SCRIPT), "--project-root", str(self.repo), "--task-id", "TASK-20261203-SECRET"],
            capture_output=True, text=True, check=False,
        )
        self.assertNotEqual(0, result.returncode)
        self.assertIn("Diff blocked", result.stderr)
        self.assertNotIn(fake_token, result.stderr)
        self.assertFalse((self.repo / "handoffs" / "TASK-20261203-SECRET" / "state.json").exists())

    def test_refresh_does_not_rebuild_state_or_steal_active_pointer(self) -> None:
        first, second = "TASK-20261203-FIRST", "TASK-20261203-SECOND"
        self.build(first, "--last-model-id", "requested-neon-profile")
        state_path = self.repo / "handoffs" / first / "state.json"
        state = json.loads(state_path.read_text(encoding="utf-8"))
        self.assertEqual("requested-neon-profile", state["last_hop"]["requested_model_id"])
        self.assertIsNone(state["last_hop"]["runtime_model_id"])
        self.assertFalse(state["last_hop"]["identity_verified"])
        state["writer_lease"] = {"status": "held", "lease_id": "active-lease", "fencing_token": 9}
        state["authorization"] = {"authorized_actions": ["read_source", "test"], "authorized_by": "human"}
        state["review_policy"] = {"excluded_reviewers": ["Carbon"]}
        state["retry_control"]["retry_count"] = 2
        state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        before_state = state_path.read_bytes()
        active_path = self.repo / "handoffs" / "ACTIVE_TASK.json"
        before_active = active_path.read_bytes()
        evidence_path = self.repo / "handoffs" / first / "evidence-bundle.md"
        prompt_path = self.repo / "handoffs" / first / "next-prompt.md"
        before_evidence = evidence_path.read_bytes()
        before_prompt = prompt_path.read_bytes()

        self.build(first, "--title", "attempted replacement", "--task-status", "COMPLETED")
        self.assertEqual(before_state, state_path.read_bytes())
        self.assertEqual(before_active, active_path.read_bytes())
        self.assertEqual(before_evidence, evidence_path.read_bytes())
        self.assertEqual(before_prompt, prompt_path.read_bytes())

        (self.repo / "README.md").write_text("changed after freeze\n", encoding="utf-8")
        drift = subprocess.run(
            [sys.executable, str(SCRIPT), "--project-root", str(self.repo), "--task-id", first],
            capture_output=True, text=True, check=False,
        )
        self.assertNotEqual(0, drift.returncode)
        self.assertIn("diff_sha256 changed", drift.stderr)
        self.assertEqual(before_state, state_path.read_bytes())
        self.assertEqual(before_active, active_path.read_bytes())
        self.assertEqual(before_evidence, evidence_path.read_bytes())

        self.build(second)
        active = json.loads(active_path.read_text(encoding="utf-8"))
        self.assertEqual(first, active["active_task_id"])
        second_state = json.loads((self.repo / "handoffs" / second / "state.json").read_text(encoding="utf-8"))
        self.assertEqual("RUNNING", second_state["task_status"])


if __name__ == "__main__":
    unittest.main()
