from __future__ import annotations

import hashlib
import json
import socket
import tempfile
import unittest
from unittest import mock
from datetime import datetime, timedelta, timezone
from pathlib import Path

from runtime.state.lease import LeaseConflict, LeaseError, LeaseManager


class LeaseManagerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name).resolve()
        self.workspace = self.root / "repos" / "sample"
        self.workspace.mkdir(parents=True)
        self.source = self.workspace / "src"
        self.source.mkdir()
        self.task_id = "TASK-20261203-LEASE"
        self.state_path = self.root / "automation" / "handoffs" / self.task_id / "state.json"
        self.state_path.parent.mkdir(parents=True)
        self.write_state({
            "task_id": self.task_id,
            "handoff": {"state_revision": 1},
            "writer_lease": {"status": "free"},
        })
        self.manager = LeaseManager(self.root, workspace_roots=(self.workspace,))

    def tearDown(self) -> None:
        self.temp.cleanup()

    def write_state(self, state: dict) -> None:
        self.state_path.write_text(json.dumps(state, sort_keys=True), encoding="utf-8")

    def snapshot(self) -> tuple[dict, int, str]:
        raw = self.state_path.read_bytes()
        state = json.loads(raw.decode("utf-8"))
        return state, state["handoff"]["state_revision"], hashlib.sha256(raw).hexdigest()

    def acquire(self):
        _, revision, digest = self.snapshot()
        return self.manager.acquire(
            self.task_id,
            expected_revision=revision,
            expected_sha256=digest,
            owner="runtime-worker",
            workspace_root=self.workspace,
            scope=["src"],
            ttl_seconds=300,
        )

    def test_acquire_heartbeat_release_and_fencing_token_increment(self) -> None:
        first = self.acquire()
        self.assertEqual(1, first.fencing_token)
        heartbeat = self.manager.heartbeat(self.task_id, first.lease_id, first.fencing_token, 300)
        self.assertGreater(heartbeat.state_revision, first.state_revision)
        self.manager.release(self.task_id, first.lease_id, first.fencing_token)
        second = self.acquire()
        self.assertEqual(2, second.fencing_token)

    def test_second_writer_cannot_acquire_active_lease(self) -> None:
        self.acquire()
        with self.assertRaises(LeaseConflict):
            self.acquire()

    def test_stale_fencing_token_cannot_release_current_lease(self) -> None:
        grant = self.acquire()
        with self.assertRaises(LeaseConflict):
            self.manager.release(self.task_id, grant.lease_id, grant.fencing_token + 1)

    def test_expired_dead_local_process_can_be_reclaimed(self) -> None:
        now = datetime.now(timezone.utc)
        old = {
            "status": "held",
            "lease_id": "old-lease",
            "fencing_token": 7,
            "owner": "dead-worker",
            "host_id": socket.gethostname(),
            "process_id": 2**30,
            "process_start_token": "not-the-current-process",
            "expires_at": (now - timedelta(minutes=1)).isoformat(),
            "scope": ["src"],
        }
        self.write_state({
            "task_id": self.task_id,
            "handoff": {"state_revision": 4, "lease_fencing_token": 7},
            "writer_lease": old,
        })
        with mock.patch("runtime.state.lease._process_identity_alive", return_value=False):
            grant = self.acquire()
        self.assertEqual(8, grant.fencing_token)

    def test_expired_remote_lease_is_not_reclaimed(self) -> None:
        now = datetime.now(timezone.utc)
        self.write_state({
            "task_id": self.task_id,
            "handoff": {"state_revision": 4, "lease_fencing_token": 7},
            "writer_lease": {
                "status": "held", "lease_id": "remote", "fencing_token": 7,
                "owner": "remote-worker", "host_id": "another-host",
                "process_id": 12345, "process_start_token": "unknown",
                "expires_at": (now - timedelta(minutes=1)).isoformat(), "scope": ["src"],
            },
        })
        with self.assertRaises(LeaseConflict):
            self.acquire()

    def test_write_target_must_be_inside_lease_scope(self) -> None:
        grant = self.acquire()
        self.manager.assert_current(
            self.task_id, grant.lease_id, grant.fencing_token,
            self.source / "Main.java", self.workspace,
        )
        outside = self.workspace / "secrets" / "token.txt"
        with self.assertRaises(LeaseConflict):
            self.manager.assert_current(
                self.task_id, grant.lease_id, grant.fencing_token, outside, self.workspace,
            )

    def test_automation_lease_does_not_touch_assistant_handoffs(self) -> None:
        assistant_state = self.root / "handoffs" / self.task_id / "state.json"
        assistant_state.parent.mkdir(parents=True)
        assistant_state.write_text('{"owner":"assistant"}', encoding="utf-8")
        before = assistant_state.read_bytes()
        self.acquire()
        self.assertEqual(before, assistant_state.read_bytes())

    def test_state_root_cannot_alias_assistant(self) -> None:
        with self.assertRaises(LeaseError):
            LeaseManager(self.root, state_root=Path("handoffs"))

    def test_cross_task_writer_is_serialized(self) -> None:
        first = self.acquire()
        other_id = "TASK-20261203-OTHER"
        other = self.state_path.parent.parent / other_id / "state.json"
        other.parent.mkdir()
        other.write_text(json.dumps({"task_id": other_id, "handoff": {"state_revision": 1},
                                     "writer_lease": {"status": "free"}}), encoding="utf-8")
        raw = other.read_bytes()
        kwargs = dict(expected_revision=1, expected_sha256=hashlib.sha256(raw).hexdigest(),
                      owner="other", workspace_root=self.workspace, scope=["src"])
        with self.assertRaises(LeaseConflict):
            self.manager.acquire(other_id, **kwargs)
        self.manager.release(self.task_id, first.lease_id, first.fencing_token)
        second = self.manager.acquire(other_id, **kwargs)
        self.assertEqual(other_id, second.task_id)

    def test_state_root_cannot_escape_project_root(self) -> None:
        with self.assertRaises(LeaseError):
            LeaseManager(self.root, state_root=self.root.parent / "outside")


if __name__ == "__main__":
    unittest.main()
