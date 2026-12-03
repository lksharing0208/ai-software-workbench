from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Optional, Sequence


class Operation(str, Enum):
    READ_SOURCE = "read_source"
    REVIEW = "review"
    WRITE_WORKSPACE = "write_workspace"
    BUILD = "build"
    TEST = "test"
    SERVICE_CALL = "service_call"
    GIT_COMMIT = "git_commit"
    GIT_PUSH = "git_push"
    GIT_BRANCH_CREATE = "git_branch_create"
    MERGE = "merge"
    NETWORK_ACCESS = "network_access"
    DATABASE_WRITE = "database_write"
    PRODUCTION_WRITE = "production_write"
    CICD = "cicd"
    DEPLOY = "deploy"
    FUNDS_WRITE = "funds_write"
    REAL_TRADE = "real_trade"
    BYPASS_SANDBOX = "bypass_sandbox"
    SKIP_PERMISSIONS = "skip_permissions"


class DecisionStatus(str, Enum):
    ALLOW = "ALLOW"
    REQUIRE_APPROVAL = "REQUIRE_APPROVAL"
    DENY = "DENY"


@dataclass(frozen=True)
class PolicyContext:
    project_root: Path
    allowed_actions: frozenset[str]
    denied_actions: frozenset[str] = frozenset()
    allowed_paths: Sequence[Path] = ()
    risk_level: str = "UNKNOWN"
    human_approved_actions: frozenset[str] = frozenset()


@dataclass(frozen=True)
class PolicyDecision:
    status: DecisionStatus
    operation: str
    reason: str
    normalized_path: Optional[str] = None

    @property
    def allowed(self) -> bool:
        return self.status is DecisionStatus.ALLOW


HARD_DENY = frozenset({
    Operation.GIT_PUSH.value,
    Operation.GIT_BRANCH_CREATE.value,
    Operation.MERGE.value,
    Operation.SERVICE_CALL.value,
    Operation.NETWORK_ACCESS.value,
    Operation.DATABASE_WRITE.value,
    Operation.PRODUCTION_WRITE.value,
    Operation.CICD.value,
    Operation.DEPLOY.value,
    Operation.FUNDS_WRITE.value,
    Operation.REAL_TRADE.value,
    Operation.BYPASS_SANDBOX.value,
    Operation.SKIP_PERMISSIONS.value,
})


def _within(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except (OSError, ValueError):
        return False


def evaluate_operation(
    operation: Operation,
    context: PolicyContext,
    resource_path: Optional[Path] = None,
) -> PolicyDecision:
    action = operation.value
    if action in HARD_DENY:
        return PolicyDecision(DecisionStatus.DENY, action, "Operation is hard-denied by the Workbench safety baseline.")
    if action in context.denied_actions:
        return PolicyDecision(DecisionStatus.DENY, action, "Operation is explicitly denied by the project policy.")
    if action not in context.allowed_actions:
        return PolicyDecision(DecisionStatus.DENY, action, "Operation is not present in the task's explicit authorization.")

    normalized_path = None
    if operation in {Operation.READ_SOURCE, Operation.REVIEW, Operation.WRITE_WORKSPACE, Operation.BUILD, Operation.TEST}:
        if resource_path is None:
            return PolicyDecision(DecisionStatus.DENY, action, "A resource path is required for this operation.")
        resolved = resource_path.resolve()
        normalized_path = str(resolved)
        project_root = context.project_root.resolve()
        valid_roots = [root for root in context.allowed_paths if _within(root, project_root)]
        if not valid_roots or not any(_within(resolved, root) for root in valid_roots):
            return PolicyDecision(DecisionStatus.DENY, action, "Resource path is outside the project-root-bound task allowlist.", normalized_path)

    if context.risk_level not in {"L1", "L2", "L3", "L4"}:
        return PolicyDecision(DecisionStatus.DENY, action, "Unknown risk level fails closed.", normalized_path)

    if context.risk_level in {"L3", "L4"} and operation in {Operation.WRITE_WORKSPACE, Operation.SERVICE_CALL, Operation.GIT_COMMIT}:
        if action not in context.human_approved_actions:
            return PolicyDecision(
                DecisionStatus.REQUIRE_APPROVAL, action,
                "High-risk operation requires a separately recorded human approval.", normalized_path,
            )

    return PolicyDecision(DecisionStatus.ALLOW, action, "Explicit task authorization and scope checks passed.", normalized_path)
