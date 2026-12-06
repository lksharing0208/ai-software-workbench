"""Candidate promotion tests with controlled authorization and real file I/O."""
import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from runtime.state.lease import LeaseConflict
from runtime.state.promotion import promote_candidate


@unittest.skipUnless(os.name == "posix", "POSIX candidate writer only")
class PromotionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.task = "TASK-20261206-PROMOTION"
        self.candidate = self.root / "automation/artifacts" / self.task / "candidate"
        self.candidate.mkdir(parents=True)
        self.state = self.root / "state.json"
        self.state.write_text(json.dumps({"task_id": self.task}))
        self.grant = SimpleNamespace(task_id=self.task, workspace_root=str(self.candidate),
                                     lease_id="fixture", fencing_token=1)
        self.manager = SimpleNamespace(project_root=self.root,
                                       _state_path=Mock(return_value=self.state),
                                       _lock_path=Mock(return_value=self.root / "lock"),
                                       _validate_current=Mock())
        self.file = self.candidate / "source.txt"
        self.file.write_bytes(b"before")
        self.old = hashlib.sha256(b"before").hexdigest()

    def promote(self, value=b"after", expected=None, relative="source.txt"):
        return promote_candidate(self.manager, self.grant, relative,
                                 expected_sha256=self.old if expected is None else expected,
                                 replacement=value)

    def test_replace(self):
        self.assertEqual(hashlib.sha256(b"after").hexdigest(), self.promote())
        self.assertEqual(b"after", self.file.read_bytes())
        self.assertEqual(2, self.manager._validate_current.call_count)

    def test_create(self):
        result = promote_candidate(self.manager, self.grant, "new.txt",
                                   expected_sha256=None, replacement=b"new")
        self.assertEqual(hashlib.sha256(b"new").hexdigest(), result)
        self.assertEqual(b"new", (self.candidate / "new.txt").read_bytes())

    def test_delete(self):
        self.assertIsNone(self.promote(None))
        self.assertFalse(self.file.exists())

    def test_stale_token_at_entry(self):
        self.manager._validate_current.side_effect = LeaseConflict("stale")
        with self.assertRaises(LeaseConflict):
            self.promote()
        self.assertEqual(b"before", self.file.read_bytes())

    def test_expiry_at_final_check(self):
        self.manager._validate_current.side_effect = [None, LeaseConflict("expired")]
        with self.assertRaises(LeaseConflict):
            self.promote()
        self.assertEqual(b"before", self.file.read_bytes())
        self.assertEqual([self.file], list(self.candidate.iterdir()))

    def test_digest_drift(self):
        with self.assertRaises(LeaseConflict):
            self.promote(expected="0" * 64)
        self.assertEqual(b"before", self.file.read_bytes())

    def test_live_checkout_denied(self):
        self.grant.workspace_root = str(self.root)
        with self.assertRaises(LeaseConflict):
            self.promote()

    def test_forbidden_paths(self):
        for name in ("../source.txt", ".git/config", "handoffs/state.json", "automation/x", "/tmp/x"):
            with self.subTest(name=name), self.assertRaises(LeaseConflict):
                self.promote(relative=name)

    def test_symlink_denied(self):
        other = self.root / "assistant-state"
        other.write_bytes(b"before")
        self.file.unlink()
        self.file.symlink_to(other)
        with self.assertRaises((LeaseConflict, OSError)):
            self.promote()
        self.assertEqual(b"before", other.read_bytes())

    def test_hardlink_denied(self):
        other = self.root / "assistant-state"
        os.link(self.file, other)
        with self.assertRaises(LeaseConflict):
            self.promote()
        self.assertEqual(b"before", other.read_bytes())

    def test_sensitive_content_denied(self):
        marker = b"password=" + b"fixture-only-123456789"
        with self.assertRaises(LeaseConflict):
            self.promote(marker)
        self.assertEqual(b"before", self.file.read_bytes())


if __name__ == "__main__":
    unittest.main()
