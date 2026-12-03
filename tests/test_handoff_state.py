from __future__ import annotations

import json
import multiprocessing
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from handoff_state import (
    HandoffConflictError, HandoffValidationError, atomic_write_json,
    compare_and_swap_active_task, initialize_state_if_absent, patch_state, sha256_bytes,
)


def sample_state(task_id: str) -> dict:
    return {
        "schema_version": "1.1.0", "task_id": task_id, "task_status": "RUNNING",
        "stage": "implementation",
        "writer_lease": {"status": "held", "lease_id": "lease-a", "fencing_token": 7},
        "authorization": {"authorized_actions": ["read_source"], "authorized_by": "owner"},
        "review_policy": {"excluded_reviewers": ["Neon"]},
        "retry_control": {"retry_count": 2, "max_retries": 3},
        "future_extension": {"must_survive": True},
        "handoff": {"state_revision": 1, "previous_state_sha": None},
        "updated_at": "2026-12-03T00:00:00Z",
    }


def concurrent_create(root: str, task_id: str, queue: Any) -> None:
    queue.put(initialize_state_if_absent(Path(root), task_id, sample_state(task_id)))


class HandoffStateTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / "handoffs").mkdir()

    def tearDown(self) -> None:
        self.temp.cleanup()

    def write_state(self, task_id: str, state: dict) -> Path:
        path = self.root / "handoffs" / task_id / "state.json"
        atomic_write_json(path, state)
        return path

    def test_create_initial_state_and_activate_only_when_pointer_empty(self) -> None:
        task = "TASK-20261203-FIRST"
        self.assertTrue(initialize_state_if_absent(self.root, task, sample_state(task)))
        pointer = json.loads((self.root / "handoffs" / "ACTIVE_TASK.json").read_text())
        self.assertEqual(task, pointer["active_task_id"])

    def test_create_does_not_overwrite_another_active_task(self) -> None:
        first, second = "TASK-20261203-FIRST", "TASK-20261203-SECOND"
        initialize_state_if_absent(self.root, first, sample_state(first))
        self.assertTrue(initialize_state_if_absent(self.root, second, sample_state(second)))
        pointer = json.loads((self.root / "handoffs" / "ACTIVE_TASK.json").read_text())
        self.assertEqual(first, pointer["active_task_id"])
        self.assertTrue((self.root / "handoffs" / second / "state.json").exists())

    def test_existing_state_is_never_rebuilt(self) -> None:
        task = "TASK-20261203-EXISTING"
        state = sample_state(task)
        state["authorization"]["authorized_actions"].append("test")
        path = self.write_state(task, state)
        before = path.read_bytes()
        self.assertFalse(initialize_state_if_absent(self.root, task, sample_state(task)))
        self.assertEqual(before, path.read_bytes())

    def test_patch_cas_preserves_lease_authorization_review_retry_and_unknown_fields(self) -> None:
        task = "TASK-20261203-PATCH"
        path = self.write_state(task, sample_state(task))
        old_sha = sha256_bytes(path.read_bytes())
        updated, new_sha = patch_state(
            self.root, task, {"stage": "verification"},
            expected_state_revision=1, expected_state_sha=old_sha,
        )
        self.assertEqual(2, updated["handoff"]["state_revision"])
        self.assertEqual(old_sha, updated["handoff"]["previous_state_sha"])
        self.assertEqual("held", updated["writer_lease"]["status"])
        self.assertEqual(7, updated["writer_lease"]["fencing_token"])
        self.assertEqual(["read_source"], updated["authorization"]["authorized_actions"])
        self.assertEqual(["Neon"], updated["review_policy"]["excluded_reviewers"])
        self.assertEqual(2, updated["retry_control"]["retry_count"])
        self.assertTrue(updated["future_extension"]["must_survive"])
        self.assertEqual(new_sha, sha256_bytes(path.read_bytes()))

    def test_stale_revision_rejected(self) -> None:
        task = "TASK-20261203-REVISION"
        state = sample_state(task)
        state["handoff"]["state_revision"] = 2
        path = self.write_state(task, state)
        with self.assertRaises(HandoffConflictError):
            patch_state(self.root, task, {"stage": "verification"},
                        expected_state_revision=1, expected_state_sha=sha256_bytes(path.read_bytes()))

    def test_stale_sha_rejected(self) -> None:
        task = "TASK-20261203-SHA"
        self.write_state(task, sample_state(task))
        with self.assertRaises(HandoffConflictError):
            patch_state(self.root, task, {"stage": "verification"},
                        expected_state_revision=1, expected_state_sha="0" * 64)

    def test_protected_security_fields_cannot_be_patched(self) -> None:
        task = "TASK-20261203-PROTECTED"
        path = self.write_state(task, sample_state(task))
        with self.assertRaises(HandoffValidationError):
            patch_state(self.root, task, {"authorization": {"authorized_actions": ["push"]}},
                        expected_state_revision=1, expected_state_sha=sha256_bytes(path.read_bytes()))

    def test_identity_cannot_be_verified_by_patch(self) -> None:
        task = "TASK-20261203-IDENTITY"
        path = self.write_state(task, sample_state(task))
        with self.assertRaises(HandoffValidationError):
            patch_state(self.root, task, {"last_hop": {"identity_verified": True}},
                        expected_state_revision=1, expected_state_sha=sha256_bytes(path.read_bytes()))

    def test_identity_status_cannot_be_forged_by_patch(self) -> None:
        task = "TASK-20261203-IDENTITY-STATUS"
        path = self.write_state(task, sample_state(task))
        with self.assertRaises(HandoffValidationError):
            patch_state(self.root, task, {"next_hop": {"identity_status": "VERIFIED",
                        "identity_evidence_sha256": "a" * 64}},
                        expected_state_revision=1, expected_state_sha=sha256_bytes(path.read_bytes()))

    def test_runtime_model_id_cannot_be_supplied_without_provider_evidence(self) -> None:
        task = "TASK-20261203-RUNTIME-ID"
        path = self.write_state(task, sample_state(task))
        with self.assertRaises(HandoffValidationError):
            patch_state(self.root, task, {"next_hop": {"runtime_model_id": "model-x"}},
                        expected_state_revision=1, expected_state_sha=sha256_bytes(path.read_bytes()))

    def test_active_pointer_compare_and_swap_rejects_stale_owner(self) -> None:
        first, second = "TASK-20261203-ACTIVE-A", "TASK-20261203-ACTIVE-B"
        initialize_state_if_absent(self.root, first, sample_state(first))
        initialize_state_if_absent(self.root, second, sample_state(second))
        first_path = self.root / "handoffs" / first / "state.json"
        with self.assertRaises(HandoffConflictError):
            patch_state(self.root, first, {"stage": "verification"},
                        expected_state_revision=1, expected_state_sha=sha256_bytes(first_path.read_bytes()),
                        expected_active_task_id=second, new_active_task_id=first)

    def test_active_task_switch_requires_old_task_paused(self) -> None:
        first, second = "TASK-20261203-SWITCH-A", "TASK-20261203-SWITCH-B"
        initialize_state_if_absent(self.root, first, sample_state(first))
        initialize_state_if_absent(self.root, second, sample_state(second))
        with self.assertRaises(HandoffConflictError):
            compare_and_swap_active_task(self.root, expected_active_task_id=first, new_active_task_id=second)
        first_path = self.root / "handoffs" / first / "state.json"
        patch_state(self.root, first, {"task_status": "PAUSED"},
                    expected_state_revision=1, expected_state_sha=sha256_bytes(first_path.read_bytes()))
        compare_and_swap_active_task(self.root, expected_active_task_id=first, new_active_task_id=second)
        pointer = json.loads((self.root / "handoffs" / "ACTIVE_TASK.json").read_text())
        self.assertEqual(second, pointer["active_task_id"])

    def test_patch_and_active_switch_use_expected_owner_and_revision(self) -> None:
        first, second = "TASK-20261203-PATCH-SWITCH-A", "TASK-20261203-PATCH-SWITCH-B"
        initialize_state_if_absent(self.root, first, sample_state(first))
        initialize_state_if_absent(self.root, second, sample_state(second))
        first_path = self.root / "handoffs" / first / "state.json"
        updated, _ = patch_state(
            self.root, first, {"task_status": "PAUSED"},
            expected_state_revision=1, expected_state_sha=sha256_bytes(first_path.read_bytes()),
            expected_active_task_id=first, new_active_task_id=second,
        )
        self.assertEqual("PAUSED", updated["task_status"])
        pointer = json.loads((self.root / "handoffs" / "ACTIVE_TASK.json").read_text())
        self.assertEqual(second, pointer["active_task_id"])

    def test_assistant_and_automation_state_namespaces_are_independent(self) -> None:
        task = "TASK-20261203-SAME-ID"
        assistant = sample_state(task)
        assistant["project"] = {"id": "finance-assistant", "name": "Finance Assistant"}
        automation = sample_state(task)
        automation["project"] = {"id": "finance-auto", "name": "Finance Automation"}
        initialize_state_if_absent(self.root, task, assistant, handoff_root=Path("handoffs"))
        initialize_state_if_absent(self.root, task, automation, handoff_root=Path("automation/handoffs"))
        assistant_pointer = json.loads((self.root / "handoffs" / "ACTIVE_TASK.json").read_text())
        automation_pointer = json.loads((self.root / "automation" / "handoffs" / "ACTIVE_TASK.json").read_text())
        assistant_state = json.loads((self.root / "handoffs" / task / "state.json").read_text())
        automation_state = json.loads((self.root / "automation" / "handoffs" / task / "state.json").read_text())
        self.assertEqual(task, assistant_pointer["active_task_id"])
        self.assertEqual(task, automation_pointer["active_task_id"])
        self.assertEqual(f"automation/handoffs/{task}/state.json", automation_pointer["state_path"])
        self.assertNotEqual(assistant_state["project"], automation_state["project"])

    def test_pointer_uses_project_relative_path_through_directory_alias(self) -> None:
        with tempfile.TemporaryDirectory() as parent:
            alias = Path(parent) / "workspace"
            try:
                alias.symlink_to(self.root.resolve(), target_is_directory=True)
            except OSError as exc:
                self.skipTest(f"directory symlinks unavailable: {exc}")
            task = "TASK-20261203-ALIAS"
            root = Path("automation/handoffs")
            initialize_state_if_absent(alias, task, sample_state(task), handoff_root=root)
            pointer_path = alias / root / "ACTIVE_TASK.json"
            expected_path = (root / task / "state.json").as_posix()
            self.assertEqual(expected_path, json.loads(pointer_path.read_text())["state_path"])
            compare_and_swap_active_task(alias, expected_active_task_id=task,
                                         new_active_task_id=task, handoff_root=root)
            self.assertEqual(expected_path, json.loads(pointer_path.read_text())["state_path"])
            patch_state(alias, task, {"stage": "verification"}, expected_state_revision=1,
                        expected_state_sha=sha256_bytes((alias / expected_path).read_bytes()),
                        expected_active_task_id=task, new_active_task_id=task, handoff_root=root)
            self.assertEqual(expected_path, json.loads(pointer_path.read_text())["state_path"])

    def test_concurrent_task_creation_never_overwrites_active_pointer(self) -> None:
        context = multiprocessing.get_context("spawn")
        queue = context.Queue()
        tasks = ["TASK-20261203-RACE-A", "TASK-20261203-RACE-B"]
        processes = [context.Process(target=concurrent_create, args=(str(self.root), task, queue)) for task in tasks]
        for process in processes:
            process.start()
        for process in processes:
            process.join(15)
            self.assertEqual(0, process.exitcode)
        self.assertEqual([True, True], sorted(queue.get(timeout=3) for _ in processes))
        pointer = json.loads((self.root / "handoffs" / "ACTIVE_TASK.json").read_text())
        self.assertIn(pointer["active_task_id"], tasks)
        for task in tasks:
            self.assertTrue((self.root / "handoffs" / task / "state.json").is_file())


    def test_task_id_path_traversal_is_rejected(self) -> None:
        with self.assertRaises(HandoffValidationError):
            initialize_state_if_absent(self.root, "../../outside", sample_state("TASK-20261203-SAFE"))

    def test_terminal_task_cannot_be_activated(self) -> None:
        task = "TASK-20261203-TERMINAL"
        state = sample_state(task)
        state["task_status"] = "COMPLETED"
        self.write_state(task, state)
        with self.assertRaises(HandoffValidationError):
            patch_state(
                self.root, task, {"stage": "delivery"},
                expected_state_revision=1,
                expected_state_sha=sha256_bytes((self.root / "handoffs" / task / "state.json").read_bytes()),
                expected_active_task_id=None, new_active_task_id=task,
            )

    def test_frozen_repository_sha_cannot_be_changed_by_patch(self) -> None:
        task = "TASK-20261203-FROZEN-SHA"
        state = sample_state(task)
        state["repos"] = {"primary": {"sha": "1" * 40, "observed_head_sha": "1" * 40}}
        path = self.write_state(task, state)
        with self.assertRaises(HandoffValidationError):
            patch_state(self.root, task, {"repos": {"primary": {"sha": "2" * 40}}},
                        expected_state_revision=1, expected_state_sha=sha256_bytes(path.read_bytes()))

    def test_active_terminal_transition_requires_active_pointer_cas(self) -> None:
        task = "TASK-20261203-ACTIVE-COMPLETE"
        initialize_state_if_absent(self.root, task, sample_state(task))
        state_path = self.root / "handoffs" / task / "state.json"
        with self.assertRaises(HandoffValidationError):
            patch_state(self.root, task, {"task_status": "COMPLETED"},
                        expected_state_revision=1, expected_state_sha=sha256_bytes(state_path.read_bytes()))
        updated, _ = patch_state(
            self.root, task, {"task_status": "COMPLETED"},
            expected_state_revision=1, expected_state_sha=sha256_bytes(state_path.read_bytes()),
            expected_active_task_id=task, new_active_task_id=None,
        )
        self.assertEqual("COMPLETED", updated["task_status"])
        pointer = json.loads((self.root / "handoffs" / "ACTIVE_TASK.json").read_text())
        self.assertIsNone(pointer["active_task_id"])


    def test_handoff_root_cannot_escape_project_root(self) -> None:
        outside = Path(self.temp.name).parent / "outside-handoffs"
        with self.assertRaises(HandoffValidationError):
            initialize_state_if_absent(self.root, "TASK-20261203-OUTSIDE", sample_state("TASK-20261203-OUTSIDE"),
                                       handoff_root=outside)

    def test_create_rolls_back_state_when_active_pointer_write_fails(self) -> None:
        task = "TASK-20261203-CREATE-ROLLBACK"
        original = __import__("handoff_state").atomic_write_json
        def fail_active(path, value):
            if path.name == "ACTIVE_TASK.json":
                raise OSError("simulated ACTIVE_TASK replace failure")
            return original(path, value)
        with mock.patch("handoff_state.atomic_write_json", side_effect=fail_active):
            with self.assertRaises(OSError):
                initialize_state_if_absent(self.root, task, sample_state(task))
        self.assertFalse((self.root / "handoffs" / task / "state.json").exists())
        pointer_path = self.root / "handoffs" / "ACTIVE_TASK.json"
        self.assertFalse(pointer_path.exists())

    def test_patch_rolls_back_state_when_active_pointer_write_fails(self) -> None:
        task = "TASK-20261203-PATCH-ROLLBACK"
        initialize_state_if_absent(self.root, task, sample_state(task))
        state_path = self.root / "handoffs" / task / "state.json"
        pointer_path = self.root / "handoffs" / "ACTIVE_TASK.json"
        before_state = state_path.read_bytes()
        before_pointer = pointer_path.read_bytes()
        original = __import__("handoff_state").atomic_write_json
        def fail_active(path, value):
            if path.name == "ACTIVE_TASK.json":
                raise OSError("simulated ACTIVE_TASK replace failure")
            return original(path, value)
        with mock.patch("handoff_state.atomic_write_json", side_effect=fail_active):
            with self.assertRaises(OSError):
                patch_state(
                    self.root, task, {"task_status": "COMPLETED"},
                    expected_state_revision=1, expected_state_sha=sha256_bytes(before_state),
                    expected_active_task_id=task, new_active_task_id=None,
                )
        self.assertEqual(before_state, state_path.read_bytes())
        self.assertEqual(before_pointer, pointer_path.read_bytes())

    def test_atomic_replace_failure_keeps_original(self) -> None:
        target = self.root / "atomic.json"
        atomic_write_json(target, {"old": True})
        original = target.read_bytes()
        with mock.patch("handoff_state.os.replace", side_effect=OSError("simulated failure")):
            with self.assertRaises(OSError):
                atomic_write_json(target, {"new": True})
        self.assertEqual(original, target.read_bytes())


if __name__ == "__main__":
    unittest.main()
