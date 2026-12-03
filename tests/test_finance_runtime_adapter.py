from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from runtime.adapters.finance import (
    FINANCE_FORBIDDEN_ACTIONS,
    FINANCE_HUMAN_GATES,
    FINANCE_QUALITY_GATES,
    build_finance_project_context,
)
from runtime.adapters.project import RepositoryBaseline


class FinanceRuntimeAdapterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name).resolve()
        self.repo_path = self.root / "ai-finance-main"
        (self.repo_path / "src").mkdir(parents=True)
        self.repository = RepositoryBaseline(
            repository_id="investment-main",
            path=self.repo_path,
            branch="main",
            sha="a" * 40,
            allowed_paths=("src", "docs"),
        )

    def tearDown(self) -> None:
        self.temp.cleanup()

    def test_finance_adapter_is_plan_enabled_but_execution_disabled(self) -> None:
        context = build_finance_project_context("ai-financial-investment-assistant", self.root, [self.repository])
        self.assertTrue(context.planning_enabled)
        self.assertFalse(context.execution_enabled)
        self.assertEqual("finance", context.domain_id)
        self.assertEqual("main_only", context.branch_policy)
        self.assertEqual("automation/handoffs", context.state_root)
        self.assertIn("no_frontend_direct_mcp_access", context.quality_gates)

    def test_finance_adapter_requires_non_empty_repo_allowlist(self) -> None:
        with self.assertRaises(ValueError):
            build_finance_project_context("finance", self.root, [])

    def test_finance_adapter_rejects_non_main_or_invalid_sha(self) -> None:
        with self.assertRaises(ValueError):
            build_finance_project_context(
                "finance", self.root, [RepositoryBaseline("repo", self.repo_path, "feature/x", "a" * 40, ("src",))]
            )
        with self.assertRaises(ValueError):
            build_finance_project_context(
                "finance", self.root, [RepositoryBaseline("repo", self.repo_path, "main", "bad-sha", ("src",))]
            )

    def test_finance_adapter_requires_explicit_path_allowlist(self) -> None:
        with self.assertRaises(ValueError):
            build_finance_project_context(
                "finance", self.root, [RepositoryBaseline("repo", self.repo_path, "main", "a" * 40, ())]
            )
        with self.assertRaises(ValueError):
            build_finance_project_context(
                "finance", self.root, [RepositoryBaseline("repo", self.repo_path, "main", "a" * 40, ("../outside",))]
            )

    def test_finance_adapter_hard_denies_money_and_production_actions(self) -> None:
        context = build_finance_project_context("finance", self.root, [self.repository])
        for action in ("real_trading", "broker_order", "funds_write", "production_ddl", "cicd", "git_push"):
            self.assertIn(action, context.forbidden_actions)
        self.assertIn("strategy_rule_change", FINANCE_HUMAN_GATES)
        self.assertIn("independent_account_ledger_review", FINANCE_QUALITY_GATES)


if __name__ == "__main__":
    unittest.main()
