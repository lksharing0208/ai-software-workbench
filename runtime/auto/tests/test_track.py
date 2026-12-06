"""Behavior tests: real Git trees, cost governance, heterogeneous fallback, and Track A/B safety."""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from runtime import config
from runtime.auto import handoff, runner
from runtime.auto.arbiter import verdict
from runtime.auto.workspace import apply_edits, exclusive, gate
from runtime.tools import cli_bridge

TASK = "TASK-20261202-TEST"


def review(status: str = "PASS", ambiguity: str | None = None) -> dict:
    findings = (
        []
        if status == "PASS"
        else [
            dict(
                severity="P1",
                file="file.txt",
                line=1,
                reason="incomplete",
                fix="complete it",
            )
        ]
    )
    res = dict(verdict=status, findings=findings, p0_count=0, p1_count=len(findings))
    if ambiguity is not None:
        res["ambiguity"] = ambiguity
    return res


class TrackTests(unittest.TestCase):
    def setUp(self) -> None:
        self.stack = contextlib.ExitStack()
        self.addCleanup(self.stack.close)
        tmp = self.stack.enter_context(tempfile.TemporaryDirectory())
        self.root = Path(tmp).resolve()
        self.repo = self.root / "sample"
        self.repo.mkdir()
        for args in [
            ("init", "-q", "-b", "main"),
            ("config", "user.name", "Fixture"),
            ("config", "user.email", "fixture@example.invalid"),
            ("remote", "add", "origin", "https://example.invalid/sample.git"),
        ]:
            config.git(self.repo, *args)
        (self.repo / "file.txt").write_text("before\n", encoding="utf-8")
        config.git(self.repo, "add", "file.txt")
        config.git(self.repo, "commit", "-qm", "baseline")
        self.sha = config.git(self.repo, "rev-parse", "main").strip()
        self.cfg = self.root / "auto-track.config.json"
        config.write(
            self.cfg,
            dict(
                domain="generic",
                environment="isolated-test",
                codex_model="astra",
                alternate_review_models=["astra-alt"],
                repos=dict(
                    primary=dict(
                        path="sample",
                        branch="main",
                        url="https://example.invalid/sample.git",
                        allow=["file.txt"],
                        gate_backend="local-isolated",
                        gates=[["check"]],
                    )
                ),
            ),
        )
        self.spec = self.root / "scope.json"
        config.write(
            self.spec,
            dict(
                task_id=TASK,
                goal="update file",
                risk_level="L1",
                files={"primary": ["file.txt"]},
            ),
        )
        self.task = self.root / "handoffs" / TASK
        self.stages: list[tuple[str, str]] = []
        self.fails: list[str] = []
        self.revisions: list[str] = []
        self.edit_path = "file.txt"
        self.ambiguity = False
        self.count = 0
        self.patch(
            runner,
            "models",
            lambda _: {x: x for x in ("Carbon", "Hydrogen", "Orchestrator", "Neon")},
        )
        self.patch(runner, "invoke", self.invoke)
        self.patch(runner, "gate", self.gate)
        self.patch(handoff, "attestation", lambda *args: (args[1], None, "proof"))
        real_run = subprocess.run

        def dispatch(argv, *args, **kwargs):
            if (
                isinstance(argv, list)
                and len(argv) > 1
                and str(argv[1]).endswith("scripts/build_handoff.py")
                and "--auto-evidence" in argv
            ):

                def opt(k: str) -> str:
                    return argv[argv.index(k) + 1]

                handoff.build(
                    argparse.Namespace(
                        auto_evidence=Path(opt("--auto-evidence")),
                        task_id=opt("--task-id"),
                        identity_verified=True,
                        verified_at=opt("--verified-at"),
                        runtime_model_id=opt("--runtime-model-id"),
                        auto_base=[
                            argv[i + 1]
                            for i, x in enumerate(argv)
                            if x == "--auto-base"
                        ],
                        repo=[
                            argv[i + 1] for i, x in enumerate(argv) if x == "--repo"
                        ],
                    )
                )
                return None
            return real_run(argv, *args, **kwargs)

        self.patch(subprocess, "run", dispatch)

    def patch(self, obj, key: str, value) -> None:
        self.stack.enter_context(mock.patch.object(obj, key, value))

    def invoke(self, engine, model, effort, prompt, stage, schema=None):
        self.stages.append((stage, model))
        if stage == "EXPLORE":
            payload = dict(
                task_id=TASK,
                goal="explored goal",
                risk_level="L1",
                files={"primary": ["file.txt"]},
                context={},
            )
        elif stage == "DESIGN":
            payload = {"design": "set file.txt"}
        elif stage in ("DESIGN_REVIEW", "CODE_BLIND_REVIEW"):
            payload = review(
                self.revisions.pop(0)
                if stage == "CODE_BLIND_REVIEW" and self.revisions
                else "PASS"
            )
        elif stage == "IMPLEMENT":
            self.count += 1
            payload = {
                "edits": [
                    dict(
                        repo="primary",
                        path=self.edit_path,
                        content=f"after {self.count}\n",
                    )
                ],
                "summary": "file updated",
            }
            if self.ambiguity:
                self.ambiguity = False
                payload = {"ambiguity": "line ending?"}
        else:
            payload = dict(
                question="line ending?",
                options="LF or CRLF",
                choice="LF",
                reason="existing convention",
            )
        return payload, dict(
            stage=stage,
            runtime_model_id=model,
            participating_models=[model],
            requested_model=model,
            requested_thinking=effort,
            thinking=effort,
            run_id=model,
            identity_verified=True,
            verified_at="fixture",
            evidence_sha256="proof",
            engine=engine,
            exit_code=0,
            elapsed_seconds=0,
            changed_files=0,
        )

    def gate(self, tree, argv, item):
        log = self.fails.pop(0) if self.fails else ""
        return dict(argv=argv, exit_code=int(bool(log)), log=log, elapsed_seconds=0)

    def start(self, action="goal", spec=True, goal_text=None, feedback=None):
        args = argparse.Namespace(
            config=self.cfg,
            task_id=TASK,
            spec=self.spec if spec else None,
            goal_text=goal_text,
            feedback=feedback,
            action=action,
        )
        with contextlib.redirect_stdout(io.StringIO()):
            runner.run(args)

    def state(self):
        return runner.load(self.task / "state.json")

    @unittest.skip("Legacy feature-branch runner retired; replace with secure Runtime integration test")
    def test_goal_refine_preserves_history_and_pointer(self):
        pointer = self.root / "handoffs/ACTIVE_TASK.json"
        config.write(pointer, "existing pointer")
        self.start("plan")
        self.assertFalse(self.stages)
        self.start(spec=False)
        old = self.state()
        self.ambiguity = True
        self.start("refine")
        state = self.state()
        self.assertEqual(state["revision"], 2)
        self.assertEqual(old, runner.load(self.task / "revisions/1/state.json"))
        self.assertIn("LF", (self.task / "delivery-brief.md").read_text(encoding="utf-8"))
        self.assertEqual("existing pointer", pointer.read_text(encoding="utf-8"))
        self.assertEqual(self.sha, config.git(self.repo, "rev-parse", "main").strip())
        self.assertEqual(
            old["heads"]["primary"],
            config.git(self.repo, "rev-parse", state["heads"]["primary"] + "^").strip(),
        )

    @unittest.skip("Legacy feature-branch runner retired; replace with secure Runtime integration test")
    def test_same_error_rescue_precedes_blind_review(self):
        self.fails = ["failure 0.23s", "failure 0.75s"]
        self.revisions = ["REVISE"]
        self.start()
        self.assertEqual(1, sum(s == "RESCUE" for s, _ in self.stages))
        self.assertEqual(2, self.state()["reviews"])
        self.assertIn(("CODE_BLIND_REVIEW", "astra-alt"), self.stages)
        self.assertEqual(2, self.state()["gate_failures"])
        self.assertTrue((self.task / "diffs/primary.patch").is_file())

    @unittest.skip("Legacy feature-branch runner retired; replace with secure Runtime integration test")
    def test_gate_exhaustion_never_blind_reviews(self):
        self.fails = ["broken"] * 4
        with self.assertRaisesRegex(config.Blocked, "gate repair limit"):
            self.start()
        self.assertNotIn("CODE_BLIND_REVIEW", [s for s, _ in self.stages])
        self.assertEqual("free", self.state()["writer_lease"]["status"])

    @unittest.skip("Legacy feature-branch runner retired; replace with secure Runtime integration test")
    def test_whitelist_blocks_before_write(self):
        self.edit_path = "outside"
        with self.assertRaisesRegex(config.Blocked, "whitelist"):
            self.start()
        self.assertFalse((self.task / "worktrees/primary/outside").exists())

    @unittest.skip("Legacy feature-branch runner retired; replace with secure Runtime integration test")
    def test_adapter_drift_blocks_existing_plan(self):
        self.start("plan")
        self.cfg.write_text(self.cfg.read_text(encoding="utf-8") + "\n", encoding="utf-8")
        with self.assertRaisesRegex(config.Blocked, "adapter drift"):
            self.start(spec=False)
        self.assertFalse(self.stages)

    def test_lease_and_verdict_fail_closed(self):
        with exclusive(self.root / "lease"), self.assertRaisesRegex(
            config.Blocked, "busy"
        ):
            with exclusive(self.root / "lease"):
                self.fail("double writer")
        with self.assertRaises(config.Blocked):
            verdict(review(), {"writer"}, "writer")
        data = review("REVISE")
        data["verdict"] = "PASS"
        with self.assertRaisesRegex(config.Blocked, "unresolved"):
            verdict(data, {"writer"}, "reviewer")

    def test_ignored_edit_cannot_deliver_empty_commit(self):
        (self.repo / ".gitignore").write_text("ignored.txt\n", encoding="utf-8")
        config.git(self.repo, "add", ".gitignore")
        config.git(self.repo, "commit", "-qm", "ignore generated file")
        with self.assertRaisesRegex(config.Blocked, "absent from staged tree"):
            apply_edits(
                {"primary": self.repo},
                {"files": {"primary": ["ignored.txt"]}},
                [dict(repo="primary", path="ignored.txt", content="new")],
            )

    @unittest.skip("Legacy feature-branch runner retired; replace with secure Runtime integration test")
    def test_gate_repair_restoring_baseline_never_enters_review(self):
        self.fails = ["first implementation failed"]

        def restore(engine, model, effort, prompt, stage, schema=None):
            result, event = self.invoke(engine, model, effort, prompt, stage, schema)
            if stage == "IMPLEMENT" and self.count > 1:
                result["edits"][0]["content"] = "before\n"
            return result, event

        self.patch(runner, "invoke", restore)
        with self.assertRaisesRegex(config.Blocked, "NO_OP"):
            self.start()
        self.assertNotIn("CODE_BLIND_REVIEW", [stage for stage, _ in self.stages])

    @unittest.skip("Legacy feature-branch runner retired; replace with secure Runtime integration test")
    def test_review_ambiguity_requires_another_model(self):
        seen = []

        def ask(engine, model, effort, prompt, stage, schema=None):
            result, event = self.invoke(engine, model, effort, prompt, stage, schema)
            if stage == "CODE_BLIND_REVIEW":
                seen.append(model)
                if len(seen) == 1:
                    result = review("BLOCKED")
                    result["findings"][0]["reason"] = "AMBIGUITY: choose line endings"
            return result, event

        self.patch(runner, "invoke", ask)
        self.start()
        self.assertEqual(["astra", "astra-alt"], seen)
        self.assertIn("astra", self.state()["authors"])

    @unittest.skip("Legacy feature-branch runner retired; replace with secure Runtime integration test")
    def test_timeout_reenters_gate_loop(self):
        first = [True]

        def slow(tree, argv, item):
            if first:
                first.pop()
                raise TimeoutError()
            return self.gate(tree, argv, item)

        self.patch(runner, "gate", slow)
        self.start()
        self.assertEqual(1, self.state()["gate_failures"])

    @unittest.skip("Legacy feature-branch runner retired; replace with secure Runtime integration test")
    def test_blocked_refine_has_no_stale_evidence(self):
        self.start()
        self.edit_path = "outside"
        with self.assertRaises(config.Blocked):
            self.start("refine")
        self.assertFalse((self.task / "reviews/code-1.json").exists())
        self.assertFalse((self.task / "evidence-bundle.md").exists())
        self.assertTrue((self.task / "revisions/1/evidence-bundle.md").exists())
        self.assertEqual("WAITING_INPUT", self.state()["task_status"])

    def test_windows_soft_denial(self):
        self.patch(
            cli_bridge, "execute", lambda *args: (0, "{}", "Access is denied", 0.1)
        )
        payload, record = cli_bridge.invoke("agy", "m", "high", "example", "IMPLEMENT")
        self.assertIsNone(payload)
        self.assertEqual(record["failure"], "PERMISSION_DENIED")
        self.assertFalse(record["identity_verified"])

    @unittest.skip("Legacy feature-branch runner retired; replace with secure Runtime integration test")
    def test_cost_governance_l1_and_l2_within_nfr03_budget(self):
        # L1 happy path: 0% high-cost calls
        self.start()
        self.assertEqual(0.0, self.state()["metrics"]["high_cost_share"])

        # L2 happy path: 1/4 = 25.0% high-cost calls (<= 25% target)
        task_l2 = "TASK-20261202-L2COST"
        spec_l2 = self.root / "scope-l2.json"
        config.write(
            spec_l2,
            dict(
                task_id=task_l2,
                goal="multi-file update",
                risk_level="L2",
                files={"primary": ["file.txt"]},
            ),
        )
        args = argparse.Namespace(
            config=self.cfg,
            task_id=task_l2,
            spec=spec_l2,
            goal_text=None,
            feedback=None,
            action="goal",
        )
        with contextlib.redirect_stdout(io.StringIO()):
            runner.run(args)
        state_l2 = runner.load(self.root / "handoffs" / task_l2 / "state.json")
        self.assertLessEqual(state_l2["metrics"]["high_cost_share"], 0.25)

    @unittest.skip("Legacy feature-branch runner retired; replace with secure Runtime integration test")
    def test_single_codex_model_rescue_falls_back_to_heterogeneous_agy_reviewer(self):
        # AW-02: No alternate Codex reviewer configured; RESCUE uses 'astra', blind review falls back to AGY 'Carbon'
        cfg_data = runner.load(self.cfg)
        cfg_data["alternate_review_models"] = []
        config.write(self.cfg, cfg_data)
        self.fails = ["same crash 12ms", "same crash 45ms"]
        self.start()
        self.assertIn(("RESCUE", "astra"), self.stages)
        self.assertIn(("CODE_BLIND_REVIEW", "Carbon"), self.stages)
        self.assertEqual("COMPLETED", self.state()["auto_status"])

    def test_agy_models_orchestrator_fallback_and_tier_normalization(self):
        # AW-01: Orchestrator falls back cleanly to Neon when absent as standalone slug; tier override matches family
        fake_models_out = (
            "gemini-4-hydrogen-medium\tGemini 4 Hydrogen (Medium)\n"
            "gemini-4-neon-high\tGemini 4 Neon (High)\n"
            "gemini-4-carbon-high\tGemini 4 Carbon (High)\n"
        )
        self.patch(cli_bridge, "execute", lambda *args: (0, fake_models_out, "", 0.05))
        resolved = cli_bridge.models(self.root)
        self.assertEqual(resolved["Orchestrator"], "gemini-4-neon-high")
        cli_bridge._verify_model_and_effort(
            "agy",
            "DESIGN_REVIEW",
            "gemini-4-neon-high",
            "medium",
            "gemini-4-neon-medium",
            "medium",
        )

    def test_worktree_out_of_whitelist_rollback_and_local_gate(self):
        # AW-03 & AW-07: Direct worktree out-of-whitelist file is rolled back cleanly, and local-isolated gate works
        (self.repo / "stray.txt").write_text("accidental edit\n", encoding="utf-8")
        (self.repo / "file.txt").write_text("valid direct edit\n", encoding="utf-8")
        rolled: list[str] = []
        changed = apply_edits(
            {"primary": self.repo},
            {"files": {"primary": ["file.txt"]}},
            edits=[],
            violation_policy="rollback",
            rolled_back_out=rolled,
        )
        self.assertEqual(changed, 1)
        self.assertEqual(rolled, ["primary/stray.txt"])
        self.assertFalse((self.repo / "stray.txt").exists())
        res = gate(
            self.repo,
            [sys.executable, "-c", "import pathlib; assert 'valid direct edit' in pathlib.Path('file.txt').read_text()"],
            {"gate_backend": "local-isolated"},
        )
        self.assertEqual(res["exit_code"], 0)

    @unittest.skip("Legacy feature-branch runner retired; replace with secure Runtime integration test")
    def test_natural_language_goal_and_subset_multi_repo_refine(self):
        # AW-08 & AW-09: Multi-repo goal followed by subset single-repo refine + natural-language explore
        second = self.root / "secondary"
        second.mkdir()
        for args in [
            ("init", "-q", "-b", "main"),
            ("config", "user.name", "Fixture"),
            ("config", "user.email", "fixture@example.invalid"),
            ("remote", "add", "origin", "https://example.invalid/secondary.git"),
        ]:
            config.git(second, *args)
        (second / "doc.md").write_text("v1\n", encoding="utf-8")
        config.git(second, "add", "doc.md")
        config.git(second, "commit", "-qm", "init doc")

        cfg_data = runner.load(self.cfg)
        cfg_data["repos"]["docs"] = dict(
            path="secondary",
            branch="main",
            url="https://example.invalid/secondary.git",
            allow=["doc.md"],
            gate_backend="local-isolated",
            gates=[["check"]],
        )
        config.write(self.cfg, cfg_data)
        config.write(
            self.spec,
            dict(
                task_id=TASK,
                goal="update both repos",
                risk_level="L1",
                files={"primary": ["file.txt"], "docs": ["doc.md"]},
            ),
        )
        self.start()
        first_docs_head = self.state()["heads"]["docs"]

        # Refine touches ONLY primary (subset of prior repos) via natural-language --feedback
        self.start("refine", spec=False, feedback="refine primary only")
        self.assertEqual(self.state()["revision"], 2)
        self.assertEqual(self.state()["heads"]["docs"], first_docs_head)

    def test_verdict_schema_accepts_structured_ambiguity_field(self):
        # AW-10: Structured ambiguity string in review-verdict.schema.json validates cleanly
        data = review("BLOCKED", ambiguity="Should empty input return 0 or null?")
        self.assertEqual("BLOCKED", verdict(data, {"author"}, "reviewer"))

    def test_build_handoff_f09_active_pointer_and_f10_secret_scan(self):
        # AW-05: Track A build_handoff.py blocks active non-terminal task overwrite & blocks secret diffs
        script = config.ROOT / "scripts/build_handoff.py"
        r1 = subprocess.run(
            [
                sys.executable,
                str(script),
                "--project-root",
                str(self.repo),
                "--task-id",
                "TASK-20261202-ONE",
                "--last-model-id",
                "gemini-4-carbon-medium",
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(r1.returncode, 0, r1.stderr)
        st1 = json.loads(
            (self.repo / "handoffs/TASK-20261202-ONE/state.json").read_text(encoding="utf-8")
        )
        self.assertEqual(st1["last_hop"]["requested_model_id"], "gemini-4-carbon-medium")
        self.assertFalse(st1["last_hop"]["identity_verified"])

        # Creating a second task while ONE is active must NOT steal ACTIVE_TASK.json
        r2 = subprocess.run(
            [
                sys.executable,
                str(script),
                "--project-root",
                str(self.repo),
                "--task-id",
                "TASK-20261202-TWO",
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(r2.returncode, 0, r2.stderr)
        active_after = json.loads(
            (self.repo / "handoffs/ACTIVE_TASK.json").read_text(encoding="utf-8")
        )
        self.assertEqual(active_after["active_task_id"], "TASK-20261202-ONE")

        # Adding high-confidence secret in diff blocks evidence export (fail-closed)
        (self.repo / "file.txt").write_text(
            "api_key = sk-proj-1234567890abcdefghijklmnop\n", encoding="utf-8"
        )
        r3 = subprocess.run(
            [
                sys.executable,
                str(script),
                "--project-root",
                str(self.repo),
                "--task-id",
                "TASK-20261202-THREE",
            ],
            capture_output=True,
            text=True,
        )
        self.assertNotEqual(r3.returncode, 0)
        self.assertIn("sensitive content blocked", r3.stderr)


if __name__ == "__main__":
    unittest.main()
