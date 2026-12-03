#!/usr/bin/env python3
"""Build a deterministic web/desktop handoff package. Python 3.9+, stdlib only."""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Optional

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

from runtime.security.content_scan import redact_sensitive_text, scan_text, summarize_findings
from handoff_state import (
    atomic_write_text, exclusive_file_lock, initialize_state_if_absent, read_state_with_sha,
)

TASK_RE = re.compile(r"^TASK-[0-9]{8}-[A-Z0-9-]+$")
SECRET_PATH_RE = re.compile(
    r"(^|/)(\.env($|\.)|\.ssh/|id_rsa|id_ed25519)|"
    r"(^|/)[^/]*(secret|token|credential|private.?key)[^/]*|"
    r"\.(pem|key|p12|pfx)$",
    re.IGNORECASE,
)
SECRET_VALUE_RE = re.compile(
    r"(?i)\b(password|passwd|token|secret|api[_-]?key|authorization)\b"
    r"(\s*[:=]\s*)([^\s,;]+)"
)
MAX_FILE_BYTES = 2 * 1024 * 1024
MAX_REPO_DIFF_BYTES = 12 * 1024 * 1024
MAX_TOTAL_DIFF_BYTES = 24 * 1024 * 1024


def run_git(repo: Path, args: list[str]) -> tuple[int, str, str]:
    try:
        result = subprocess.run(
            ["git", *args],
            cwd=str(repo),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        return result.returncode, result.stdout.strip(), result.stderr.strip()
    except FileNotFoundError:
        return 127, "", "git executable not found"


def sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def display_path(path: Path, project_root: Path) -> str:
    resolved = path.resolve()
    try:
        return resolved.relative_to(project_root.resolve()).as_posix()
    except ValueError:
        return f"external-log:{path.name}"


def safe_untracked_patch(repo: Path, relative_path: str) -> tuple[str, Optional[str]]:
    normalized = relative_path.replace("\\", "/")
    if SECRET_PATH_RE.search(normalized):
        return "", "sensitive-path"
    path = repo / relative_path
    if not path.is_file():
        return "", "not-a-regular-file"
    if path.stat().st_size > MAX_FILE_BYTES:
        return "", "file-too-large"
    raw = path.read_bytes()
    if b"\x00" in raw:
        return "", "binary-file"
    result = subprocess.run(
        ["git", "diff", "--no-index", "--binary", "--", "/dev/null", relative_path],
        cwd=str(repo),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if result.returncode not in (0, 1):
        return "", "diff-generation-failed"
    return result.stdout, None


def collect_repo_snapshot(repo: Path, name: str, role: str) -> tuple[dict[str, Any], str, list[str]]:
    if not repo.exists():
        raise ValueError(f"Repository path does not exist: {repo}")
    code, branch, error = run_git(repo, ["rev-parse", "--abbrev-ref", "HEAD"])
    if code != 0:
        raise ValueError(f"Not a Git repository: {repo}: {error}")
    _, head, _ = run_git(repo, ["rev-parse", "HEAD"])
    # Handoff state is workflow metadata, not a project source change. Exclude it
    # from the frozen source snapshot so the builder never fingerprints itself.
    source_pathspec = [
        ".",
        ":(exclude)handoffs",
        ":(exclude)automation/handoffs",
        ":(exclude)automation/plans",
        ":(exclude)automation/artifacts",
    ]
    _, status, _ = run_git(
        repo, ["status", "--porcelain=v1", "--untracked-files=all", "--", *source_pathspec]
    )
    _, diff_stat, _ = run_git(repo, ["diff", "--stat", "HEAD", "--", *source_pathspec])
    _, tracked_diff, _ = run_git(repo, ["diff", "--binary", "HEAD", "--", *source_pathspec])
    _, origin_url, _ = run_git(repo, ["remote", "get-url", "origin"])
    if not origin_url:
        raise ValueError(f"Repository {name} has no origin URL; a real repository URL is required.")
    if scan_text(origin_url):
        raise ValueError(f"Repository {name} origin URL contains credential-like content; remove credentials from the remote URL.")

    _, untracked_output, _ = run_git(
        repo, ["ls-files", "--others", "--exclude-standard", "--", *source_pathspec]
    )
    untracked = [line for line in untracked_output.splitlines() if line]
    patches = [tracked_diff] if tracked_diff else []
    skipped: list[str] = []
    changed_paths = [line[3:].strip() for line in status.splitlines() if len(line) > 3]
    sensitive_tracked_paths = [path for path in changed_paths if SECRET_PATH_RE.search(path)]
    if sensitive_tracked_paths:
        raise ValueError(
            f"Repository {name} has changed sensitive paths; evidence collection is blocked: "
            + ", ".join(sorted(sensitive_tracked_paths))
        )

    for relative_path in untracked:
        patch, reason = safe_untracked_patch(repo, relative_path)
        if reason:
            skipped.append(f"{relative_path}: {reason}")
        elif patch:
            patches.append(patch)
            changed_paths.append(relative_path)

    sensitive_untracked_paths = [entry.split(": ", 1)[0] for entry in skipped if entry.endswith(": sensitive-path")]
    if sensitive_untracked_paths:
        raise ValueError(
            f"Repository {name} has untracked sensitive paths; evidence collection is blocked: "
            + ", ".join(sorted(sensitive_untracked_paths))
        )

    diff_text = "\n".join(part for part in patches if part)
    secret_findings = scan_text(diff_text)
    if secret_findings:
        raise ValueError(f"Repository {name} Diff blocked: {summarize_findings(secret_findings)}")
    diff_size = len(diff_text.encode("utf-8"))
    if diff_size > MAX_REPO_DIFF_BYTES:
        raise ValueError(
            f"Diff for {name} exceeds {MAX_REPO_DIFF_BYTES} bytes; split the task or provide a reviewed external artifact."
        )

    snapshot = {
        "url": origin_url,
        "role": role,
        "branch": branch,
        "sha": head,
        "observed_head_sha": head,
        "dirty": bool(status),
        "status_short": status or "(clean)",
        "diff_stat": diff_stat or "(no tracked diff)",
        "diff_sha256": sha256_text(diff_text),
        "diff_size_bytes": diff_size,
        "changed_paths": sorted(set(changed_paths)),
    }
    return snapshot, diff_text, skipped


def redact_log(text: str) -> str:
    return SECRET_VALUE_RE.sub(r"\1\2[REDACTED]", text)


def frozen_snapshot_mismatches(existing_state: dict[str, Any], current_repos: dict[str, Any]) -> list[str]:
    frozen_repos = existing_state.get("repos")
    if not isinstance(frozen_repos, dict):
        return ["state.repos is missing or invalid"]
    mismatches: list[str] = []
    if set(frozen_repos) != set(current_repos):
        mismatches.append("repository set changed")
    fields = ("url", "branch", "sha", "observed_head_sha", "dirty", "diff_sha256", "changed_paths")
    for name in sorted(set(frozen_repos) & set(current_repos)):
        frozen = frozen_repos[name]
        current = current_repos[name]
        for field in fields:
            if frozen.get(field) != current.get(field):
                mismatches.append(f"{name}.{field} changed")
    return mismatches


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Create state once or refresh evidence; ACTIVE_TASK changes require CAS")
    parser.add_argument("--project-root", default=".")
    parser.add_argument("--task-id", required=True)
    parser.add_argument("--title", default="")
    parser.add_argument("--project-id", default="")
    parser.add_argument("--project-name", default="")
    parser.add_argument("--vertical-domain", default=None)
    parser.add_argument("--mode", choices=["HYBRID", "GPT_FULL", "GEMINI_FULL"], default="HYBRID")
    parser.add_argument("--risk-level", choices=["L1", "L2", "L3", "L4"], default="L2")
    parser.add_argument(
        "--stage",
        choices=[
            "exploration", "requirement_design", "architecture_design", "design_review",
            "implementation", "code_review", "bugfix", "verification",
            "service_integration", "final_acceptance", "delivery"
        ],
        default="exploration",
    )
    parser.add_argument(
        "--task-status",
        choices=["PENDING", "RUNNING", "WAITING_INPUT", "WAITING_APPROVAL", "PAUSED", "FAILED", "COMPLETED", "CANCELLED"],
        default="RUNNING",
    )
    parser.add_argument(
        "--gate-status",
        choices=["waiting_input", "waiting_review", "waiting_approval", "waiting_merge", "approved", "rejected", "blocked"],
        default="waiting_input",
    )
    parser.add_argument("--plan-doc", default=None)
    parser.add_argument("--task-doc", default=None)
    parser.add_argument("--frozen-doc", default=None)
    parser.add_argument("--test-log", default=None)
    parser.add_argument("--test-command", default=None)
    parser.add_argument("--test-environment", default=None)
    parser.add_argument("--test-status", choices=["not_run", "pass", "fail", "partial"], default="not_run")
    parser.add_argument("--test-exit-code", type=int, default=None)
    parser.add_argument("--repo", action="append", default=[], help="Additional repository: name=/path")
    parser.add_argument("--decision", action="append", default=[])
    parser.add_argument("--last-client", default="Unknown")
    parser.add_argument("--last-provider", default=None)
    parser.add_argument("--last-model-profile", default="Unknown")
    parser.add_argument("--last-model-id", default=None)
    parser.add_argument("--last-identity-verified", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--last-thinking", default="UNKNOWN")
    parser.add_argument("--summary", default="")
    parser.add_argument("--next-client", default="Unknown")
    parser.add_argument("--next-provider", default=None)
    parser.add_argument("--next-model-profile", default="Unknown")
    parser.add_argument("--next-model-id", default=None)
    parser.add_argument("--next-identity-verified", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--next-thinking", default="UNKNOWN")
    parser.add_argument("--next-goal", default="Continue the next approved stage")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.last_identity_verified or args.next_identity_verified:
        raise SystemExit("identity_verified cannot be set by command-line flags; trusted provider/runtime evidence is required")
    if not TASK_RE.fullmatch(args.task_id):
        raise SystemExit("task_id must match TASK-YYYYMMDD-TOPIC")
    project_root = Path(args.project_root).resolve()

    repos: dict[str, Any] = {}
    repo_diffs: dict[str, str] = {}
    skipped_paths: list[str] = []

    primary, primary_diff, primary_skipped = collect_repo_snapshot(project_root, "primary", "primary")
    repos["primary"] = primary
    repo_diffs["primary"] = primary_diff
    skipped_paths.extend([f"primary/{entry}" for entry in primary_skipped])

    for item in args.repo:
        if "=" not in item:
            raise SystemExit(f"--repo must be name=/path, got: {item}")
        name, raw_path = item.split("=", 1)
        if not re.fullmatch(r"[A-Za-z0-9._-]+", name):
            raise SystemExit(f"Invalid repository alias: {name}")
        snapshot, diff_text, skipped = collect_repo_snapshot(Path(raw_path).resolve(), name, name)
        repos[name] = snapshot
        repo_diffs[name] = diff_text
        skipped_paths.extend([f"{name}/{entry}" for entry in skipped])

    total_diff_size = sum(len(value.encode("utf-8")) for value in repo_diffs.values())
    if total_diff_size > MAX_TOTAL_DIFF_BYTES:
        raise SystemExit(
            f"Combined Diff exceeds {MAX_TOTAL_DIFF_BYTES} bytes; split the handoff or provide reviewed external artifacts."
        )

    handoffs_dir = project_root / "handoffs"
    with exclusive_file_lock(handoffs_dir / f".{args.task_id}.build.lock"):
        task_dir = handoffs_dir / args.task_id
        artifacts_dir = task_dir / "artifacts"
        decisions_dir = task_dir / "decisions"
        reviews_dir = task_dir / "reviews"
        diffs_dir = task_dir / "diffs"
        for directory in (artifacts_dir, decisions_dir, reviews_dir, diffs_dir):
            directory.mkdir(parents=True, exist_ok=True)
    
        now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
        diff_files: dict[str, str] = {}
        diff_writes: list[tuple[Path, str]] = []
        for name, diff_text in repo_diffs.items():
            safe_name = re.sub(r"[^A-Za-z0-9._-]+", "-", name)
            digest = sha256_text(diff_text)
            patch_name = f"{safe_name}-{digest[:12]}.patch"
            relative_diff_path = f"handoffs/{args.task_id}/diffs/{patch_name}"
            diff_writes.append((diffs_dir / patch_name, diff_text))
            diff_files[name] = relative_diff_path
            repos[name]["diff_path"] = relative_diff_path
    
        validation_status = args.test_status
        validation_checks: list[dict[str, Any]] = []
        test_excerpt = "(not run)"
        test_log_display = None
        if args.test_log:
            log_path = Path(args.test_log)
            if log_path.exists() and log_path.is_file():
                lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
                test_excerpt = redact_sensitive_text(redact_log("\n".join(lines[-100:])))
                remaining_findings = scan_text(test_excerpt)
                if remaining_findings:
                    raise SystemExit("BLOCKED: test log contains sensitive content after redaction; " + summarize_findings(remaining_findings))
                test_log_display = display_path(log_path, project_root)
                if validation_status == "not_run":
                    validation_status = "partial"
                validation_checks.append({
                    "command": args.test_command or "(command not recorded)",
                    "status": validation_status,
                    "exit_code": args.test_exit_code,
                    "environment": args.test_environment,
                    "executed_at": now,
                    "evidence_path": test_log_display,
                })
        elif args.test_command or args.test_exit_code is not None:
            validation_checks.append({
                "command": args.test_command or "(command not recorded)",
                "status": validation_status,
                "exit_code": args.test_exit_code,
                "environment": args.test_environment,
                "executed_at": now if validation_status != "not_run" else None,
                "evidence_path": None,
            })
    
        state = {
            "schema_version": "1.1.0",
            "task_id": args.task_id,
            "title": args.title or args.task_id,
            "project": {
                "id": args.project_id or project_root.name,
                "name": args.project_name or project_root.name,
            },
            "vertical_domain": args.vertical_domain,
            "mode": args.mode,
            "risk_level": args.risk_level,
            "stage": args.stage,
            "task_status": args.task_status,
            "gate_status": args.gate_status,
            "working_branch": primary["branch"],
            "repos": repos,
            "artifacts": {
                "plan_doc_path": args.plan_doc,
                "task_doc_path": args.task_doc,
                "frozen_decisions_path": args.frozen_doc,
                "evidence_bundle_path": f"handoffs/{args.task_id}/evidence-bundle.md",
                "diff_path": f"handoffs/{args.task_id}/diffs/",
                "test_report_path": test_log_display,
                "next_prompt_path": f"handoffs/{args.task_id}/next-prompt.md",
            },
            "frozen_decisions": args.decision,
            "last_hop": {
                "client": args.last_client,
                "provider": args.last_provider,
                "model_profile": args.last_model_profile,
                "requested_model_id": args.last_model_id,
                "runtime_model_id": None,
                "identity_verified": False,
                "identity_status": "UNKNOWN",
                "identity_source": None,
                "identity_evidence_sha256": None,
                "thinking": args.last_thinking,
                "summary": args.summary,
            },
            "next_hop": {
                "client": args.next_client,
                "provider": args.next_provider,
                "model_profile": args.next_model_profile,
                "requested_model_id": args.next_model_id,
                "runtime_model_id": None,
                "identity_verified": False,
                "identity_status": "UNKNOWN",
                "identity_source": None,
                "identity_evidence_sha256": None,
                "thinking": args.next_thinking,
                "goal": args.next_goal,
            },
            "writer_lease": {
                "status": "free",
                "client": None,
                "model_profile": None,
                "runtime_model_id": None,
                "scope": [],
                "acquired_at": None,
                "expires_at": None,
            },
            "review_policy": {
                "required_independent_review": True,
                "reviewer_read_only": True,
                "author_models": [],
                "excluded_reviewers": [],
            },
            "authorization": {
                "authorized_actions": [],
                "denied_actions": [],
                "authorized_by": None,
                "authorized_at": None,
            },
            "validation": {
                "status": validation_status,
                "checks": validation_checks,
            },
            "retry_control": {
                "retry_count": 0,
                "max_retries": 3,
                "last_error_signature": None,
                "model_escalation_level": 0,
            },
            "handoff": {
                "protocol_version": "1.1.0",
                "state_revision": 1,
                "baseline_policy": "ignore_handoff_metadata_only",
                "previous_state_sha": None,
                "captured_at": now,
            },
            "updated_at": now,
        }
    
        state_path = task_dir / "state.json"
        if state_path.is_file():
            existing_state, _ = read_state_with_sha(state_path)
            mismatches = frozen_snapshot_mismatches(existing_state, repos)
            if mismatches:
                raise SystemExit(
                    "BLOCKED: current repository snapshot differs from this task's frozen baseline: "
                    + ", ".join(mismatches)
                    + ". Preserve this task and create a new task or use an explicitly reviewed baseline-refresh operation."
                )
            print("[SAFE] Existing task baseline matches; state, Diff, evidence and next-prompt are preserved.")
            return
    
        repo_lines = [
            "| 仓库 | 角色 | URL | 分支 | 基线 SHA | 观察 HEAD | 工作区 | Diff 文件 | Diff SHA-256 |",
            "|---|---|---|---|---|---|---|---|---|",
        ]
        for name, item in repos.items():
            dirty = "dirty" if item["dirty"] else "clean"
            repo_lines.append(
                f"| {name} | {item['role']} | {item['url']} | {item['branch']} | "
                f"{item['sha']} | {item['observed_head_sha']} | {dirty} | "
                f"{item['diff_path']} | {item['diff_sha256']} |"
            )
    
        changed_lines = []
        for name, item in repos.items():
            for path in item["changed_paths"]:
                changed_lines.append(f"- {name}: {path}")
        if not changed_lines:
            changed_lines = ["- (no changed files detected)"]
    
        evidence = f"""# Evidence Bundle: {args.task_id}
    
    生成时间：{now}
    阶段：{args.stage}；模式：{args.mode}；风险：{args.risk_level}
    
    ## 仓库快照与 Diff
    
    {chr(10).join(repo_lines)}
    
    ## 变更文件
    
    {chr(10).join(changed_lines)}
    
    ## 确定性校验
    
    - 状态：{validation_status}
    - 命令：{args.test_command or '(not recorded)'}
    - 环境：{args.test_environment or '(not recorded)'}
    - 退出码：{args.test_exit_code if args.test_exit_code is not None else '(not recorded)'}
    - 日志路径：{test_log_display or '(not recorded)'}
    - 日志摘要：
    
    ~~~text
    {test_excerpt}
    ~~~
    
    ## 未包含文件
    
    {chr(10).join('- ' + p for p in skipped_paths) if skipped_paths else '- (none)'}
    
    注意：Diff 按仓库分别写入 diffs/<repo>-<sha256>.patch，不能跨仓库直接合并应用。未执行的测试、构建、联调和验收不构成通过证据。生成后仍须人工检查 Diff 是否包含密钥、隐私数据或不属于任务范围的文件。
    """
        for patch_path, patch_content in diff_writes:
            atomic_write_text(patch_path, patch_content)
    
        atomic_write_text(task_dir / "evidence-bundle.md", evidence)
    
        prompt = f"""# 下一棒接力卡：{args.task_id}
    
    目标客户端：{args.next_client}
    模型 Profile：{args.next_model_profile}；请求模型 ID：{args.next_model_id or 'UNKNOWN'}；实际运行模型 ID：UNKNOWN
    思考档位：{args.next_thinking}；模式/风险：{args.mode} / {args.risk_level}
    唯一目标：{args.next_goal}
    
    按顺序读取 handoffs/ACTIVE_TASK.json、handoffs/{args.task_id}/state.json、evidence-bundle.md 和 diffs/<repo>-<sha256>.patch，再读取 state 指向的 Specs、冻结裁定和项目 Adapter。
    
    接手前核对 task_id、仓库 URL、分支、完整 SHA、当前 HEAD、工作区状态、模型身份、工具权限和 writer_lease。除 handoffs/** 元数据外出现任何基线变化，先暂停并重新评估。
    
    模型 Profile、请求模型 ID 和模型列表均不能证明本次实际运行身份。没有可信 CLI/Provider 证据时保持 UNKNOWN；需要独立评审时不得签署独立 PASS。
    
    只完成 next_hop.goal，不扩大文件范围，不改变冻结裁定，不执行未授权的数据库、生产、资金、交易、部署或 CI/CD 操作。Reviewer 对被审产物只读；证据不足时标记 blocked / not_run。
    
    完成后更新 artifacts/ 或 reviews/；如需修改 state.json，必须通过 scripts/update_handoff_state.py 提交 expected revision 与 SHA；记录真实 Diff、命令、退出码和未验证项。Writer Lease 由专用租约操作管理，不得直接覆盖 state 字段。
    """
        atomic_write_text(task_dir / "next-prompt.md", prompt)
    
        created = initialize_state_if_absent(project_root, args.task_id, state)
        if not created:
            raise SystemExit(
                "BLOCKED: task state was concurrently created outside the handoff builder lock; "
                "no evidence refresh was attempted."
            )
    
        print(f"[OK] Handoff artifacts written: {task_dir}")
        if created:
            print("[OK] Initial state created atomically; ACTIVE_TASK was set only if previously empty.")
        else:
            print("[SAFE] Existing state.json and ACTIVE_TASK.json preserved; this run refreshed evidence only.")
        print("[NOTE] State changes require scripts/update_handoff_state.py with revision + SHA compare-and-swap.")
        print("[NOTE] No tests, builds, services, database operations, CI/CD, or deployments are executed by this script.")
    
    
if __name__ == "__main__":
    main()
