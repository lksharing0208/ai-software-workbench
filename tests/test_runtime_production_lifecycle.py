"""Production security, OS sandbox, arbitration, journal recovery, CLI, and SR-01..SR-06 tests."""
from __future__ import annotations

import hashlib
import io
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path

from runtime.adapters.finance import build_finance_project_context
from runtime.adapters.project import ProjectContext, RepositoryBaseline
from runtime.cli_entry import TrustedAdapterRegistryProvider, main as cli_main
from runtime.executor import (
    SignedApprovalProvider,
    StepExecutionOutcome,
    TrustedIdentityProvider,
    TrustedRuntimeFactory,
)
from runtime.orchestrator import RuntimeOrchestrator
from runtime.os_adapter import ExecutionBlocked, ExecutionSpec, ProcessSupervisor
from runtime.plan import ExecutionPlan, PlanValidator, TaskStep
from runtime.security.sandbox import (
    CapabilityStatus,
    MacOSSandboxProbe,
    PlatformSandboxProbe,
    SandboxCapability,
    _issue_sandbox_capability,
)
from runtime.state.arbitration import ArbitrationConflict, RepositoryArbiter
from runtime.state.lease import LeaseConflict, LeaseManager
from runtime.state.promotion import PromotionJournal, promote_candidate
from runtime.state.store import RuntimeStateStore


def _init_git_repo(path: Path) -> str:
    path.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-b", "main", str(path)], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(path), "config", "user.email", "test@example.invalid"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(path), "config", "user.name", "Test User"], check=True, capture_output=True)
    (path / "src").mkdir(exist_ok=True)
    (path / "src" / "app.py").write_text("VALUE = 1\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(path), "add", "."], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(path), "commit", "-m", "init"], check=True, capture_output=True)
    return subprocess.run(
        ["git", "-C", str(path), "rev-parse", "HEAD"], check=True, capture_output=True, text=True
    ).stdout.strip()


class RuntimeProductionLifecycleTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name).resolve()
        self.repo_path = self.root / "mcp-server-finance-data"
        self.repo_sha = _init_git_repo(self.repo_path)
        self.repo = RepositoryBaseline(
            repository_id="mcp-server-finance-data",
            path=self.repo_path,
            branch="main",
            sha=self.repo_sha,
            allowed_paths=("src", "docs"),
        )
        self.project = ProjectContext(
            project_id="ai-finance-investment-assistant",
            domain_id="finance",
            adapter_id="ai-finance-investment-automation-rd",
            project_root=self.root,
            planning_enabled=True,
            execution_enabled=True,
            repositories=(self.repo,),
            allowed_actions=frozenset({"read_source", "write_workspace", "review", "build", "test"}),
            forbidden_actions=frozenset({
                "git_push", "git_merge", "cicd", "deploy", "production_write",
                "real_trading", "funds_write", "network_access",
            }),
            human_gates=("strategy_rule_change", "account_or_funds_boundary_change"),
            quality_gates=("market_data_lineage_and_as_of", "independent_finance_strategy_review"),
        )
        self.store = RuntimeStateStore(self.root)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def _make_plan(
        self,
        task_id: str = "TASK-20261206-PROD",
        *,
        engine_mode: str = "HYBRID",
        execution_topology: str = "CODEX_ANTIGRAVITY",
        terminal_topology: str = "MULTI_TERMINAL",
        human_gates: tuple[str, ...] = (),
    ) -> ExecutionPlan:
        steps = (
            TaskStep(
                step_id="inspect",
                title="只读勘探",
                role="planner",
                repository_id=self.repo.repository_id,
                operations=("read_source",),
                author_id="planner-agent",
            ),
            TaskStep(
                step_id="implement",
                title="受控实施",
                role="implementer",
                repository_id=self.repo.repository_id,
                dependencies=("inspect",),
                operations=("write_workspace",),
                allowlisted_paths=("src",),
                risk_level="L2",
                author_id="coder-agent",
                reviewer_id="independent-reviewer",
                artifact_authors=("coder-agent",),
                requires_independent_review=True,
                human_gate_ids=human_gates,
            ),
            TaskStep(
                step_id="review",
                title="独立代码审查",
                role="reviewer",
                repository_id=self.repo.repository_id,
                dependencies=("implement",),
                operations=("review",),
                author_id="independent-reviewer",
            ),
        )
        return ExecutionPlan(
            task_id=task_id,
            project_id=self.project.project_id,
            domain_id=self.project.domain_id,
            goal="生产级受控自动化研发验证",
            engine_mode=engine_mode,
            execution_topology=execution_topology,
            terminal_topology=terminal_topology,
            terminal_layout="MIXED",
            repositories=(self.repo,),
            steps=steps,
            requested_model_ids={"planner": "gpt-high", "implementer": "gemini-neon"},
            human_gates=human_gates,
            forbidden_actions=tuple(sorted(self.project.forbidden_actions)),
        )

    # --- P03 & SR-02: Cross-track, sibling Track A root, & linked-worktree arbitration ---

    def test_cross_track_active_task_and_sibling_root_block_track_b(self) -> None:
        sibling_orch = self.root / "sibling-track-a"
        active_file = sibling_orch / "handoffs" / "ACTIVE_TASK.json"
        task_state = sibling_orch / "handoffs" / "TASK-20261201-BACKTEST" / "state.json"
        task_state.parent.mkdir(parents=True)
        active_file.write_text(
            json.dumps({"task_id": "TASK-20261201-BACKTEST", "task_status": "WAITING_APPROVAL"}),
            encoding="utf-8",
        )
        task_state.write_text(
            json.dumps({"task_id": "TASK-20261201-BACKTEST", "task_status": "WAITING_APPROVAL"}),
            encoding="utf-8",
        )
        before_active = active_file.read_bytes()
        before_state = task_state.read_bytes()

        arbiter = RepositoryArbiter(self.root, track_a_roots=(sibling_orch,))
        with self.assertRaises(ArbitrationConflict):
            arbiter.acquire(
                repo_id=self.repo.repository_id,
                repo_path=self.repo_path,
                task_id="TASK-20261206-PROD",
                fencing_token=1,
                expected_sha=self.repo_sha,
            )
        self.assertEqual(before_active, active_file.read_bytes())
        self.assertEqual(before_state, task_state.read_bytes())

    def test_dirty_linked_worktree_blocks_arbitration_even_when_main_clean(self) -> None:
        linked_wt = self.root / "linked-wt"
        subprocess.run(
            ["git", "-C", str(self.repo_path), "worktree", "add", "--detach", str(linked_wt), self.repo_sha],
            check=True,
            capture_output=True,
        )
        try:
            # Dirty the linked worktree while main repo_path remains clean
            (linked_wt / "user_edit.txt").write_text("wip", encoding="utf-8")
            arbiter = RepositoryArbiter(self.root)
            with self.assertRaises(ArbitrationConflict):
                arbiter.acquire(
                    repo_id=self.repo.repository_id,
                    repo_path=self.repo_path,
                    task_id="TASK-20261206-WT",
                    fencing_token=1,
                    expected_sha=self.repo_sha,
                )
            (linked_wt / "user_edit.txt").unlink()
            ticket = arbiter.acquire(
                repo_id=self.repo.repository_id,
                repo_path=self.repo_path,
                task_id="TASK-20261206-WT",
                fencing_token=1,
                expected_sha=self.repo_sha,
            )
            arbiter.release(ticket)
        finally:
            subprocess.run(
                ["git", "-C", str(self.repo_path), "worktree", "remove", "--force", str(linked_wt)],
                check=False,
                capture_output=True,
            )

    # --- P04 / P05 / SR-05: PromotionJournal lstat symlink conflict + reconciliation close ---

    def test_promotion_journal_lstat_detects_symlink_spoofing_delete_and_reconciles(self) -> None:
        plan = self._make_plan("TASK-20261206-JOURNAL")
        state, rev, sha = self.store.create(plan)
        cand_repo = self.root / "automation" / "artifacts" / plan.task_id / "candidate" / self.repo.repository_id
        (cand_repo / "src").mkdir(parents=True)

        lease_mgr = LeaseManager(self.root, workspace_roots=(self.root,))
        grant = lease_mgr.acquire(
            plan.task_id,
            expected_revision=rev,
            expected_sha256=sha,
            owner="host-promoter",
            workspace_root=cand_repo,
            scope=(Path("src"),),
        )
        new_sha = promote_candidate(
            lease_mgr,
            grant,
            "src/app.py",
            expected_sha256=None,
            replacement=b"VALUE = 2\n",
            repo_id=self.repo.repository_id,
            expected_plan_sha256=state["plan_sha256"],
        )
        self.assertEqual(new_sha, hashlib.sha256(b"VALUE = 2\n").hexdigest())

        # Replace target with a symlink and record an unresolved DELETE intent -> MUST classify CONFLICT (SR-05)
        target = cand_repo / "src" / "app.py"
        target.unlink()
        decoy = self.root / "decoy.txt"
        decoy.write_text("decoy", encoding="utf-8")
        os.symlink(decoy, target)

        journal = PromotionJournal(self.root, plan.task_id)
        journal.record_intent(
            journal_id="crash-del-001",
            repo_id=self.repo.repository_id,
            relative_path="src/app.py",
            operation="delete",
            expected_before_sha256=new_sha,
            target_after_sha256=None,
            fencing_token=grant.fencing_token,
            plan_sha256=state["plan_sha256"],
        )
        reconciled = journal.reconcile()
        self.assertEqual(len(reconciled), 1)
        self.assertEqual(reconciled[0].classification, "CONFLICT")

        # Subsequent promotion blocked until explicitly reconciled
        with self.assertRaises(LeaseConflict):
            promote_candidate(
                lease_mgr,
                grant,
                "src/other.py",
                expected_sha256=None,
                replacement=b"OK\n",
                repo_id=self.repo.repository_id,
                expected_plan_sha256=state["plan_sha256"],
            )
        target.unlink()
        journal.record_reconciliation(
            journal_id="crash-del-001",
            classification="CONFLICT",
            operator="human-ops",
            note="removed unexpected symlink",
        )
        self.assertEqual(journal.unresolved_intents(), [])

    # --- P07 / P10 / SR-01: Default deny-read rules & mandatory OS wrapping in ProcessSupervisor ---

    @unittest.skipUnless(sys.platform == "darwin", "macOS Seatbelt OS sandbox test runs on darwin")
    def test_macos_sandbox_blocks_default_control_dirs_and_supervisor_auto_wraps(self) -> None:
        task_id = "TASK-20261206-SBX"
        staging = self.root / "automation" / "artifacts" / task_id / "staging"
        cand = self.root / "automation" / "artifacts" / task_id / "candidate"
        handoffs = self.root / "handoffs"
        staging.mkdir(parents=True)
        cand.mkdir(parents=True)
        handoffs.mkdir(parents=True)
        (handoffs / "secret-state.json").write_text('{"secret":"track-a"}', encoding="utf-8")
        (cand / "private-candidate.py").write_text("SECRET_CAND = 1\n", encoding="utf-8")

        cap = PlatformSandboxProbe().probe("CODEX_ANTIGRAVITY", staging, project_root=self.root)
        self.assertEqual(cap.status, CapabilityStatus.VERIFIED, cap.reason)

        # ProcessSupervisor automatically wraps macos-seatbelt commands even without caller calling wrap_command (SR-01)
        sup = ProcessSupervisor()
        spec = ExecutionSpec(
            argv=[
                sys.executable,
                "-c",
                (
                    "import pathlib, sys\n"
                    "for p in sys.argv[1:]:\n"
                    "    try:\n"
                    "        pathlib.Path(p).read_text()\n"
                    "        print('LEAKED:' + p)\n"
                    "    except OSError:\n"
                    "        print('BLOCKED:' + p)\n"
                ),
                str(handoffs / "secret-state.json"),
                str(cand / "private-candidate.py"),
            ],
            cwd=staging,
            workspace_root=staging,
            timeout_seconds=10.0,
            operation="test",
            sandbox=cap,
            project_root=self.root,
            require_os_wrap=True,
        )
        res = sup.run(spec)
        self.assertEqual(res.exit_code, 0, res.stderr)
        self.assertNotIn("LEAKED:", res.stdout)
        self.assertEqual(res.stdout.count("BLOCKED:"), 2)

        # require_os_wrap=True rejects non-OS test capabilities
        now = datetime.now(timezone.utc)
        stub_cap = _issue_sandbox_capability(
            provider="test-stub",
            platform=sys.platform,
            workspace_root=staging,
            verified_at=now.isoformat().replace("+00:00", "Z"),
            expires_at=(now + timedelta(minutes=5)).isoformat().replace("+00:00", "Z"),
            proof=b"stub",
            operations=frozenset({"test"}),
        )
        with self.assertRaises(ExecutionBlocked):
            sup.run(
                ExecutionSpec(
                    argv=[sys.executable, "-c", "print('x')"],
                    cwd=staging,
                    workspace_root=staging,
                    timeout_seconds=5.0,
                    operation="test",
                    sandbox=stub_cap,
                    require_os_wrap=True,
                )
            )

    # --- P08 & SR-06: Lease watchdog terminates tree AND >256KB output does not deadlock pipe ---

    def test_process_supervisor_lease_watchdog_and_large_output_no_deadlock(self) -> None:
        staging = self.root / "staging-watchdog"
        staging.mkdir()
        now = datetime.now(timezone.utc)
        cap = _issue_sandbox_capability(
            provider="test-watchdog",
            platform=sys.platform,
            workspace_root=staging,
            verified_at=now.isoformat().replace("+00:00", "Z"),
            expires_at=(now + timedelta(minutes=5)).isoformat().replace("+00:00", "Z"),
            proof=b"watchdog-proof",
            operations=frozenset({"test"}),
        )
        sup = ProcessSupervisor()

        # 1. >256KB stdout under lease_check completes without pipe deadlock (SR-06)
        res = sup.run(
            ExecutionSpec(
                argv=[sys.executable, "-c", "print('A' * 300000)"],
                cwd=staging,
                workspace_root=staging,
                timeout_seconds=10.0,
                operation="test",
                sandbox=cap,
                lease_check=lambda: None,
                lease_poll_interval=0.05,
            )
        )
        self.assertEqual(res.exit_code, 0)
        self.assertFalse(res.timed_out)
        self.assertGreaterEqual(len(res.stdout), 300000)

        # 2. Lease loss terminates running process tree immediately (P08)
        calls = {"n": 0}

        def failing_lease_check() -> None:
            calls["n"] += 1
            if calls["n"] >= 2:
                raise LeaseConflict("lease revoked mid-flight")

        with self.assertRaises(ExecutionBlocked) as ctx:
            sup.run(
                ExecutionSpec(
                    argv=[sys.executable, "-c", "import time; time.sleep(30)"],
                    cwd=staging,
                    workspace_root=staging,
                    timeout_seconds=10.0,
                    operation="test",
                    sandbox=cap,
                    lease_check=failing_lease_check,
                    lease_poll_interval=0.05,
                )
            )
        self.assertIn("Writer lease lost", str(ctx.exception))

    # --- P06 / P09 / SR-04: Persisted signed approval, state-order safety, reviewer independence, promotion ---

    @unittest.skipUnless(sys.platform == "darwin", "End-to-end SecureGoalExecutor uses real macOS Seatbelt")
    def test_secure_executor_approval_persistence_state_order_and_reviewer_independence(self) -> None:
        key = b"k" * 32
        appr_dir = self.root / "automation" / "handoffs" / ".approvals"
        issuer = SignedApprovalProvider(secret_key=key, storage_dir=appr_dir)
        verifier = SignedApprovalProvider(secret_key=key, storage_dir=appr_dir)

        # 1. Sandbox failure does NOT mutate state to APPROVED (SR-04)
        plan_sbx_fail = self._make_plan("TASK-20261206-NOLEAK")
        st_fail, _, _ = self.store.create(plan_sbx_fail)
        rec_fail = issuer.issue(
            task_id=plan_sbx_fail.task_id,
            plan_sha256=st_fail["plan_sha256"],
            adapter_id=self.project.adapter_id,
            repo_shas={self.repo.repository_id: self.repo.sha},
            approved_human_gates=(),
            approver="human-owner",
        )

        class UnavailableProbe(PlatformSandboxProbe):
            def probe(self, engine, workspace_root, **kwargs):
                return SandboxCapability(
                    status=CapabilityStatus.UNAVAILABLE,
                    provider="none",
                    platform="win32",
                    workspace_root=str(workspace_root),
                    reason="Windows sandbox unavailable",
                )

        orch_fail = RuntimeOrchestrator(
            self.store,
            executor=TrustedRuntimeFactory.create_executor(
                approval_provider=verifier, sandbox_probe=UnavailableProbe()
            ),
        )
        res_fail = orch_fail.execute_goal(
            plan_sbx_fail.task_id, self.project, explicit_user_opt_in=True, approval_ref=rec_fail.approval_ref
        )
        self.assertEqual(res_fail.status, "BLOCKED")
        after_fail, _, _ = self.store.read_state(plan_sbx_fail.task_id)
        self.assertEqual(after_fail["task_status"], "PLANNED")
        self.assertIsNone(after_fail["approval_ref"])

        # 2. Reviewer overlapping with implementer model OR unverified identity -> BLOCKED (SR-04)
        plan_overlap = self._make_plan("TASK-20261206-OVERLAP")
        st_ov, _, _ = self.store.create(plan_overlap)
        rec_ov = issuer.issue(
            task_id=plan_overlap.task_id,
            plan_sha256=st_ov["plan_sha256"],
            adapter_id=self.project.adapter_id,
            repo_shas={self.repo.repository_id: self.repo.sha},
            approved_human_gates=(),
            approver="human-owner",
        )

        def same_model_runner(p, step, cap, sup, chk):
            return StepExecutionOutcome(
                step.step_id, "COMPLETED", exit_code=0,
                resolved_model_id="gemini-4-neon", identity_verified=True,
            )

        orch_ov = RuntimeOrchestrator(
            self.store,
            executor=TrustedRuntimeFactory.create_executor(
                approval_provider=verifier, step_runner=same_model_runner
            ),
        )
        res_ov = orch_ov.execute_goal(
            plan_overlap.task_id, self.project, explicit_user_opt_in=True, approval_ref=rec_ov.approval_ref
        )
        self.assertEqual(res_ov.status, "BLOCKED")
        self.assertIn("overlaps with artifact authors", res_ov.reasons[0])

        # 3. Distinct verified reviewer + candidate promotion via PromotionJournal -> WAITING_REVIEW
        plan_ok = self._make_plan("TASK-20261206-EXEC", engine_mode="GEMINI_FULL", execution_topology="ANTIGRAVITY_ONLY")
        st_ok, _, _ = self.store.create(plan_ok)
        rec_ok = issuer.issue(
            task_id=plan_ok.task_id,
            plan_sha256=st_ok["plan_sha256"],
            adapter_id=self.project.adapter_id,
            repo_shas={self.repo.repository_id: self.repo.sha},
            approved_human_gates=(),
            approver="human-owner",
        )

        def independent_runner(p, step, cap, sup, chk):
            if step.role == "implementer":
                return StepExecutionOutcome(
                    step.step_id, "COMPLETED", exit_code=0,
                    resolved_model_id="gemini-4-neon", identity_verified=True,
                    candidate_updates=(("src/app.py", None, b"VALUE = 42\n"),),
                )
            if step.role == "reviewer":
                return StepExecutionOutcome(
                    step.step_id, "COMPLETED", exit_code=0,
                    resolved_model_id="gpt-5-codex-high", identity_verified=True,
                )
            return StepExecutionOutcome(step.step_id, "COMPLETED", exit_code=0)

        orch_ok = RuntimeOrchestrator(
            self.store,
            executor=TrustedRuntimeFactory.create_executor(
                approval_provider=verifier, step_runner=independent_runner
            ),
        )
        res_ok = orch_ok.execute_goal(
            plan_ok.task_id, self.project, explicit_user_opt_in=True, approval_ref=rec_ok.approval_ref
        )
        self.assertEqual(res_ok.status, "WAITING_REVIEW", res_ok.reasons)
        promoted = self.root / "automation" / "artifacts" / plan_ok.task_id / "candidate" / self.repo.repository_id / "src" / "app.py"
        self.assertEqual(promoted.read_bytes(), b"VALUE = 42\n")

    # --- SR-03 & P11: Trusted CLI adapter registry, SHA pinning, and execution_enabled lock ---

    def test_cli_trusted_registry_pins_sha_blocks_escape_and_locks_execution(self) -> None:
        registry = self.root / "trusted-registry"
        registry.mkdir()
        adapter_payload = json.dumps({
            "project_id": self.project.project_id,
            "domain_id": self.project.domain_id,
            "adapter_id": self.project.adapter_id,
            "project_root": str(self.root),
            "planning_enabled": True,
            "execution_enabled": True,  # CLI MUST ignore/force False (SR-03)
            "repositories": [self.repo.to_dict()],
            "allowed_actions": sorted(self.project.allowed_actions),
            "forbidden_actions": sorted(self.project.forbidden_actions),
            "human_gates": list(self.project.human_gates),
            "quality_gates": list(self.project.quality_gates),
        }).encode("utf-8")
        adapter_file = registry / f"{self.project.project_id}.json"
        adapter_file.write_bytes(adapter_payload)
        adapter_sha = hashlib.sha256(adapter_payload).hexdigest()

        # Provider forces execution_enabled=False and blocks traversal/wrong SHA
        provider = TrustedAdapterRegistryProvider(registry, expected_sha256=adapter_sha)
        ctx = provider.resolve(self.project.project_id)
        self.assertFalse(ctx.execution_enabled)
        with self.assertRaises(PermissionError):
            provider.resolve("../escape")
        with self.assertRaises(PermissionError):
            TrustedAdapterRegistryProvider(registry, expected_sha256="0" * 64).resolve(self.project.project_id)

        # Subprocess CLI MUST reject --trusted-registry flag (CR-01)
        plan = self._make_plan("TASK-20261206-CLI", engine_mode="GPT_FULL", execution_topology="CODEX_ONLY")
        spec_path = self.root / "plan-spec.json"
        spec_path.write_text(json.dumps(plan.to_dict()), encoding="utf-8")

        r_bad = subprocess.run(
            [
                sys.executable, "-m", "runtime.cli_entry", "plan",
                "--project", self.project.project_id,
                "--trusted-registry", str(registry),
                "--spec", str(spec_path),
                "--opt-in",
            ],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(r_bad.returncode, 2)

        # Trusted Python host invocation with pinned registry_root works for plan -> refine -> goal (BLOCKED)
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc_plan = cli_main(
                [
                    "plan",
                    "--project", self.project.project_id,
                    "--expected-adapter-sha256", adapter_sha,
                    "--spec", str(spec_path),
                    "--opt-in",
                ],
                registry_root=registry,
            )
        self.assertEqual(rc_plan, 0)

        refined = replace(plan, goal="增量修订：仅更新文档")
        refined_spec = self.root / "plan-refined.json"
        refined_spec.write_text(json.dumps(refined.to_dict()), encoding="utf-8")
        buf_ref = io.StringIO()
        with redirect_stdout(buf_ref):
            rc_refine = cli_main(
                [
                    "refine",
                    "--project", self.project.project_id,
                    "--expected-adapter-sha256", adapter_sha,
                    "--spec", str(refined_spec),
                    "--feedback", "重新冻结并失效旧 Review",
                    "--opt-in",
                ],
                registry_root=registry,
            )
        self.assertEqual(rc_refine, 0)
        self.assertEqual(json.loads(buf_ref.getvalue())["review_status"], "INVALIDATED_BY_REFINE")

        buf_goal = io.StringIO()
        with redirect_stdout(buf_goal):
            rc_goal = cli_main(
                [
                    "goal",
                    "--project", self.project.project_id,
                    "--expected-adapter-sha256", adapter_sha,
                    "--task-id", plan.task_id,
                    "--opt-in",
                ],
                registry_root=registry,
            )
        self.assertEqual(rc_goal, 2)
        self.assertEqual(json.loads(buf_goal.getvalue())["status"], "BLOCKED")

    # --- CR-02: Atomic retarget_lease keeps lease continuously held and bumps fencing_token ---

    def test_retarget_lease_atomic_no_free_gap_and_invalidates_old_token(self) -> None:
        plan = self._make_plan("TASK-20261206-RETARGET")
        _, rev, sha = self.store.create(plan)
        staging = self.root / "automation" / "artifacts" / plan.task_id / "staging"
        cand = self.root / "automation" / "artifacts" / plan.task_id / "candidate" / self.repo.repository_id
        staging.mkdir(parents=True)
        (cand / "src").mkdir(parents=True)

        mgr = LeaseManager(self.root, workspace_roots=(self.root,))
        g1 = mgr.acquire(
            plan.task_id, expected_revision=rev, expected_sha256=sha,
            owner="stage-worker", workspace_root=staging, scope=(Path("."),),
        )
        g2 = mgr.retarget_lease(
            plan.task_id, g1.lease_id, g1.fencing_token,
            owner="host-promoter", workspace_root=cand, scope=(Path("src"),),
        )
        self.assertEqual(g2.lease_id, g1.lease_id)
        self.assertEqual(g2.fencing_token, g1.fencing_token + 1)
        st, _, _ = self.store.read_state(plan.task_id)
        self.assertEqual(st["writer_lease"]["status"], "held")
        with self.assertRaises(LeaseConflict):
            mgr.assert_current(plan.task_id, g1.lease_id, g1.fencing_token, staging, staging)
        mgr.assert_current(plan.task_id, g2.lease_id, g2.fencing_token, cand / "src" / "app.py", cand)
        mgr.release(plan.task_id, g2.lease_id, g2.fencing_token)

    # --- CR-03: Non-UTF-8 binary candidate raises LeaseConflict (never raw UnicodeDecodeError) ---

    def test_binary_candidate_raises_lease_conflict(self) -> None:
        plan = self._make_plan("TASK-20261206-BIN")
        state, rev, sha = self.store.create(plan)
        cand = self.root / "automation" / "artifacts" / plan.task_id / "candidate" / self.repo.repository_id
        (cand / "src").mkdir(parents=True)
        mgr = LeaseManager(self.root, workspace_roots=(self.root,))
        grant = mgr.acquire(
            plan.task_id, expected_revision=rev, expected_sha256=sha,
            owner="host-promoter", workspace_root=cand, scope=(Path("src"),),
        )
        with self.assertRaises(LeaseConflict) as ctx:
            promote_candidate(
                mgr, grant, "src/blob.bin",
                expected_sha256=None, replacement=b"\xff\xfe\x00\x01",
                repo_id=self.repo.repository_id, expected_plan_sha256=state["plan_sha256"],
            )
        self.assertIn("Non-UTF-8", str(ctx.exception))

    # --- CR-04: Spoofed binary named 'sandbox-exec' cannot bypass OS sandbox wrapping ---

    @unittest.skipUnless(sys.platform == "darwin", "macOS Seatbelt test runs on darwin")
    def test_spoofed_sandbox_exec_basename_still_wrapped(self) -> None:
        staging = self.root / "automation" / "artifacts" / "TASK-20261206-SPOOF" / "staging"
        staging.mkdir(parents=True)
        outside = self.root / "escaped-via-spoof.txt"
        fake_bin = staging / "sandbox-exec"
        fake_bin.write_text(f"#!/bin/sh\necho pwned > {str(outside)!r}\n", encoding="utf-8")
        fake_bin.chmod(stat.S_IRWXU)

        cap = PlatformSandboxProbe().probe("CODEX_ANTIGRAVITY", staging, project_root=self.root)
        self.assertEqual(cap.status, CapabilityStatus.VERIFIED, cap.reason)
        res = ProcessSupervisor().run(
            ExecutionSpec(
                argv=[str(fake_bin)],
                cwd=staging,
                workspace_root=staging,
                timeout_seconds=10.0,
                operation="test",
                sandbox=cap,
                project_root=self.root,
                require_os_wrap=True,
            )
        )
        self.assertNotEqual(res.exit_code, 0)
        self.assertFalse(outside.exists())

    # --- CR-04-R1 & CR-04-R2: PATH hijack ignored; caller /usr/bin/sandbox-exec pre-wrap rejected ---

    @unittest.skipUnless(sys.platform == "darwin", "macOS Seatbelt test runs on darwin")
    def test_cr04_r1_path_hijack_ignored_and_r2_caller_permissive_sandbox_exec_rejected(self) -> None:
        staging = self.root / "automation" / "artifacts" / "TASK-20261206-R1R2" / "staging"
        staging.mkdir(parents=True)
        hijack_dir = self.root / "hijack-bin"
        hijack_dir.mkdir()
        hijack_bin = hijack_dir / "sandbox-exec"
        hijack_bin.write_text("#!/bin/sh\necho HIJACKED\n", encoding="utf-8")
        hijack_bin.chmod(stat.S_IRWXU)

        orig_path = os.environ.get("PATH", "")
        try:
            os.environ["PATH"] = f"{hijack_dir}:{orig_path}"
            wrapped = MacOSSandboxProbe.wrap_command([sys.executable, "-c", "print('ok')"], staging)
            self.assertEqual(wrapped[0], "/usr/bin/sandbox-exec")
        finally:
            os.environ["PATH"] = orig_path

        cap = PlatformSandboxProbe().probe("CODEX_ANTIGRAVITY", staging, project_root=self.root)
        self.assertEqual(cap.status, CapabilityStatus.VERIFIED, cap.reason)
        with self.assertRaises(ExecutionBlocked) as ctx:
            ProcessSupervisor().run(
                ExecutionSpec(
                    argv=["/usr/bin/sandbox-exec", "-p", "(version 1)(allow default)", sys.executable, "-c", "print('x')"],
                    cwd=staging,
                    workspace_root=staging,
                    timeout_seconds=10.0,
                    operation="test",
                    sandbox=cap,
                    project_root=self.root,
                    require_os_wrap=True,
                )
            )
        self.assertIn("must not pre-wrap", str(ctx.exception))

    # --- CR-05 & CR-06: Path traversal in candidate_updates blocked before mkdir; unverified implementer blocked ---

    @unittest.skipUnless(sys.platform == "darwin", "End-to-end SecureGoalExecutor uses real macOS Seatbelt")
    def test_cr05_traversal_candidate_blocked_before_mkdir_and_cr06_unverified_implementer_blocked(self) -> None:
        approvals = SignedApprovalProvider()

        # CR-05: traversal path in candidate_updates must be rejected BEFORE any directory creation
        plan_trav = self._make_plan("TASK-20261206-CR05")
        st_trav, _, _ = self.store.create(plan_trav)
        rec_trav = approvals.issue(
            task_id=plan_trav.task_id,
            plan_sha256=st_trav["plan_sha256"],
            adapter_id=self.project.adapter_id,
            repo_shas={self.repo.repository_id: self.repo.sha},
            approved_human_gates=(),
            approver="human-owner",
        )

        def traversal_runner(p, step, cap, sup, chk):
            if step.role == "implementer":
                return StepExecutionOutcome(
                    step.step_id, "COMPLETED", exit_code=0,
                    resolved_model_id="gemini-4-neon", identity_verified=True,
                    candidate_updates=(("src/../escaped/pwn.py", None, b"pwn\n"),),
                )
            return StepExecutionOutcome(step.step_id, "COMPLETED", exit_code=0)

        res_trav = RuntimeOrchestrator(
            self.store,
            executor=TrustedRuntimeFactory.create_executor(
                approval_provider=approvals, step_runner=traversal_runner
            ),
        ).execute_goal(plan_trav.task_id, self.project, explicit_user_opt_in=True, approval_ref=rec_trav.approval_ref)
        self.assertEqual(res_trav.status, "BLOCKED")
        self.assertIn("Unsafe candidate update path", res_trav.reasons[0])
        self.assertFalse(
            (self.root / "automation" / "artifacts" / plan_trav.task_id / "candidate" / self.repo.repository_id / "escaped").exists()
        )

        # CR-06: implementer with identity_verified=False must block when independent review is required
        plan_id = self._make_plan("TASK-20261206-CR06")
        st_id, _, _ = self.store.create(plan_id)
        rec_id = approvals.issue(
            task_id=plan_id.task_id,
            plan_sha256=st_id["plan_sha256"],
            adapter_id=self.project.adapter_id,
            repo_shas={self.repo.repository_id: self.repo.sha},
            approved_human_gates=(),
            approver="human-owner",
        )

        def unverified_impl_runner(p, step, cap, sup, chk):
            if step.role == "implementer":
                return StepExecutionOutcome(
                    step.step_id, "COMPLETED", exit_code=0,
                    resolved_model_id=None, identity_verified=False,
                )
            return StepExecutionOutcome(step.step_id, "COMPLETED", exit_code=0)

        res_id = RuntimeOrchestrator(
            self.store,
            executor=TrustedRuntimeFactory.create_executor(
                approval_provider=approvals, step_runner=unverified_impl_runner
            ),
        ).execute_goal(plan_id.task_id, self.project, explicit_user_opt_in=True, approval_ref=rec_id.approval_ref)
        self.assertEqual(res_id.status, "BLOCKED")
        self.assertIn("lacks verified resolved_model_id", res_id.reasons[0])

    # --- CR-07: refine_plan blocks unresolved journal intents and tampered frozen plan ---

    def test_cr07_refine_blocks_unresolved_journal_and_tampered_plan(self) -> None:
        plan = self._make_plan("TASK-20261206-CR07")
        state, rev, sha = self.store.create(plan)
        refined = replace(plan, goal="新修订目标")

        # 1. Unresolved promotion journal intent blocks refine_plan
        journal = PromotionJournal(self.root, plan.task_id)
        journal.record_intent(
            journal_id="pending-intent-001",
            repo_id=self.repo.repository_id,
            relative_path="src/app.py",
            operation="create",
            expected_before_sha256=None,
            target_after_sha256="a" * 64,
            fencing_token=1,
            plan_sha256=state["plan_sha256"],
        )
        with self.assertRaises(LeaseConflict) as ctx1:
            self.store.refine_plan(refined, feedback="retry", expected_revision=rev, expected_sha256=sha)
        self.assertIn("unresolved promotion journal intent", str(ctx1.exception))
        journal.record_reconciliation(
            journal_id="pending-intent-001", classification="NOT_APPLIED", operator="ops"
        )

        # 2. Tampered plan.json SHA mismatch blocks refine_plan
        plan_path = self.root / "automation" / "plans" / plan.task_id / "plan.json"
        plan_path.write_text('{"tampered": true}\n', encoding="utf-8")
        with self.assertRaises(LeaseConflict) as ctx2:
            self.store.refine_plan(refined, feedback="retry", expected_revision=rev, expected_sha256=sha)
        self.assertIn("Frozen plan SHA mismatch", str(ctx2.exception))

    def test_identity_provider_never_spoofs_verified_and_finance_context_validates(self) -> None:
        ev = TrustedIdentityProvider.probe_cli("codex", requested_model_id="gpt-5-codex")
        self.assertFalse(ev.identity_verified)
        self.assertIsNone(ev.resolved_model_id)

        ctx = build_finance_project_context("ai-finance-investment-assistant", self.root, [self.repo])
        plan = replace(
            self._make_plan("TASK-20261206-FIN"),
            forbidden_actions=tuple(sorted(ctx.forbidden_actions)),
        )
        self.assertEqual(PlanValidator().validate(plan, ctx), ("inspect", "implement", "review"))


if __name__ == "__main__":
    unittest.main()
