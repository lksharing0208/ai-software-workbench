from __future__ import annotations

import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from runtime.adapters.project import ProjectContext, RepositoryBaseline
from runtime.orchestrator import RuntimeOrchestrator
from runtime.plan import ExecutionPlan, PlanValidationError, PlanValidator, TaskStep
from runtime.state.lease import LeaseConflict, LeaseError
from runtime.state.store import RuntimeStateStore


class RuntimeOrchestratorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name).resolve()
        self.repo_path = self.root / "finance-repo"
        (self.repo_path / "src").mkdir(parents=True)
        self.repository = RepositoryBaseline(
            repository_id="finance-main",
            path=self.repo_path,
            branch="main",
            sha="a" * 40,
            allowed_paths=("src", "docs"),
        )
        self.project = ProjectContext(
            project_id="finance-investment",
            domain_id="finance",
            adapter_id="finance-automation-test",
            project_root=self.root,
            planning_enabled=True,
            execution_enabled=False,
            repositories=(self.repository,),
            allowed_actions=frozenset({"read_source", "write_workspace", "review", "build", "test"}),
            forbidden_actions=frozenset({
                "git_push", "git_merge", "cicd", "deploy", "production_write",
                "real_trading", "funds_write", "network_access",
            }),
            human_gates=("strategy_rule_change", "account_boundary_change"),
            quality_gates=("data_lineage", "strategy_review", "ledger_review"),
        )
        self.plan = self.make_plan()
        self.store = RuntimeStateStore(self.root)
        self.validator = PlanValidator()

    def tearDown(self) -> None:
        self.temp.cleanup()

    def make_plan(self) -> ExecutionPlan:
        steps = (
            TaskStep(
                step_id="inspect", title="只读勘探", role="planner",
                repository_id="finance-main", operations=("read_source",),
                author_id="planner-agent",
            ),
            TaskStep(
                step_id="implement", title="按冻结范围实施", role="implementer",
                repository_id="finance-main", dependencies=("inspect",),
                operations=("write_workspace",), allowlisted_paths=("src",),
                risk_level="L2", author_id="coder-agent",
                reviewer_id="independent-reviewer", artifact_authors=("coder-agent",),
                requires_independent_review=True,
            ),
            TaskStep(
                step_id="review", title="独立代码复审", role="reviewer",
                repository_id="finance-main", dependencies=("implement",),
                operations=("review",), author_id="independent-reviewer",
            ),
        )
        return ExecutionPlan(
            task_id="TASK-20261203-FINANCE",
            project_id=self.project.project_id,
            domain_id=self.project.domain_id,
            goal="实现一个受控的金融研发任务",
            engine_mode="HYBRID",
            terminal_topology="MULTI",
            terminal_layout="MIXED",
            repositories=(self.repository,),
            steps=steps,
            requested_model_ids={"planner": "requested-gpt-model", "implementer": "requested-gemini-model"},
            human_gates=(),
            forbidden_actions=tuple(sorted(self.project.forbidden_actions)),
        )

    def test_plan_dag_and_frozen_main_baseline_validate(self) -> None:
        ordered = self.validator.validate(self.plan, self.project)
        self.assertEqual(("inspect", "implement", "review"), ordered)

    def test_cycle_in_task_dag_is_rejected(self) -> None:
        steps = list(self.plan.steps)
        steps[0] = replace(steps[0], dependencies=("review",))
        cyclic = replace(self.plan, steps=tuple(steps))
        with self.assertRaises(PlanValidationError):
            self.validator.validate(cyclic, self.project)

    def test_non_main_branch_is_rejected(self) -> None:
        repo = replace(self.repository, branch="feature/test")
        plan = replace(self.plan, repositories=(repo,))
        with self.assertRaises(PlanValidationError):
            self.validator.validate(plan, self.project)

    def test_frozen_repository_sha_mismatch_is_rejected(self) -> None:
        repo = replace(self.repository, sha="b" * 40)
        plan = replace(self.plan, repositories=(repo,))
        with self.assertRaises(PlanValidationError):
            self.validator.validate(plan, self.project)

    def test_forbidden_operation_is_rejected(self) -> None:
        steps = list(self.plan.steps)
        steps[1] = replace(steps[1], operations=("write_workspace", "git_push"))
        plan = replace(self.plan, steps=tuple(steps))
        with self.assertRaises(PlanValidationError):
            self.validator.validate(plan, self.project)

    def test_write_step_must_have_independent_review(self) -> None:
        steps = list(self.plan.steps)
        steps[1] = replace(steps[1], requires_independent_review=False)
        plan = replace(self.plan, steps=tuple(steps))
        with self.assertRaises(PlanValidationError):
            self.validator.validate(plan, self.project)

    def test_reviewer_must_be_distinct_from_artifact_authors(self) -> None:
        steps = list(self.plan.steps)
        steps[1] = replace(steps[1], reviewer_id="coder-agent")
        plan = replace(self.plan, steps=tuple(steps))
        with self.assertRaises(PlanValidationError):
            self.validator.validate(plan, self.project)

    def test_write_path_traversal_is_rejected(self) -> None:
        steps = list(self.plan.steps)
        steps[1] = replace(steps[1], allowlisted_paths=("../secrets",))
        plan = replace(self.plan, steps=tuple(steps))
        with self.assertRaises(PlanValidationError):
            self.validator.validate(plan, self.project)

    def test_high_risk_step_requires_human_gate(self) -> None:
        steps = list(self.plan.steps)
        steps[1] = replace(steps[1], risk_level="L3", human_gate_ids=())
        plan = replace(self.plan, steps=tuple(steps))
        with self.assertRaises(PlanValidationError):
            self.validator.validate(plan, self.project)

    def test_runtime_state_is_create_only_and_cas_protected(self) -> None:
        self.validator.validate(self.plan, self.project)
        self.store.create(self.plan)
        with self.assertRaises(LeaseConflict):
            self.store.create(self.plan)
        state, revision, digest = self.store.read_state(self.plan.task_id)
        updated, next_revision, next_digest = self.store.update_state(
            self.plan.task_id,
            {"task_status": "APPROVED", "approval_ref": "test-approval-reference"},
            expected_revision=revision,
            expected_sha256=digest,
        )
        self.assertEqual("APPROVED", updated["task_status"])
        self.assertGreater(next_revision, revision)
        with self.assertRaises(LeaseConflict):
            self.store.update_state(
                self.plan.task_id,
                {"task_status": "EXECUTING"},
                expected_revision=revision,
                expected_sha256=digest,
            )

    def test_plan_round_trip_deserializes_repository_paths(self) -> None:
        self.validator.validate(self.plan, self.project)
        self.store.create(self.plan)
        restored = self.store.read_plan(self.plan.task_id)
        self.assertEqual(self.plan.task_id, restored.task_id)
        self.assertEqual(self.repository.path.resolve(), restored.repositories[0].path.resolve())
        self.assertEqual(self.plan.steps, restored.steps)

    def test_frozen_plan_sha_mismatch_is_detected(self) -> None:
        self.validator.validate(self.plan, self.project)
        self.store.create(self.plan)
        plan_path = self.root / "automation" / "plans" / self.plan.task_id / "plan.json"
        plan_path.write_text('{"task_id":"tampered"}', encoding="utf-8")
        with self.assertRaises(RuntimeError):
            self.store.read_plan(self.plan.task_id)

    def test_automation_plan_does_not_overwrite_assistant_handoffs(self) -> None:
        assistant_state = self.root / "handoffs" / self.plan.task_id / "state.json"
        assistant_state.parent.mkdir(parents=True)
        assistant_state.write_text('{"workflow":"assistant","task_status":"IN_PROGRESS"}', encoding="utf-8")
        before = assistant_state.read_bytes()
        self.store.create(self.plan)
        self.assertEqual(before, assistant_state.read_bytes())

    def test_state_and_plan_roots_cannot_point_to_assistant(self) -> None:
        with self.assertRaises(LeaseError):
            RuntimeStateStore(self.root, state_root=Path("handoffs"))
        with self.assertRaises(LeaseError):
            RuntimeStateStore(self.root, plan_root=Path("handoffs"))

    def test_host_command_plan_status_resume_goal(self) -> None:
        from runtime.commands import RuntimeCommands
        from unittest.mock import Mock

        provider = Mock()
        provider.resolve.return_value = self.project
        commands = RuntimeCommands(provider)
        commands.plan(self.plan, explicit_user_opt_in=True)
        status = commands.status(self.project.project_id, self.plan.task_id)
        self.assertEqual("PLANNED", status["task_status"])
        self.assertEqual("BLOCKED", commands.resume(
            self.project.project_id, self.plan.task_id)["execution_status"])
        self.assertEqual("BLOCKED", commands.goal(
            self.project.project_id, self.plan.task_id, explicit_user_opt_in=True).status)

    def test_plan_requires_explicit_automation_opt_in(self) -> None:
        runtime = RuntimeOrchestrator(self.store)
        with self.assertRaises(PermissionError):
            runtime.create_plan(self.plan, self.project, explicit_user_opt_in=False)

    def test_plan_only_project_can_plan_but_cannot_execute(self) -> None:
        runtime = RuntimeOrchestrator(self.store)
        runtime.create_plan(self.plan, self.project, explicit_user_opt_in=True)
        result = runtime.execute_goal(
            self.plan.task_id, self.project,
            explicit_user_opt_in=True, approval_ref="approval-ref",
        )
        self.assertEqual("BLOCKED", result.status)
        self.assertIn("execution is disabled", result.reasons[0])

    def test_untrusted_injected_providers_cannot_launch_goal(self) -> None:
        from runtime.orchestrator import ApprovalProvider, GoalExecutor, ReadinessProvider, ReadinessReport

        class Approved(ApprovalProvider):
            def verify(self, task_id, approval_ref, required_human_gates):
                return True

        class Ready(ReadinessProvider):
            def evaluate(self, plan):
                return ReadinessReport(
                    sandbox_status="VERIFIED", cli_status="VERIFIED",
                    model_identity_status="VERIFIED", account_status="VERIFIED",
                )

        class Executor(GoalExecutor):
            def execute(self, plan, project):
                raise AssertionError("Untrusted executor must not be called")

        runtime = RuntimeOrchestrator(
            self.store, readiness_provider=Ready(),
            approval_provider=Approved(), executor=Executor(),
        )
        executable_project = replace(self.project, execution_enabled=True)
        runtime.create_plan(self.plan, executable_project, explicit_user_opt_in=True)
        result = runtime.execute_goal(
            self.plan.task_id, executable_project,
            explicit_user_opt_in=True, approval_ref="verified-host-approval",
        )
        self.assertEqual("BLOCKED", result.status)
        state, _, _ = self.store.read_state(self.plan.task_id)
        self.assertEqual("PLANNED", state["task_status"])
        self.assertEqual("NOT_STARTED", state["review_status"])
        self.assertIsNone(state["approval_ref"])

    def test_goal_fails_closed_without_trusted_readiness_and_approval(self) -> None:
        from runtime.orchestrator import ApprovalProvider

        class Approved(ApprovalProvider):
            def verify(self, task_id, approval_ref, required_human_gates):
                return True

        runtime = RuntimeOrchestrator(self.store, approval_provider=Approved())
        executable_project = replace(self.project, execution_enabled=True)
        runtime.create_plan(self.plan, executable_project, explicit_user_opt_in=True)
        result = runtime.execute_goal(
            self.plan.task_id, executable_project,
            explicit_user_opt_in=True, approval_ref="verified-host-approval",
        )
        self.assertEqual("BLOCKED", result.status)
        self.assertTrue(any("UNKNOWN" in item or "No trusted" in item for item in result.reasons))


if __name__ == "__main__":
    unittest.main()
