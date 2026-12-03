"""Persist Track B detail and a v1.1-compatible projection in the same state.json."""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from runtime.config import POLICY, ROOT, digest, write

SCHEMA = Draft202012Validator(
    json.loads((ROOT / "templates/handoff-state.schema.json").read_text(encoding="utf-8"))
)
STAGES = {
    "EXPLORE": "exploration",
    "PLAN": "exploration",
    "INIT_BRANCH": "exploration",
    "DESIGN": "architecture_design",
    "DESIGN_REVIEW": "design_review",
    "IMPLEMENT": "implementation",
    "DETERMINISTIC_GATE": "verification",
    "BUILD_HANDOFF": "verification",
    "CODE_BLIND_REVIEW": "code_review",
    "DELIVERY": "delivery",
    "RESCUE": "bugfix",
    "ARBITER": "requirement_design",
}


def persist(task: Path, plan: dict[str, Any], state: dict[str, Any]) -> None:
    status = state["auto_status"]
    stage = state["auto_stage"]
    base = "handoffs/" + plan["task_id"] + "/"
    checks = state["checks"]
    expected = next(
        step["gate_commands"]
        for step in plan["steps"]
        if step["id"] == "DETERMINISTIC_GATE"
    )
    count = sum(len(commands) for commands in expected.values())
    validation = "not_run"
    if checks:
        if any(x["exit_code"] != 0 for x in checks):
            validation = "fail"
        else:
            validation = "pass" if len(checks) == count else "partial"

    now = dt.datetime.now(dt.timezone.utc).isoformat()
    repos_projection: dict[str, Any] = {}
    for alias, repo_info in plan["repos"].items():
        head_sha = (
            state.get("heads", {}).get(alias)
            or state.get("start_heads", {}).get(alias)
            or state.get("previous_heads", {}).get(alias)
            or repo_info["sha"]
        )
        patch_file = task / "diffs" / f"{alias}.patch"
        repos_projection[alias] = {
            **repo_info,
            "observed_head_sha": head_sha,
            "dirty": False,
            "source_scope": plan.get("files", {}).get(alias, []),
            "diff_sha256": (
                digest(patch_file.read_bytes()) if patch_file.exists() else None
            ),
        }

    author_models = sorted(
        set(state.get("authors", [])) | set(state.get("code_authors", []))
    )
    prev_state_path = task / "state.json"
    prev_sha = (
        digest(prev_state_path.read_bytes()) if prev_state_path.exists() else None
    )
    prev_rev = state.get("handoff", {}).get("state_revision", 0)

    state.update(
        schema_version="1.1.0",
        mode="HYBRID",
        title=plan["goal"],
        risk_level=plan["risk_level"],
        repos=repos_projection,
        project={"id": task.parent.parent.name, "name": task.parent.parent.name},
        task_status={"BLOCKED": "WAITING_INPUT", "PLANNED": "PENDING"}.get(
            status, status
        ),
        stage=STAGES[stage],
        gate_status={
            "BLOCKED": "blocked",
            "COMPLETED": "waiting_merge",
            "PLANNED": "waiting_approval",
        }.get(status, "waiting_review"),
        next_hop=dict(
            client="Track B",
            model_profile="Runner",
            thinking="none",
            goal={
                "BLOCKED": "核对阻断记录",
                "COMPLETED": "人工审阅特性分支",
                "PLANNED": "启动已冻结任务",
            }.get(status, stage),
        ),
        artifacts=dict(
            plan_doc_path=base + "auto-plan.json",
            task_doc_path=(
                base + "artifacts/design.md"
                if (task / "artifacts/design.md").exists()
                else None
            ),
            frozen_decisions_path=(
                base + "auto-decisions.md"
                if (task / "auto-decisions.md").exists()
                else None
            ),
            next_prompt_path=base + "next-prompt.md",
            evidence_bundle_path=(
                base + "evidence-bundle.md"
                if (task / "evidence-bundle.md").exists()
                else None
            ),
            diff_path=base + "diff.patch" if (task / "diff.patch").exists() else None,
        ),
        review_policy=dict(
            required_independent_review=True,
            reviewer_read_only=True,
            author_models=author_models,
            excluded_reviewers=author_models,
        ),
        retry_control=dict(
            retry_count=state.get("gate_failures", 0),
            max_retries=POLICY["max_gate_rounds"],
            last_error_signature=state.get("last_error_signature"),
            model_escalation_level=min(2, state.get("gate_failures", 0)),
        ),
        handoff=dict(
            protocol_version="1.1.0",
            state_revision=prev_rev + 1,
            baseline_policy="ignore_handoff_metadata_only",
            previous_state_sha=prev_sha,
            captured_at=now,
        ),
        validation=dict(status=validation, checks=checks),
        updated_at=now,
    )
    if state["calls"]:
        event = state["calls"][-1]
        state["last_hop"] = dict(
            client=event["engine"],
            model_profile=event["requested_model"],
            thinking=event.get("thinking") or "UNKNOWN",
            runtime_model_id=event.get("runtime_model_id"),
            identity_verified=event.get("identity_verified", False),
            verified_at=event.get("verified_at"),
        )
    SCHEMA.validate(state)
    write(task / "state.json", state)
