"""Generate concise <=1-screen human delivery & review brief per PRD FR-08."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from runtime.config import write


def brief(task: Path, plan: dict[str, Any], state: dict[str, Any]) -> str:
    decisions_path = task / "auto-decisions.md"
    decisions = (
        decisions_path.read_text(encoding="utf-8") if decisions_path.exists() else ""
    )
    questions = [
        line[12:].strip()
        for line in decisions.splitlines()
        if line.startswith("- question: ")
    ]
    choices = [
        line[10:].strip()
        for line in decisions.splitlines()
        if line.startswith("- choice: ")
    ]
    decision_items = [
        f"{q} → **{c}**" for q, c in zip(questions, choices) if c != "AUTO_APPROVED"
    ] or ([f"方案签发 → **{choices[-1]}**"] if choices else [])

    checks = state.get("checks", [])
    passed = state["auto_status"] == "COMPLETED"
    result = (
        state.get("outcome", plan["goal"]) if passed else state.get("failure", "未完成")
    )
    gate_summary = (
        "；".join(f"{g['repo']} `{' '.join(g['argv'])}` → exit {g['exit_code']}" for g in checks)[:320]
        or "未执行"
    )
    heads_summary = "，".join(
        f"{alias}@{sha[:12]}" for alias, sha in sorted(state.get("heads", {}).items())
    ) or "未提交"

    report = (
        f"# 交付与审阅简报 · {plan['task_id']} ({state['auto_status']})\n\n"
        f"> **置顶 AI 自主拍板摘要**：{'；'.join(decision_items[-3:])[:220] or '本轮无额外歧义拍板'}（完整记录见 `auto-decisions.md`）\n\n"
        f"## 1. 实现了什么\n"
        f"- {result[:280]}\n"
        f"- 分支：`{plan['working_branch']}`（交付提交：{heads_summary}；隔离工作树：`worktrees/`）\n\n"
        f"## 2. 验证与盲审结论\n"
        f"- 确定性门禁：{gate_summary}\n"
        f"- 独立代码盲审：共 {state.get('reviews', 0)} 轮，最终裁决 **{state.get('verdict', '未执行')}**（详见 `evidence-bundle.md`）\n\n"
        f"## 3. AI 自主拍板清单\n"
        + (
            "\n".join(f"- {item}" for item in decision_items[-5:])
            if decision_items
            else "- 暂无 AI 替你拍板的争议项"
        )
        + "\n\n## 4. 下一步操作提示\n"
        + (
            f"- **满意合并**：审阅分支 `{plan['working_branch']}` 后人工合并至主分支（严禁自动合并 `main`）。\n"
            f"- **增量改进**：复制执行 `/refine {plan['task_id']} \"在此填写修改或推翻某条拍板的意见\"`\n"
            if passed
            else "- **故障排查**：请查看 `next-prompt.md` 与 `state.json` 中的阻断节点及报错诊断。\n"
        )
    )
    write(task / "delivery-brief.md", report)
    return report
