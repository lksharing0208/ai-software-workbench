"""Freeze exact staged Git trees and gate results for blind review."""

from __future__ import annotations

import json
from typing import Any

from runtime.config import clean_text, digest, git, require, safe_name, write
from runtime.tools.cli_bridge import attestation


def build(args: Any) -> None:
    task = args.auto_evidence.resolve()
    state = json.loads((task / "state.json").read_text(encoding="utf-8"))
    require(
        state["task_id"] == args.task_id and state["execution_track"] == "FULL_AUTO",
        "wrong auto task",
    )
    plan = json.loads((task / "auto-plan.json").read_text(encoding="utf-8"))
    require(
        state["plan_sha256"] == digest((task / "auto-plan.json").read_bytes()),
        "plan drift",
    )
    ids = dict(x.split("=", 1) for x in args.auto_base)
    repos = dict(x.split("=", 1) for x in args.repo)
    require(
        ids.keys() == repos.keys() == plan["repos"].keys(),
        "incomplete repository snapshot",
    )
    actor = next(r for r in reversed(state["calls"]) if r["stage"] == "IMPLEMENT")
    verified, _, proof = attestation(actor["engine"], actor["run_id"], 0)
    require(
        args.identity_verified
        and actor["identity_verified"]
        and args.runtime_model_id == verified == actor["runtime_model_id"]
        and proof == actor["evidence_sha256"]
        and args.verified_at == actor["verified_at"],
        "invalid implementer attestation",
    )
    patches: list[str] = []
    rows: list[dict[str, Any]] = []
    has_changes = False
    for alias, path in sorted(repos.items()):
        safe_name(alias)
        sha = ids[alias]
        require(sha == plan["repos"][alias]["sha"], "snapshot baseline mismatch")
        start = state["start_heads"][alias]
        require(git(path, "rev-parse", "HEAD").strip() == start, "revision base drift")
        tree = git(path, "write-tree").strip()
        checks = [g for g in state["checks"] if g["repo"] == alias]
        gates = next(
            step["gate_commands"][alias]
            for step in plan["steps"]
            if step["id"] == "DETERMINISTIC_GATE"
        )
        require([g["argv"] for g in checks] == gates, "incomplete gate sequence")
        require(
            checks and all(g["tree"] == tree and g["exit_code"] == 0 for g in checks),
            "quality gate evidence differs from staged tree",
        )
        patch = clean_text(
            git(
                path,
                "diff",
                "--cached",
                "--no-ext-diff",
                "--no-textconv",
                "--no-renames",
                start,
                "--",
            )
        )
        has_changes |= bool(patch)
        write(task / "diffs" / (alias + ".patch"), patch)
        rows.append(
            dict(
                repo=alias,
                frozen_main=sha,
                base=start,
                tree=tree,
                diff_sha256=digest(patch),
                checks=checks,
            )
        )
        patches.append("## " + alias + "\n" + patch)
    require(has_changes, "NO_OP: no changes against revision start")
    write(task / "diff.patch", "\n".join(patches))
    write(
        task / "evidence-bundle.md",
        "# 验证证据\n\n" + json.dumps(rows, ensure_ascii=False, indent=2),
    )
