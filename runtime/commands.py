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
    def __init__(self, provider: ProjectContextProvider) -> None:
        self._provider = provider

    def _project(self, project_id: str):
        project = self._provider.resolve(project_id)
        if project.project_id != project_id:
            raise PermissionError("Project Adapter resolved a different project.")
        if project.state_root != "automation/handoffs" or project.plan_root != "automation/plans":
            raise PermissionError("Project Adapter must use independent automation roots.")
        return project

    def plan(self, plan: ExecutionPlan, *, explicit_user_opt_in: bool):
        project = self._project(plan.project_id)
        return RuntimeOrchestrator(RuntimeStateStore(project.project_root)).create_plan(
            plan, project, explicit_user_opt_in=explicit_user_opt_in,
        )

    def status(self, project_id: str, task_id: str) -> dict:
        project = self._project(project_id)
        store = RuntimeStateStore(project.project_root)
        plan = store.read_plan(task_id)
        if plan.project_id != project.project_id or plan.domain_id != project.domain_id:
            raise PermissionError("Task does not belong to the resolved project.")
        state, revision, sha = store.read_state(task_id)
        return {"task_id": task_id, "task_status": state["task_status"],
                "revision": revision, "state_sha256": sha,
                "plan_sha256": state["plan_sha256"]}

    def goal(self, project_id: str, task_id: str, *,
             explicit_user_opt_in: bool, approval_ref: str | None = None) -> GoalResult:
        project = self._project(project_id)
        return RuntimeOrchestrator(RuntimeStateStore(project.project_root)).execute_goal(
            task_id, project, explicit_user_opt_in=explicit_user_opt_in,
            approval_ref=approval_ref,
        )

    def resume(self, project_id: str, task_id: str) -> dict:
        project = self._project(project_id)
        store = RuntimeStateStore(project.project_root)
        plan = store.read_plan(task_id)
        order = PlanValidator().validate(plan, project)
        state, revision, sha = store.read_state(task_id)
        return {"task_id": task_id, "task_status": state["task_status"],
                "revision": revision, "state_sha256": sha,
                "plan_sha256": state["plan_sha256"],
                "step_order": order, "execution_status": "BLOCKED",
                "reason": "Trusted Secure Executor is not registered."}
