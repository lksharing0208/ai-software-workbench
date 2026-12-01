#!/usr/bin/env python3
"""
统一网页端与客户端交接打包脚本（零外部依赖，Python 3.9+）。

功能：
1. 采集主仓及多个关联子仓的 Git 分支、最新 Commit SHA、工作区脏状态与 diff 统计；
2. 生成/更新唯一交接目录下的三件套：
   - handoffs/<TASK_ID>/state.json
   - handoffs/<TASK_ID>/evidence-bundle.md
   - handoffs/<TASK_ID>/next-prompt.md
3. 更新根目录唯一指针：handoffs/ACTIVE_TASK.json；
4. 支持 --migrate-legacy 将历史 review-handoffs/ 与 ai-agent/dev-skills/handoff-packs/ 无损归档至 handoffs/_archive/。
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import shutil
import subprocess
from pathlib import Path
from typing import Any


def run_git(repo_path: Path, args: list[str]) -> str:
    try:
        res = subprocess.run(
            ["git", *args],
            cwd=str(repo_path),
            capture_output=True,
            text=True,
            check=False,
        )
        return res.stdout.strip()
    except FileNotFoundError:
        return ""


def collect_repo_snapshot(repo_path: Path) -> dict[str, Any]:
    branch = run_git(repo_path, ["rev-parse", "--abbrev-ref", "HEAD"]) or "unknown"
    sha = run_git(repo_path, ["rev-parse", "HEAD"]) or "unknown"
    status = run_git(repo_path, ["status", "--porcelain"])
    diff_stat = run_git(repo_path, ["diff", "--stat", "HEAD"])
    if not diff_stat:
        diff_stat = run_git(repo_path, ["show", "--stat", "--oneline", "-n", "1"])
    return {
        "path": str(repo_path),
        "branch": branch,
        "sha": sha,
        "dirty": bool(status),
        "diff_stat": diff_stat or "(无变更)",
    }


def migrate_legacy_dirs(project_root: Path) -> list[str]:
    archive_root = project_root / "handoffs" / "_archive"
    moved: list[str] = []
    legacy_candidates = [
        ("review-handoffs", project_root / "review-handoffs"),
        ("handoff-packs", project_root / "ai-agent" / "dev-skills" / "handoff-packs"),
    ]
    for label, src in legacy_candidates:
        if src.exists() and any(src.iterdir()):
            archive_root.mkdir(parents=True, exist_ok=True)
            dst = archive_root / label
            if dst.exists():
                ts = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d%H%M%S")
                dst = archive_root / f"{label}_{ts}"
            shutil.move(str(src), str(dst))
            moved.append(f"{src} -> {dst}")
    return moved


def build_handoff(args: argparse.Namespace) -> None:
    project_root = Path(args.project_root).resolve()
    handoffs_dir = project_root / "handoffs"
    task_dir = handoffs_dir / args.task_id
    (task_dir / "reviews").mkdir(parents=True, exist_ok=True)

    now_iso = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")

    repos_meta: dict[str, Any] = {}
    diff_blocks: list[str] = []

    primary_snap = collect_repo_snapshot(project_root)
    repos_meta["primary"] = {
        "branch": primary_snap["branch"],
        "sha": primary_snap["sha"],
        "dirty": primary_snap["dirty"],
    }
    diff_blocks.append(f"### primary ({project_root.name})\n{primary_snap['diff_stat']}")

    for item in args.repo or []:
        if "=" not in item:
            raise ValueError(f"--repo 格式应为 name=/path/to/repo，收到: {item}")
        name, raw_path = item.split("=", 1)
        snap = collect_repo_snapshot(Path(raw_path).resolve())
        repos_meta[name] = {
            "branch": snap["branch"],
            "sha": snap["sha"],
            "dirty": snap["dirty"],
        }
        diff_blocks.append(f"### {name} ({Path(raw_path).name})\n{snap['diff_stat']}")

    test_output = "(未提供测试日志，请先运行确定性校验)"
    test_status = "未运行"
    if args.test_log:
        log_path = Path(args.test_log)
        if log_path.exists():
            lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
            tail = lines[-60:] if len(lines) > 60 else lines
            test_output = "\n".join(tail)
            test_status = args.test_status or "已附运行日志（截取尾部 60 行）"

    state: dict[str, Any] = {
        "schema_version": "1.0.0",
        "task_id": args.task_id,
        "title": args.title or args.task_id,
        "vertical_domain": args.vertical_domain,
        "mode": args.mode,
        "risk_level": args.risk_level,
        "stage": args.stage,
        "gate_status": args.gate_status,
        "working_branch": primary_snap["branch"],
        "repos": repos_meta,
        "artifacts": {
            "plan_doc_path": args.plan_doc,
            "frozen_decisions_path": args.frozen_doc,
            "evidence_bundle_path": f"handoffs/{args.task_id}/evidence-bundle.md",
            "test_report_path": args.test_log,
            "next_prompt_path": f"handoffs/{args.task_id}/next-prompt.md",
        },
        "frozen_decisions": args.decision or [],
        "retry_control": {
            "retry_count": args.retry_count,
            "max_retries": 3,
            "last_error_signature": args.error_sig,
            "model_escalation_level": 0,
        },
        "last_hop": {
            "client": args.last_client,
            "model": args.last_model,
            "thinking": args.last_thinking,
            "summary": args.summary or "",
        },
        "next_hop": {
            "client": args.next_client,
            "model": args.next_model,
            "thinking": args.next_thinking,
            "goal": args.next_goal or f"完成 {args.stage} 阶段审查/实施",
        },
        "updated_at": now_iso,
    }

    (task_dir / "state.json").write_text(
        json.dumps(state, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    repos_table_lines = ["| 仓库 | 分支 | Commit SHA | 工作区状态 |", "| :--- | :--- | :--- | :--- |"]
    for name, info in repos_meta.items():
        dirty_text = "有未提交改动" if info["dirty"] else "干净"
        repos_table_lines.append(f"| `{name}` | `{info['branch']}` | `{info['sha'][:12]}` | {dirty_text} |")

    evidence_md = f"""# 证据包（Evidence Bundle）：{args.task_id}

> **生成时间**：{now_iso}  
> **当前阶段**：{args.stage} ｜ **研发模式**：{args.mode} ｜ **风险等级**：{args.risk_level}  
> **上一棒执行**：{args.last_client} / {args.last_model}（{args.last_thinking}）

## 1. 仓库基线快照（Commit SHA）
{chr(10).join(repos_table_lines)}

## 2. 本轮变更摘要（`git diff --stat`）
```text
{chr(10).join(diff_blocks)}
```

## 3. 确定性校验与运行证据（0 Token 前置门禁）
* **校验状态**：{test_status}
* **测试/日志摘要**：
```text
{test_output}
```

## 4. 关键契约与文档指针（Pointer-First）
* **方案/需求文档**：`{args.plan_doc or '未指定'}`
* **人工冻结裁定**：`{args.frozen_doc or '未指定'}`
* **独立评审留档**：`handoffs/{args.task_id}/reviews/`
"""
    (task_dir / "evidence-bundle.md").write_text(evidence_md, encoding="utf-8")

    next_prompt_md = f"""# 下一棒接力卡（Next Hop Prompt）：{args.task_id}

> **目标客户端**：{args.next_client}  
> **推荐模型与思考等级**：{args.next_model}（{args.next_thinking}）  
> **研发模式 / 风险等级**：{args.mode} / {args.risk_level}  
> **本轮任务目标**：{state['next_hop']['goal']}

## 必读上下文（仅读以下指针，勿凭空猜测）
1. 状态锚点：`handoffs/{args.task_id}/state.json`
2. 证据包：`handoffs/{args.task_id}/evidence-bundle.md`
3. 核心契约文档：`{args.plan_doc or '见 state.json'}`
4. 已冻结人工裁定：`{args.frozen_doc or '见 state.json'}`

## 不可突破的硬约束
* 严格遵守已冻结的人工裁定，不得擅自推翻或放宽边界口径。
* 遵循独立评审铁律：如当前会话无法直接访问源码或服务，且证据包中缺少关键 Diff 或实测日志，**必须判定证据不足并退回补证，严禁放行**。
* 多仓联动一律以 `state.json` 中记录的各仓 Commit SHA 为准。

## 期望输出格式（便于直接落盘与接力）
1. **结论与门禁状态**：`approved` / `rejected` / `blocked`（一句话说明原因）。
2. **结构化交付正文 / 评审意见**：按 P0 / P1 / P2 列出具体文件与修改要求，或给出可直接落盘的 Markdown 正文。
3. **本轮新增冻结裁定（≤ 10 行）**：供写入 `state.json` 与人工裁定基线。
"""
    (task_dir / "next-prompt.md").write_text(next_prompt_md, encoding="utf-8")

    active_pointer = {
        "active_task_id": args.task_id,
        "state_path": f"handoffs/{args.task_id}/state.json",
        "evidence_bundle_path": f"handoffs/{args.task_id}/evidence-bundle.md",
        "next_prompt_path": f"handoffs/{args.task_id}/next-prompt.md",
        "mode": args.mode,
        "risk_level": args.risk_level,
        "stage": args.stage,
        "next_hop": state["next_hop"],
        "updated_at": now_iso,
    }
    (handoffs_dir / "ACTIVE_TASK.json").write_text(
        json.dumps(active_pointer, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"[OK] 已生成统一交接包: {task_dir}")
    print(f"[OK] 已刷新活跃指针: {handoffs_dir / 'ACTIVE_TASK.json'}")


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="生成统一 handoffs/ 交接包并支持旧目录归档")
    p.add_argument("--project-root", default=".", help="目标项目根目录")
    p.add_argument("--migrate-legacy", action="store_true", help="将旧 review-handoffs/ 与 handoff-packs/ 无损归档至 handoffs/_archive/")
    p.add_argument("--task-id", help="任务编号，例如 TASK-20261201-BACKTEST-TRADING-DESIGN")
    p.add_argument("--title", default="", help="任务标题")
    p.add_argument("--vertical-domain", default=None, help="垂直领域，如 finance")
    p.add_argument("--mode", default="HYBRID", choices=["HYBRID", "GPT_FULL", "GEMINI_FULL"])
    p.add_argument("--risk-level", default="L2", choices=["L1", "L2", "L3"])
    p.add_argument("--stage", default="code_review")
    p.add_argument("--gate-status", default="waiting_review")
    p.add_argument("--plan-doc", default=None, help="核心需求/设计文档相对路径")
    p.add_argument("--frozen-doc", default=None, help="人工冻结裁定文档相对路径")
    p.add_argument("--test-log", default=None, help="测试/校验日志文件路径")
    p.add_argument("--test-status", default=None, help="测试校验结论")
    p.add_argument("--repo", action="append", help="关联子仓，格式 name=/path/to/repo，可多次传入")
    p.add_argument("--decision", action="append", help="本轮冻结裁定条目，可多次传入")
    p.add_argument("--last-client", default="Codex")
    p.add_argument("--last-model", default="Astra")
    p.add_argument("--last-thinking", default="High")
    p.add_argument("--summary", default="")
    p.add_argument("--next-client", default="ChatGPT 网页")
    p.add_argument("--next-model", default="Sol")
    p.add_argument("--next-thinking", default="High")
    p.add_argument("--next-goal", default="")
    p.add_argument("--retry-count", type=int, default=0)
    p.add_argument("--error-sig", default=None)
    return p.parse_args()


def main() -> None:
    args = parse_args()
    project_root = Path(args.project_root).resolve()
    if args.migrate_legacy:
        moved = migrate_legacy_dirs(project_root)
        if moved:
            for m in moved:
                print(f"[ARCHIVED] {m}")
        else:
            print("[INFO] 未发现需要归档的旧交接目录。")
        if not args.task_id:
            return
    if not args.task_id:
        raise SystemExit("请提供 --task-id（或单独使用 --migrate-legacy 归档旧目录）。")
    build_handoff(args)


if __name__ == "__main__":
    main()
