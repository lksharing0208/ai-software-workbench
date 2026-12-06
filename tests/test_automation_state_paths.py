from pathlib import Path
from runtime.state.paths import automation_root, checked_path
import os
import tempfile
import unittest


class TestPaths(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.old = self.root / "handoffs"
        self.old.mkdir()
        (self.old / "ACTIVE_TASK.json").write_text("unchanged")

    def test_normal(self):
        self.assertEqual(automation_root(self.root, Path("automation/handoffs"), "handoffs"),
                         self.root / "automation/handoffs")

    def test_alias(self):
        with self.assertRaises(ValueError):
            automation_root(self.root, Path("handoffs"), "handoffs")

    def test_traversal(self):
        with self.assertRaises(ValueError):
            checked_path(self.root, self.root / "automation/../handoffs")

    def test_directory_symlink(self):
        (self.root / "automation").mkdir()
        try:
            (self.root / "automation/handoffs").symlink_to(self.old, target_is_directory=True)
        except OSError as exc:
            self.skipTest("symlink creation unavailable on test host: " + str(exc))
        with self.assertRaises(ValueError):
            automation_root(self.root, Path("automation/handoffs"), "handoffs")
        self.assertEqual((self.old / "ACTIVE_TASK.json").read_text(), "unchanged")

    def test_leaf_symlink(self):
        (self.root / "automation/handoffs").mkdir(parents=True)
        target = self.root / "automation/handoffs/state.json"
        try:
            target.symlink_to(self.old / "ACTIVE_TASK.json")
        except OSError as exc:
            self.skipTest("symlink creation unavailable on test host: " + str(exc))
        with self.assertRaises(ValueError):
            checked_path(self.root, target)

    def test_hardlink(self):
        (self.root / "automation/handoffs").mkdir(parents=True)
        target = self.root / "automation/handoffs/state.json"
        try:
            os.link(self.old / "ACTIVE_TASK.json", target)
        except OSError as exc:
            self.skipTest("hardlink creation unavailable on test host: " + str(exc))
        with self.assertRaises(ValueError):
            checked_path(self.root, target)

    def test_external(self):
        with self.assertRaises(ValueError):
            checked_path(self.root, self.root.parent / "outside")


if __name__ == "__main__":
    unittest.main()
