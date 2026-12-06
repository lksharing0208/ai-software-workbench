"""Regression: retired public Track B entry must fail before any side effects."""
from __future__ import annotations

import argparse
import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from runtime.auto import runner
from runtime.config import Blocked


class LegacyTrackIsolationTests(unittest.TestCase):
    def test_public_api_all_actions_and_input_forms(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pointer = root / "handoffs" / "ACTIVE_TASK.json"
            pointer.parent.mkdir()
            pointer.write_bytes(b'{"task_id":"ASSISTANT"}')
            previous = root / "handoffs" / "TASK-20261206-OLD" / "state.json"
            previous.parent.mkdir()
            previous.write_bytes(b'{"legacy":true}')
            before = {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()}
            dirs_before = {str(p.relative_to(root)) for p in root.rglob("*") if p.is_dir()}
            for action in ("plan", "goal", "refine"):
                for form in ("natural", "spec", "existing"):
                    with self.subTest(action=action, form=form):
                        args = argparse.Namespace(action=action, config=root / "nonexistent.json",
                            task_id="TASK-20261206-OLD",
                            spec=root / "nonexistent-spec.json" if form == "spec" else None,
                            goal_text="change" if form == "natural" else None,
                            feedback="refine" if form == "natural" and action == "refine" else None)
                        with contextlib.ExitStack() as stack:
                            spies = [stack.enter_context(mock.patch.object(runner, name))
                                     for name in ("adapter", "load", "exclusive", "auto_explore_spec",
                                                  "freeze", "persist", "write", "invoke", "models",
                                                  "materialize", "git", "gate")]
                            with self.assertRaisesRegex(Blocked, "TRACK_B_LEGACY_DISABLED"):
                                runner.run(args)
                            for spy in spies:
                                spy.assert_not_called()
                        self.assertEqual(before, {str(p.relative_to(root)): p.read_bytes()
                                                 for p in root.rglob("*") if p.is_file()})
                        self.assertEqual(dirs_before, {str(p.relative_to(root)) for p in root.rglob("*") if p.is_dir()})

    def test_cli_all_actions_exit_two(self):
        for action in ("plan", "goal", "refine"):
            with self.subTest(action=action), mock.patch("sys.argv", [
                    "runner", action, "--config", "not-present.json", "--task-id", "TASK-20261206-OLD"
                ]), contextlib.redirect_stderr(io.StringIO()) as err:
                with self.assertRaises(SystemExit) as exc:
                    runner.main()
                self.assertEqual(exc.exception.code, 2)
                self.assertIn("TRACK_B_LEGACY_DISABLED", err.getvalue())

    def test_direct_explorer_and_execution_methods_block(self):
        with mock.patch.object(runner, "git") as git, mock.patch.object(runner, "invoke") as invoke:
            with self.assertRaisesRegex(Blocked, "TRACK_B_LEGACY_DISABLED"):
                runner.auto_explore_spec(Path("."), {}, "TASK-20261206-OLD", "change")
            git.assert_not_called()
            invoke.assert_not_called()
        old = runner.Run(Path("."), {}, {}, {}, {})
        for name, args in (("go", ()), ("deliver", ()), ("save", ()), ("quality", ()),
                           ("evidence", ("author",)), ("develop", ("design", "domain"))):
            with self.subTest(name=name), self.assertRaisesRegex(Blocked, "TRACK_B_LEGACY_DISABLED"):
                getattr(old, name)(*args)
