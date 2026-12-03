from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Protocol, Sequence

from runtime.adapters.project import ProjectContext
from runtime.plan import ExecutionPlan, PlanValidator
from runtime.state.store import RuntimeStateStore


@dataclass(frozen=True)
class ReadinessReport:
    sandbox_status: str = "UNKNOWN"
    cli_status: str = "UNKNOWN"
    model_identity_status: str = "UNKNOWN"
    account_status: str = "NOT_REQUIRED"
    reasons: tuple[str, ...] = ()


class ReadinessProvider(Protocol):
    def evaluate(self, plan: ExecutionPlan) -> ReadinessReport:
        ...


class ApprovalProvider(Protocol):
    def verify(
        self,
        task_id: str,
        approval_ref: str,
        required_human_gates: Sequence[str],
    ) -> bool:
        ...


class GoalExecutor(Protocol):
    def execute(self, plan: ExecutionPlan, project: ProjectContext) -> object:
        ...


class UnavailableReadinessProvider:
    def evaluate(self, plan: ExecutionPlan) -> ReadinessReport:
        return ReadinessReport(reasons=(
            "No trusted OS Sandbox Provider is registered.",
            "Actual CLI/account capability has not been verified.",
            "Actual runtime model identity is UNKNOWN.",
        ))


class UnavailableApprovalProvider:
    def verify(self, task_id: str, approval_ref: str, required_human_gates: Sequence[str]) -> bool:
        return False


@dataclass(frozen=True)
class GoalResult:
    task_id: str
    status: str
    reasons: tuple[str, ...] = ()
    execution_result: Optional[object] = None


class RuntimeOrchestrator:
    """Independent /plan and /goal orchestration. Goal execution is fail-closed by default."""

    def __init__(
        self,
        state_store: RuntimeStateStore,
        readiness_provider: Optional[ReadinessProvider] = None,
        approval_provider: Optional[ApprovalProvider] = None,
        executor: Optional[GoalExecutor] = None,
        plan_validator: Optional[PlanValidator] = None,
    ) -> None:
        self.state_store = state_store
        self.readiness_provider = readiness_provider or UnavailableReadinessProvider()
        self.approval_provider = approval_provider or UnavailableApprovalProvider()
        self.executor = executor
        self.plan_validator = plan_validator or PlanValidator()

    def create_plan(
        self,
        plan: ExecutionPlan,
        project: ProjectContext,
        *,
        explicit_user_opt_in: bool,
    ) -> tuple[dict, int, str]:
        if not explicit_user_opt_in:
            raise PermissionError("The automated workflow must be explicitly selected by the user.")
        if not project.planning_enabled:
            raise PermissionError("The Project Adapter does not enable automated planning.")
        if self.state_store.project_root != project.project_root.resolve():
            raise PermissionError("Runtime state root must be scoped to the trusted Project Adapter root.")
        self.plan_validator.validate(plan, project)
        return self.state_store.create(plan)

    def execute_goal(
        self,
        task_id: str,
        project: ProjectContext,
        *,
        explicit_user_opt_in: bool,
        approval_ref: Optional[str] = None,
    ) -> GoalResult:
        if not explicit_user_opt_in:
            return GoalResult(task_id, "BLOCKED", ("Explicit automated-workflow opt-in is required.",))
        if not project.execution_enabled:
            return GoalResult(task_id, "BLOCKED", ("Project Adapter execution is disabled.",))
        if self.state_store.project_root != project.project_root.resolve():
            return GoalResult(task_id, "BLOCKED", ("Runtime state root does not match the trusted Project Adapter root.",))
        if not approval_ref:
            return GoalResult(task_id, "BLOCKED", ("A trusted approval record is required.",))
        try:
            plan = self.state_store.read_plan(task_id)
            state, _, _ = self.state_store.read_state(task_id)
        except (OSError, ValueError, KeyError, RuntimeError) as exc:
            return GoalResult(task_id, "BLOCKED", (f"Task plan/state cannot be verified: {type(exc).__name__}",))
        if state.get("task_status") not in {"PLANNED", "APPROVED"}:
            return GoalResult(task_id, "BLOCKED", ("Task state is not eligible for goal execution.",))
        if not self.approval_provider.verify(task_id, approval_ref, plan.human_gates):
            return GoalResult(task_id, "BLOCKED", ("Trusted approval for the task's required human gates is missing.",))
        try:
            self.plan_validator.validate(plan, project)
        except ValueError as exc:
            return GoalResult(task_id, "BLOCKED", (f"Frozen plan no longer matches the Project Adapter: {exc}",))
        readiness = self.readiness_provider.evaluate(plan)
        reasons = list(readiness.reasons)
        required_readiness = [
            ("sandbox", readiness.sandbox_status),
            ("CLI", readiness.cli_status),
            ("model identity", readiness.model_identity_status),
        ]
        if project.domain_id == "finance":
            required_readiness.append(("account", readiness.account_status))
        for name, value in required_readiness:
            if value != "VERIFIED":
                reasons.append(f"{name} readiness is {value}, not VERIFIED.")
        if reasons:
            return GoalResult(task_id, "BLOCKED", tuple(reasons))
        if self.executor is None:
            return GoalResult(task_id, "BLOCKED", ("No trusted GoalExecutor is registered.",))
        try:
            current_state, revision, digest = self.state_store.read_state(task_id)
            if current_state.get("task_status") == "PLANNED":
                _, revision, digest = self.state_store.update_state(
                    task_id,
                    {"task_status": "APPROVED", "approval_ref": approval_ref},
                    expected_revision=revision,
                    expected_sha256=digest,
                )
            _, _, digest = self.state_store.update_state(
                task_id,
                {"task_status": "EXECUTING", "updated_by": "runtime-orchestrator"},
                expected_revision=revision,
                expected_sha256=digest,
            )
        except (OSError, ValueError, RuntimeError) as exc:
            return GoalResult(task_id, "BLOCKED", (f"Task state could not enter EXECUTING: {type(exc).__name__}",))
        try:
            result = self.executor.execute(plan, project)
        except Exception as exc:
            try:
                failed_state, failed_revision, failed_digest = self.state_store.read_state(task_id)
                if failed_state.get("task_status") == "EXECUTING":
                    self.state_store.update_state(
                        task_id,
                        {"task_status": "FAILED", "last_error": type(exc).__name__},
                        expected_revision=failed_revision,
                        expected_sha256=failed_digest,
                    )
            except Exception:
                pass
            return GoalResult(task_id, "FAILED", (f"GoalExecutor failed: {type(exc).__name__}",))
        # Successful execution is not task completion: an independent Review and
        # delivery gate must still run before the task can become COMPLETED.
        try:
            completed_state, completed_revision, completed_digest = self.state_store.read_state(task_id)
            if completed_state.get("task_status") != "EXECUTING":
                return GoalResult(
                    task_id, "BLOCKED",
                    ("Executor returned, but task state changed unexpectedly; manual reconciliation is required.",),
                    execution_result=result,
                )
            self.state_store.update_state(
                task_id,
                {
                    "task_status": "WAITING_REVIEW",
                    "review_status": "PENDING",
                    "updated_by": "runtime-orchestrator",
                },
                expected_revision=completed_revision,
                expected_sha256=completed_digest,
            )
        except Exception as exc:
            return GoalResult(
                task_id, "BLOCKED",
                (f"Execution returned but WAITING_REVIEW state could not be persisted: {type(exc).__name__}",),
                execution_result=result,
            )
        return GoalResult(task_id, "WAITING_REVIEW", execution_result=result)
