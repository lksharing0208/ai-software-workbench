"""Command-line entry point for Track B Runtime (`python3 -m runtime.cli_entry`, P11 / SR-03).

Supports: plan, status, goal, resume, refine.
Strict fail-closed semantics:
- Never touches Track A handoffs/.
- Never accepts arbitrary user-supplied JSON file paths as policy; ProjectContext
  is resolved ONLY from a host-trusted adapter registry directory (no symlinks,
  hardlinks, or path escapes) with optional SHA-256 digest pinning.
- CLI manifest resolution always forces execution_enabled=False unless a verified
  host SecureGoalExecutor is explicitly attached in trusted Python host code.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Optional, Sequence

from runtime.adapters.project import ProjectContext, RepositoryBaseline
from runtime.commands import RuntimeCommands
from runtime.plan import ExecutionPlan
from runtime.state.paths import checked_path

_PROJECT_ID_RE = re.compile(r"^[A-Za-z0-9._-]+$")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_DEFAULT_REGISTRY_ROOT = Path(__file__).resolve().parent.parent / "projects" / "trusted-adapters"


class TrustedAdapterRegistryProvider:
    """Resolves reviewed ProjectContext manifests strictly inside a host-owned registry root (SR-03)."""

    def __init__(
        self,
        registry_root: Path = _DEFAULT_REGISTRY_ROOT,
        *,
        expected_sha256: Optional[str] = None,
        allow_execution_flag: bool = False,
    ) -> None:
        self._registry_root = Path(registry_root).resolve()
        if not self._registry_root.is_dir():
            raise PermissionError("Trusted adapter registry directory does not exist.")
        if expected_sha256 is not None and not _SHA256_RE.fullmatch(expected_sha256):
            raise PermissionError("Expected adapter SHA-256 must be a 64-character lowercase hex digest.")
        self._expected_sha256 = expected_sha256
        self._allow_execution_flag = allow_execution_flag

    def resolve(self, project_id: str) -> ProjectContext:
        if not project_id or not _PROJECT_ID_RE.fullmatch(project_id) or project_id in {".", ".."}:
            raise PermissionError("Invalid project_id for trusted adapter registry lookup.")
        manifest_path = checked_path(self._registry_root, self._registry_root / f"{project_id}.json")
        if not manifest_path.is_file():
            raise PermissionError(f"Project adapter is not registered in trusted registry: {project_id}")
        raw = manifest_path.read_bytes()
        actual_sha = hashlib.sha256(raw).hexdigest()

        # Verify sidecar .sha256 digest if present, and explicit expected_sha256 if provided
        sidecar = self._registry_root / f"{project_id}.sha256"
        if sidecar.exists():
            sidecar_checked = checked_path(self._registry_root, sidecar)
            pinned = sidecar_checked.read_text(encoding="utf-8").strip().split()[0]
            if not _SHA256_RE.fullmatch(pinned) or pinned != actual_sha:
                raise PermissionError(f"Trusted adapter SHA-256 sidecar mismatch for {project_id}.")
        if self._expected_sha256 is not None and actual_sha != self._expected_sha256:
            raise PermissionError(f"Trusted adapter SHA-256 mismatch for {project_id}.")

        data = json.loads(raw.decode("utf-8"))
        if data.get("project_id") != project_id:
            raise PermissionError("Adapter manifest project_id mismatch.")
        repos = tuple(
            RepositoryBaseline(
                repository_id=item["repository_id"],
                path=Path(item["path"]),
                branch=item["branch"],
                sha=item["sha"],
                allowed_paths=tuple(item.get("allowed_paths", ())),
            )
            for item in data.get("repositories", [])
        )
        # Raw manifest JSON on disk may NEVER self-grant execution_enabled in CLI mode (SR-03).
        execution_enabled = bool(data.get("execution_enabled", False)) if self._allow_execution_flag else False
        return ProjectContext(
            project_id=data["project_id"],
            domain_id=data["domain_id"],
            adapter_id=data["adapter_id"],
            project_root=Path(data["project_root"]),
            planning_enabled=bool(data.get("planning_enabled", True)),
            execution_enabled=execution_enabled,
            repositories=repos,
            allowed_actions=frozenset(data.get("allowed_actions", [])),
            forbidden_actions=frozenset(data.get("forbidden_actions", [])),
            human_gates=tuple(data.get("human_gates", ())),
            quality_gates=tuple(data.get("quality_gates", ())),
            require_independent_review=bool(data.get("require_independent_review", True)),
            reviewer_must_exclude_all_artifact_authors=bool(
                data.get("reviewer_must_exclude_all_artifact_authors", True)
            ),
            branch_policy=data.get("branch_policy", "main_only"),
            state_root=data.get("state_root", "automation/handoffs"),
            plan_root=data.get("plan_root", "automation/plans"),
        )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="wb",
        description="Track B Automated R&D Runtime CLI (plan / status / goal / resume / refine).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    def add_common(p: argparse.ArgumentParser) -> None:
        p.add_argument("--project", required=True, help="Trusted project_id registered in adapter registry")
        p.add_argument(
            "--expected-adapter-sha256",
            default=None,
            help="Optional pinned 64-hex SHA-256 digest of the registered project adapter",
        )

    p_plan = sub.add_parser("plan", help="Freeze an automated execution plan (read-only on source)")
    add_common(p_plan)
    p_plan.add_argument("--spec", required=True, type=Path, help="Path to scoped ExecutionPlan JSON")
    p_plan.add_argument("--opt-in", action="store_true", help="Explicitly opt into Track B automation")

    p_status = sub.add_parser("status", help="Read task status, revision, and frozen plan hash")
    add_common(p_status)
    p_status.add_argument("--task-id", required=True)

    p_goal = sub.add_parser("goal", help="Check gates and execute a frozen plan")
    add_common(p_goal)
    p_goal.add_argument("--task-id", required=True)
    p_goal.add_argument("--approval-ref", default=None)
    p_goal.add_argument("--opt-in", action="store_true", help="Explicitly opt into Track B automation")

    p_resume = sub.add_parser("resume", help="Verify baseline, plan hash, and journal before resuming")
    add_common(p_resume)
    p_resume.add_argument("--task-id", required=True)

    p_refine = sub.add_parser("refine", help="Create a new frozen plan revision and invalidate prior review")
    add_common(p_refine)
    p_refine.add_argument("--spec", required=True, type=Path, help="Path to refined ExecutionPlan JSON")
    p_refine.add_argument("--feedback", required=True, help="Human refinement rationale")
    p_refine.add_argument("--opt-in", action="store_true", help="Explicitly opt into Track B automation")

    return parser


def main(
    argv: Sequence[str] | None = None,
    *,
    registry_root: Path = _DEFAULT_REGISTRY_ROOT,
) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        provider = TrustedAdapterRegistryProvider(
            registry_root,
            expected_sha256=args.expected_adapter_sha256,
            allow_execution_flag=False,
        )
        commands = RuntimeCommands(provider)
        if args.command == "plan":
            plan = ExecutionPlan.from_dict(json.loads(args.spec.read_text(encoding="utf-8")))
            state, rev, sha = commands.plan(plan, explicit_user_opt_in=bool(args.opt_in))
            out = {
                "task_id": plan.task_id,
                "task_status": state["task_status"],
                "revision": rev,
                "state_sha256": sha,
                "plan_sha256": state["plan_sha256"],
            }
        elif args.command == "status":
            out = commands.status(args.project, args.task_id)
        elif args.command == "goal":
            res = commands.goal(
                args.project,
                args.task_id,
                explicit_user_opt_in=bool(args.opt_in),
                approval_ref=args.approval_ref,
            )
            out = {"task_id": res.task_id, "status": res.status, "reasons": list(res.reasons)}
            print(json.dumps(out, ensure_ascii=False, indent=2))
            return 0 if res.status in {"WAITING_REVIEW", "COMPLETED"} else 2
        elif args.command == "resume":
            out = commands.resume(args.project, args.task_id)
        elif args.command == "refine":
            plan = ExecutionPlan.from_dict(json.loads(args.spec.read_text(encoding="utf-8")))
            state, rev, sha = commands.refine(
                args.project, plan, feedback=args.feedback, explicit_user_opt_in=bool(args.opt_in)
            )
            out = {
                "task_id": plan.task_id,
                "task_status": state["task_status"],
                "plan_revision": state["plan_revision"],
                "review_status": state["review_status"],
                "revision": rev,
                "state_sha256": sha,
                "plan_sha256": state["plan_sha256"],
            }
        else:
            parser.error("Unknown command")
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0
    except Exception as exc:
        print(json.dumps({"status": "ERROR", "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
