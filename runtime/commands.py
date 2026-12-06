"""Host API for the independent Track B plan-only command surface.

The host supplies a reviewed ProjectContextProvider. No shell commands, model
invocations, arbitrary provider imports, or assistant handoff writes occur here.
"""
from __future__ import annotations

from runtime.adapters.project import ProjectContextProvider
from runtime.orchestrator import GoalResult, RuntimeOrchestrator
from runtime.plan import ExecutionPlan, PlanValidator
from runtime.state.store import RuntimeStateStore


class RuntimeCommands:
    def __init__(self, provider: ProjectContextProvider, executor=None) -> None:
        self._provider = provider
        self._executor = executor

    def _project(self, project_id: str):
        project = self._provider.resolve(project_id)
        if project.project_id != project_id:
            raise PermissionError("Project Adapter resolved a different project.")
        if project.state_root != "automation/handoffs" or project.plan_root != "automation/plans":
            raise PermissionError("Project Adapter must use independent automation roots.")
        return project

    def plan(self, plan: ExecutionPlan, *, explicit_user_opt_in: bool):
        project = self._project(plan.project_id)
        return RuntimeOrchestrator(
            RuntimeStateStore(project.project_root), executor=self._executor
        ).create_plan(
            plan, project, explicit_user_opt_in=explicit_user_opt_in,
        )

    def status(self, project_id: str, task_id: str) -> dict:
        project = self._project(project_id)
        store = RuntimeStateStore(project.project_root)
        plan = store.read_plan(task_id)
        if plan.project_id != project.project_id or plan.domain_id != project.domain_id:
            raise PermissionError("Task does not belong to the resolved project.")
        state, revision, sha = store.read_state(task_id)
        return {
            "task_id": task_id,
            "task_status": state["task_status"],
            "review_status": state.get("review_status"),
            "plan_revision": state.get("plan_revision", 1),
            "revision": revision,
            "state_sha256": sha,
            "plan_sha256": state["plan_sha256"],
        }

    def goal(self, project_id: str, task_id: str, *,
             explicit_user_opt_in: bool, approval_ref: str | None = None) -> GoalResult:
        project = self._project(project_id)
        return RuntimeOrchestrator(
            RuntimeStateStore(project.project_root), executor=self._executor
        ).execute_goal(
            task_id, project, explicit_user_opt_in=explicit_user_opt_in,
            approval_ref=approval_ref,
        )

    def resume(self, project_id: str, task_id: str) -> dict:
        project = self._project(project_id)
        store = RuntimeStateStore(project.project_root)
        plan = store.read_plan(task_id)
        order = PlanValidator().validate(plan, project)
        state, revision, sha = store.read_state(task_id)
        from runtime.state.promotion import PromotionJournal

        unresolved = PromotionJournal(project.project_root, task_id).unresolved_intents()
        if unresolved:
            return {
                "task_id": task_id,
                "task_status": state["task_status"],
                "revision": revision,
                "state_sha256": sha,
                "plan_sha256": state["plan_sha256"],
                "step_order": order,
                "execution_status": "BLOCKED",
                "reason": f"Unresolved promotion journal intent ({unresolved[0]['journal_id']}) requires reconciliation.",
            }
        from runtime.executor import SecureGoalExecutor

        ready = isinstance(self._executor, SecureGoalExecutor) and self._executor._verify_host_authenticity()
        return {
            "task_id": task_id,
            "task_status": state["task_status"],
            "revision": revision,
            "state_sha256": sha,
            "plan_sha256": state["plan_sha256"],
            "step_order": order,
            "execution_status": "READY_FOR_GOAL" if (ready and project.execution_enabled) else "BLOCKED",
            "reason": (
                "Trusted Secure Executor verified; invoke goal with signed approval."
                if (ready and project.execution_enabled)
                else "Trusted Secure Executor is not registered."
            ),
        }

    def refine(
        self,
        project_id: str,
        new_plan: ExecutionPlan,
        *,
        feedback: str,
        explicit_user_opt_in: bool,
    ) -> tuple[dict, int, str]:
        if not explicit_user_opt_in:
            raise PermissionError("The automated workflow must be explicitly selected by the user.")
        project = self._project(project_id)
        if new_plan.project_id != project.project_id:
            raise PermissionError("Refined plan project_id does not match resolved project.")
        PlanValidator().validate(new_plan, project)
        store = RuntimeStateStore(project.project_root)
        _, revision, sha = store.read_state(new_plan.task_id)
        return store.refine_plan(
            new_plan,
            feedback=feedback,
            expected_revision=revision,
            expected_sha256=sha,
        )
