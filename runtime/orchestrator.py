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
        # Only a host-minted SecureGoalExecutor (verified via process-local factory token)
        # may execute. Arbitrary injected readiness, approval, and executor objects are
        # never trusted and never invoked.
        from runtime.executor import SecureGoalExecutor

        if not isinstance(self.executor, SecureGoalExecutor) or not self.executor._verify_host_authenticity():
            return GoalResult(task_id, "BLOCKED", (
                "No trusted Secure Executor is registered; host sandbox, identity, approval and fencing are not verified.",
            ))
        try:
            plan = self.state_store.read_plan(task_id)
            state, _, _ = self.state_store.read_state(task_id)
            plan_sha256 = str(state.get("plan_sha256", ""))
        except Exception as exc:
            return GoalResult(task_id, "BLOCKED", (f"Frozen plan or state verification failed: {exc}",))

        status, reasons, details = self.executor.execute_secure(
            task_id=task_id,
            plan=plan,
            plan_sha256=plan_sha256,
            project=project,
            store=self.state_store,
            approval_ref=approval_ref,
        )
        return GoalResult(task_id, status, reasons, execution_result=details)
