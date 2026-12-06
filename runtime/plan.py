from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Optional, Sequence, Tuple

from runtime.adapters.project import ProjectContext, RepositoryBaseline


_TASK_ID_RE = re.compile(r"^TASK-[0-9]{8}-[A-Z0-9-]+$")
_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
_FORBIDDEN_OPERATIONS = frozenset({
    "git_push", "git_merge", "git_branch_create", "merge", "service_call",
    "cicd", "deploy", "production_write", "real_trading", "funds_write",
    "network_access", "bypass_sandbox",
    "skip_permissions",
})


class PlanValidationError(ValueError):
    pass


@dataclass(frozen=True)
class TaskStep:
    step_id: str
    title: str
    role: str
    repository_id: str
    dependencies: Tuple[str, ...] = ()
    operations: Tuple[str, ...] = ()
    allowlisted_paths: Tuple[str, ...] = ()
    risk_level: str = "L1"
    author_id: Optional[str] = None
    reviewer_id: Optional[str] = None
    artifact_authors: Tuple[str, ...] = ()
    requires_independent_review: bool = False
    human_gate_ids: Tuple[str, ...] = ()

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class ExecutionPlan:
    task_id: str
    project_id: str
    domain_id: str
    goal: str
    engine_mode: str
    terminal_topology: str
    terminal_layout: str
    repositories: Tuple[RepositoryBaseline, ...]
    steps: Tuple[TaskStep, ...]
    requested_model_ids: dict
    human_gates: Tuple[str, ...]
    forbidden_actions: Tuple[str, ...]
    workflow_mode: str = "AUTOMATED"
    status: str = "PLANNED"
    created_at: str = ""
    execution_topology: Optional[str] = None
    plan_revision: int = 1

    def __post_init__(self) -> None:
        if not self.created_at:
            object.__setattr__(
                self,
                "created_at",
                datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            )

    def to_dict(self) -> dict:
        data = {
            "task_id": self.task_id,
            "project_id": self.project_id,
            "domain_id": self.domain_id,
            "goal": self.goal,
            "engine_mode": self.engine_mode,
            "terminal_topology": self.terminal_topology,
            "terminal_layout": self.terminal_layout,
            "repositories": [item.to_dict() for item in self.repositories],
            "steps": [item.to_dict() for item in self.steps],
            "requested_model_ids": dict(self.requested_model_ids),
            "human_gates": list(self.human_gates),
            "forbidden_actions": list(self.forbidden_actions),
            "workflow_mode": self.workflow_mode,
            "status": self.status,
            "created_at": self.created_at,
        }
        if self.execution_topology is not None:
            data["execution_topology"] = self.execution_topology
        if self.plan_revision != 1:
            data["plan_revision"] = self.plan_revision
        return data

    @classmethod
    def from_dict(cls, value: dict) -> "ExecutionPlan":
        repositories = tuple(
            RepositoryBaseline(
                repository_id=item["repository_id"],
                path=Path(item["path"]),
                branch=item["branch"],
                sha=item["sha"],
                allowed_paths=tuple(item.get("allowed_paths", ())),
            )
            for item in value.get("repositories", [])
        )
        steps = tuple(
            TaskStep(
                step_id=item["step_id"],
                title=item["title"],
                role=item["role"],
                repository_id=item["repository_id"],
                dependencies=tuple(item.get("dependencies", ())),
                operations=tuple(item.get("operations", ())),
                allowlisted_paths=tuple(item.get("allowlisted_paths", ())),
                risk_level=item.get("risk_level", "L1"),
                author_id=item.get("author_id"),
                reviewer_id=item.get("reviewer_id"),
                artifact_authors=tuple(item.get("artifact_authors", ())),
                requires_independent_review=bool(item.get("requires_independent_review", False)),
                human_gate_ids=tuple(item.get("human_gate_ids", ())),
            )
            for item in value.get("steps", [])
        )
        return cls(
            task_id=value["task_id"],
            project_id=value["project_id"],
            domain_id=value["domain_id"],
            goal=value["goal"],
            engine_mode=value["engine_mode"],
            terminal_topology=value["terminal_topology"],
            terminal_layout=value["terminal_layout"],
            repositories=repositories,
            steps=steps,
            requested_model_ids=dict(value.get("requested_model_ids", {})),
            human_gates=tuple(value.get("human_gates", ())),
            forbidden_actions=tuple(value.get("forbidden_actions", ())),
            workflow_mode=value.get("workflow_mode", "AUTOMATED"),
            status=value.get("status", "PLANNED"),
            created_at=value.get("created_at", ""),
            execution_topology=value.get("execution_topology"),
            plan_revision=int(value.get("plan_revision", 1)),
        )


class PlanValidator:
    def validate(self, plan: ExecutionPlan, project: ProjectContext) -> Tuple[str, ...]:
        if not _TASK_ID_RE.fullmatch(plan.task_id):
            raise PlanValidationError("task_id must match TASK-YYYYMMDD-TOPIC.")
        if plan.project_id != project.project_id or plan.domain_id != project.domain_id:
            raise PlanValidationError("Plan project/domain does not match the trusted Project Adapter.")
        if not project.project_root.exists() or not project.project_root.is_dir():
            raise PlanValidationError("Trusted Project Adapter root is not an existing directory.")
        if not project.planning_enabled:
            raise PlanValidationError("Project Adapter does not enable planning.")
        if project.branch_policy != "main_only":
            raise PlanValidationError("Only the main-only branch policy is supported.")
        if plan.engine_mode not in {"HYBRID", "GPT", "GEMINI", "GPT_FULL", "GEMINI_FULL"}:
            raise PlanValidationError("engine_mode must be HYBRID, GPT/GPT_FULL or GEMINI/GEMINI_FULL.")
        if plan.execution_topology is not None and plan.execution_topology not in {
            "CODEX_ANTIGRAVITY", "CODEX_ONLY", "ANTIGRAVITY_ONLY",
        }:
            raise PlanValidationError("execution_topology must be CODEX_ANTIGRAVITY, CODEX_ONLY or ANTIGRAVITY_ONLY.")
        if plan.terminal_topology not in {"SINGLE", "MULTI", "SINGLE_TERMINAL", "MULTI_TERMINAL"}:
            raise PlanValidationError("terminal_topology must be SINGLE/SINGLE_TERMINAL or MULTI/MULTI_TERMINAL.")
        if plan.terminal_layout not in {"WEB", "CLIENT", "MIXED"}:
            raise PlanValidationError("terminal_layout must be WEB, CLIENT or MIXED.")
        if project.state_root != "automation/handoffs" or project.plan_root != "automation/plans":
            raise PlanValidationError("Project Adapter must use the independent automation state roots.")
        if plan.workflow_mode != "AUTOMATED" or plan.status != "PLANNED":
            raise PlanValidationError("New plans must start in AUTOMATED / PLANNED state.")
        if not plan.goal.strip() or not plan.steps:
            raise PlanValidationError("A non-empty goal and at least one task step are required.")

        project_repositories = {item.repository_id: item for item in project.repositories}
        plan_repo_ids = [item.repository_id for item in plan.repositories]
        if not plan_repo_ids or len(plan_repo_ids) != len(set(plan_repo_ids)):
            raise PlanValidationError("Plan repositories must be non-empty and unique.")
        if len(project_repositories) != len(project.repositories):
            raise PlanValidationError("Project Adapter repository IDs must be unique.")
        if len({repo.path.resolve() for repo in plan.repositories}) != len(plan.repositories):
            raise PlanValidationError("Plan repository paths must be unique.")
        if not set(plan.human_gates).issubset(set(project.human_gates)):
            raise PlanValidationError("Plan references a human gate outside the Project Adapter.")
        if not set(project.forbidden_actions).issubset(set(plan.forbidden_actions)):
            raise PlanValidationError("Plan must preserve every Project Adapter forbidden action.")
        referenced_gates = {gate for step in plan.steps for gate in step.human_gate_ids}
        if not referenced_gates.issubset(set(plan.human_gates)):
            raise PlanValidationError("Plan-level human_gates must include every step-level human gate.")
        for repo in plan.repositories:
            trusted = project_repositories.get(repo.repository_id)
            if trusted is None:
                raise PlanValidationError(f"Repository is not in the Project Adapter: {repo.repository_id}")
            if repo.branch != "main" or trusted.branch != "main":
                raise PlanValidationError("Automation plans may only target main.")
            if not _SHA_RE.fullmatch(repo.sha) or repo.sha != trusted.sha:
                raise PlanValidationError(f"Repository SHA is not the frozen trusted baseline: {repo.repository_id}")
            if repo.path.resolve() != trusted.path.resolve():
                raise PlanValidationError(f"Repository path does not match Project Adapter: {repo.repository_id}")
            try:
                repo.path.resolve().relative_to(project.project_root.resolve())
            except ValueError as exc:
                raise PlanValidationError(f"Repository escapes the trusted project root: {repo.repository_id}") from exc
            if tuple(repo.allowed_paths) != tuple(trusted.allowed_paths):
                raise PlanValidationError(f"Repository path allowlist differs from Project Adapter: {repo.repository_id}")
            if not trusted.path.exists() or not trusted.path.is_dir():
                raise PlanValidationError(f"Trusted repository path is not an existing directory: {repo.repository_id}")

        step_ids = [item.step_id for item in plan.steps]
        if len(step_ids) != len(set(step_ids)):
            raise PlanValidationError("Task step IDs must be unique.")
        step_map = {item.step_id: item for item in plan.steps}
        for step in plan.steps:
            if not step.step_id.strip() or not step.title.strip():
                raise PlanValidationError("Every step requires a stable ID and title.")
            if step.repository_id not in plan_repo_ids:
                raise PlanValidationError(f"Step references an unknown repository: {step.repository_id}")
            if step.role not in {"planner", "implementer", "tester", "reviewer"}:
                raise PlanValidationError(f"Unsupported task role: {step.role}")
            if step.role in {"planner", "reviewer"} and not set(step.operations).issubset({"read_source", "review"}):
                raise PlanValidationError(f"Read-only role {step.role} may only read source or review.")
            if step.role == "tester" and "write_workspace" in step.operations:
                raise PlanValidationError("Tester role cannot modify source files.")
            if step.role == "implementer" and "write_workspace" not in step.operations:
                raise PlanValidationError(f"Implementer step {step.step_id} must declare write_workspace explicitly.")
            if step.risk_level not in {"L1", "L2", "L3", "L4"}:
                raise PlanValidationError("Unknown risk level; refusing to plan.")
            if set(step.operations) & (_FORBIDDEN_OPERATIONS | project.forbidden_actions):
                raise PlanValidationError(f"Step {step.step_id} contains a forbidden operation.")
            if not set(step.operations).issubset(project.allowed_actions):
                raise PlanValidationError(f"Step {step.step_id} requests an operation outside the Project Adapter allowlist.")
            if step.risk_level in {"L3", "L4"} and not step.human_gate_ids:
                raise PlanValidationError(f"High-risk step {step.step_id} requires explicit human gates.")
            if not set(step.human_gate_ids).issubset(set(project.human_gates)):
                raise PlanValidationError(f"Step {step.step_id} references an unknown human gate.")
            if "write_workspace" in step.operations and not step.allowlisted_paths:
                raise PlanValidationError(f"Write step {step.step_id} requires a non-empty path allowlist.")
            trusted_repo = project_repositories[step.repository_id]
            for path in step.allowlisted_paths:
                relative = PurePosixPath(path)
                if relative.is_absolute() or ".." in relative.parts or not relative.parts:
                    raise PlanValidationError(f"Unsafe path in step {step.step_id}: {path}")
                if not any(path == allowed or path.startswith(allowed.rstrip("/") + "/") for allowed in trusted_repo.allowed_paths):
                    raise PlanValidationError(f"Path is outside the repository allowlist in step {step.step_id}: {path}")
            if len(step.dependencies) != len(set(step.dependencies)):
                raise PlanValidationError(f"Step {step.step_id} contains duplicate dependencies.")
            for dependency in step.dependencies:
                if dependency not in step_map or dependency == step.step_id:
                    raise PlanValidationError(f"Invalid dependency {dependency} in step {step.step_id}.")
            if "write_workspace" in step.operations and project.require_independent_review and not step.requires_independent_review:
                raise PlanValidationError(f"Write step {step.step_id} must declare an independent Review gate.")
            if step.requires_independent_review:
                if not project.require_independent_review or not project.reviewer_must_exclude_all_artifact_authors:
                    raise PlanValidationError("Project Adapter does not enforce independent Review.")
                if not step.reviewer_id or step.reviewer_id in set(step.artifact_authors):
                    raise PlanValidationError(f"Step {step.step_id} reviewer must be independent from every artifact author.")
                if step.author_id and step.reviewer_id == step.author_id:
                    raise PlanValidationError(f"Step {step.step_id} cannot review its own work.")
                reviewer_steps = [
                    candidate for candidate in plan.steps
                    if candidate.role == "reviewer" and candidate.author_id == step.reviewer_id
                    and step.step_id in candidate.dependencies
                ]
                if not reviewer_steps:
                    raise PlanValidationError(f"Step {step.step_id} requires an explicit independent reviewer task depending on its output.")

        return self._topological_order(plan.steps)

    @staticmethod
    def _topological_order(steps: Sequence[TaskStep]) -> Tuple[str, ...]:
        remaining = {item.step_id: set(item.dependencies) for item in steps}
        ordered: list[str] = []
        while remaining:
            ready = sorted(step_id for step_id, deps in remaining.items() if not deps)
            if not ready:
                raise PlanValidationError("Task DAG contains a cycle.")
            for step_id in ready:
                ordered.append(step_id)
                remaining.pop(step_id)
                for deps in remaining.values():
                    deps.discard(step_id)
        return tuple(ordered)
