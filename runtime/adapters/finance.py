from __future__ import annotations

import re
from pathlib import Path
from typing import Sequence

from runtime.adapters.project import ProjectContext, RepositoryBaseline


_SHA_RE = re.compile(r"^[0-9a-f]{40}$")

FINANCE_FORBIDDEN_ACTIONS = frozenset({
    "git_push", "git_merge", "git_branch_create", "merge", "service_call",
    "cicd", "deploy", "production_write", "production_ddl", "real_trading",
    "broker_order", "funds_write", "network_access", "bypass_sandbox",
    "skip_permissions",
})

FINANCE_HUMAN_GATES = (
    "strategy_rule_change",
    "indicator_threshold_change",
    "account_or_funds_boundary_change",
    "risk_release_logic_change",
    "historical_data_rewrite",
    "production_ddl_or_data_write",
    "real_trading_or_broker_order",
    "deployment_or_release",
)

FINANCE_QUALITY_GATES = (
    "market_data_lineage_and_as_of",
    "point_in_time_correctness",
    "fail_closed_on_missing_stale_conflicting_data",
    "no_frontend_direct_mcp_access",
    "backend_authoritative_for_account_and_risk",
    "no_mcp_account_ledger_or_order_execution",
    "money_precision_idempotency_transaction_and_reconciliation",
    "frozen_strategy_rules_and_evidence",
    "independent_finance_strategy_review",
    "independent_account_ledger_review",
    "mcp_scope_and_read_write_boundary_review",
)


def build_finance_project_context(
    project_id: str,
    project_root: Path,
    repositories: Sequence[RepositoryBaseline],
) -> ProjectContext:
    """Build a plan-only Finance context from a separately resolved Project Adapter.

    Repository names, paths, branch SHAs and allowed paths must come from the target
    project's trusted adapter; this function never guesses or discovers repositories.
    """
    if not project_id.strip():
        raise ValueError("A resolved Finance project_id is required.")
    trusted_root = Path(project_root).resolve()
    if not trusted_root.exists() or not trusted_root.is_dir():
        raise ValueError("A resolved Finance project root directory is required.")
    if not repositories:
        raise ValueError("Finance automation requires a non-empty repository allowlist.")
    seen: set[str] = set()
    for repo in repositories:
        if repo.repository_id in seen:
            raise ValueError("Finance repository IDs must be unique.")
        seen.add(repo.repository_id)
        if repo.branch != "main":
            raise ValueError(f"Finance automation is main-only: {repo.repository_id}")
        if not _SHA_RE.fullmatch(repo.sha):
            raise ValueError(f"Finance repository baseline SHA is invalid: {repo.repository_id}")
        if not repo.path.exists() or not repo.path.is_dir():
            raise ValueError(f"Finance repository path is not available: {repo.repository_id}")
        try:
            repo.path.resolve().relative_to(trusted_root)
        except ValueError as exc:
            raise ValueError(f"Finance repository escapes the trusted project root: {repo.repository_id}") from exc
        if not repo.allowed_paths:
            raise ValueError(f"Finance repository requires an explicit file/path allowlist: {repo.repository_id}")
        for allowed in repo.allowed_paths:
            path = Path(allowed)
            if path.is_absolute() or ".." in path.parts or not path.parts:
                raise ValueError(f"Unsafe Finance repository allowlist path: {allowed}")

    return ProjectContext(
        project_id=project_id,
        domain_id="finance",
        adapter_id="ai-finance-investment-automation-rd",
        project_root=trusted_root,
        planning_enabled=True,
        execution_enabled=False,
        repositories=tuple(repositories),
        allowed_actions=frozenset({
            "read_source", "review", "write_workspace", "build", "test", "git_commit",
        }),
        forbidden_actions=FINANCE_FORBIDDEN_ACTIONS,
        human_gates=FINANCE_HUMAN_GATES,
        quality_gates=FINANCE_QUALITY_GATES,
        require_independent_review=True,
        reviewer_must_exclude_all_artifact_authors=True,
        branch_policy="main_only",
        state_root="automation/handoffs",
        plan_root="automation/plans",
    )
