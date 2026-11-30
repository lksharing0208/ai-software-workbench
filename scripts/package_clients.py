"""Package common Skills and optional vertical domain bundles for supported clients."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
CORE = ROOT / "skills"
VERTICALS = ROOT / "verticals"
DIST = ROOT / "dist"
CHATGPT = ROOT / "clients/chatgpt"

DISPLAY_NAMES = {
    "finance": "AI 金融投资",
    "zhida": "AI 职达",
    "legal": "法律",
    "writing": "写作",
    "short-drama": "短剧",
}

DOMAIN_SKILL_REFERENCES = {
    "finance": {
        "finance-data-validation": ("finance-data-contract.md",),
        "finance-production-readiness": ("production-review-checklist.md",),
    }
}


def add_tree(archive: ZipFile, source: Path, prefix: str = "") -> None:
    if not source.exists():
        return
    for path in sorted(source.rglob("*")):
        if path.is_file() and "__pycache__" not in path.parts:
            relative = path.relative_to(source).as_posix()
            archive.write(path, f"{prefix}{relative}")


def add_skill(archive: ZipFile, skill_dir: Path, prefix: str = "") -> None:
    for path in sorted(skill_dir.rglob("*")):
        if path.is_file() and "__pycache__" not in path.parts:
            relative = path.relative_to(skill_dir.parent).as_posix()
            archive.write(path, f"{prefix}{relative}")


def add_domain_skill_references(
    archive: ZipFile, domain: Path, skill_dir: Path, prefix: str = ""
) -> None:
    references = DOMAIN_SKILL_REFERENCES.get(domain.name, {}).get(skill_dir.name, ())
    for reference in references:
        source = domain / "references" / reference
        if source.is_file():
            archive.write(source, f"{prefix}{skill_dir.name}/references/{reference}")


def package_chatgpt_vertical(domain: Path, output: Path) -> None:
    display_name = DISPLAY_NAMES.get(domain.name, domain.name)
    manifest = json.loads((CHATGPT / "plugin.json").read_text(encoding="utf-8"))
    manifest["name"] = f"ai-{domain.name}-domain"
    manifest["description"] = (
        f"{display_name} vertical Skills for AI Software Workbench; "
        "requires the generic workbench core plugin."
    )
    extension = manifest.setdefault("extensions", {}).setdefault("com.openai", {})
    interface = extension.setdefault("interface", {})
    interface["displayName"] = f"{display_name}领域助手"
    interface["shortDescription"] = f"{display_name}领域专业 Skills"
    interface["longDescription"] = (
        f"提供{display_name}领域规则、专业分析和审查能力；"
        "通用需求、架构、实现、代码审查、测试和交付由 AI Software Workbench 核心插件负责。"
    )
    interface["defaultPrompt"] = [
        f"作为{display_name}领域助手，先读取 DOMAIN.md 和 Adapter，再按需调用领域 Skills。",
        "遵循通用 AI Software Workbench 研发流程，不复制通用阶段；基于真实项目材料和领域证据输出。",
        "缺少事实、权限或专业人工确认时暂停，不得声称已完成未执行的操作。"
    ]
    agent_yaml = f'''interface:
  display_name: "{display_name}领域助手"
  short_description: "{display_name}领域专业 Skills"
  default_prompt: "读取 DOMAIN.md 和 Adapter，按需加载领域 Skills，并遵循 AI Software Workbench 通用研发流程。"

policy:
  allow_implicit_invocation: true
'''
    with ZipFile(output, "w", ZIP_DEFLATED) as archive:
        archive.writestr("plugin.json", json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
        archive.writestr("agents/openai.yaml", agent_yaml)
        for path in sorted(CHATGPT.rglob("*")):
            if path.is_file() and path.name not in {"plugin.json"} and path.relative_to(CHATGPT).as_posix() != "agents/openai.yaml":
                archive.write(path, path.relative_to(CHATGPT).as_posix())
        archive.write(domain / "DOMAIN.md", "DOMAIN.md")
        archive.write(domain / "adapter.yaml", "adapter.yaml")
        for name in ("references", "templates", "scripts"):
            add_tree(archive, domain / name, f"{name}/")
        add_tree(archive, domain / "skills", "skills/")


def main() -> int:
    subprocess.run([sys.executable, str(ROOT / "scripts/validate_skills.py")], check=True)
    DIST.mkdir(exist_ok=True)

    # ChatGPT generic bundle: keep the base plugin lean; domain plugins remain optional.
    with ZipFile(DIST / "ai-software-workbench-chatgpt.zip", "w", ZIP_DEFLATED) as archive:
        add_tree(archive, CHATGPT)
        add_tree(archive, CORE, "skills/")

    chatgpt_vertical_dir = DIST / "chatgpt" / "verticals"
    for domain in sorted(VERTICALS.iterdir()):
        skill_root = domain / "skills"
        if not domain.is_dir() or not (domain / "DOMAIN.md").is_file():
            continue
        if not skill_root.is_dir() or not list(skill_root.glob("*/SKILL.md")):
            continue
        chatgpt_vertical_dir.mkdir(parents=True, exist_ok=True)
        package_chatgpt_vertical(domain, chatgpt_vertical_dir / f"{domain.name}.zip")

    # Claude-compatible single-Skill archives: exactly one top-level Skill directory.
    claude_dir = DIST / "claude"
    for entry in sorted(CORE.glob("*/SKILL.md")):
        target = claude_dir / "core" / f"{entry.parent.name}.zip"
        target.parent.mkdir(parents=True, exist_ok=True)
        with ZipFile(target, "w", ZIP_DEFLATED) as archive:
            add_skill(archive, entry.parent)
    for domain in sorted(VERTICALS.iterdir()):
        skill_root = domain / "skills"
        if not skill_root.is_dir():
            continue
        for entry in sorted(skill_root.glob("*/SKILL.md")):
            target = claude_dir / "verticals" / domain.name / f"{entry.parent.name}.zip"
            target.parent.mkdir(parents=True, exist_ok=True)
            with ZipFile(target, "w", ZIP_DEFLATED) as archive:
                add_skill(archive, entry.parent)
                add_domain_skill_references(archive, domain, entry.parent)

    # Portable vertical domain bundles for compatible clients.
    vertical_dist = DIST / "verticals"
    vertical_dist.mkdir(exist_ok=True)
    for domain in sorted(VERTICALS.iterdir()):
        if not domain.is_dir() or not (domain / "DOMAIN.md").is_file():
            continue
        target = vertical_dist / f"{domain.name}.zip"
        with ZipFile(target, "w", ZIP_DEFLATED) as archive:
            add_tree(archive, domain, f"{domain.name}/")

    # Codex workspace package: native repository Skill discovery path.
    codex_dir = DIST / "codex"
    codex_dir.mkdir(exist_ok=True)
    with ZipFile(codex_dir / "ai-software-workbench-codex.zip", "w", ZIP_DEFLATED) as archive:
        archive.write(ROOT / "AGENTS.md", "AGENTS.md")
        add_tree(archive, ROOT / ".codex/agents", ".codex/agents/")
        for entry in sorted(CORE.glob("*/SKILL.md")):
            add_skill(archive, entry.parent, ".agents/skills/")

    for domain in sorted(VERTICALS.iterdir()):
        skill_root = domain / "skills"
        if not skill_root.is_dir() or not list(skill_root.glob("*/SKILL.md")):
            continue
        target = codex_dir / "verticals" / f"{domain.name}.zip"
        target.parent.mkdir(parents=True, exist_ok=True)
        with ZipFile(target, "w", ZIP_DEFLATED) as archive:
            archive.write(domain / "DOMAIN.md", "DOMAIN.md")
            archive.write(domain / "adapter.yaml", "adapter.yaml")
            for name in ("references", "templates", "scripts"):
                add_tree(archive, domain / name, f"{name}/")
            for entry in sorted(skill_root.glob("*/SKILL.md")):
                add_skill(archive, entry.parent, ".agents/skills/")
                add_domain_skill_references(
                    archive, domain, entry.parent, ".agents/skills/"
                )

    core_count = len(list(CORE.glob("*/SKILL.md")))
    vertical_count = sum(
        len(list((domain / "skills").glob("*/SKILL.md")))
        for domain in VERTICALS.iterdir()
        if domain.is_dir() and (domain / "skills").is_dir()
    )
    print(f"Packaged {core_count} core Skills and {vertical_count} vertical Skills.")
    print("Created ChatGPT core/domain plugins, Claude single-Skill archives, vertical bundles and Codex workspace package.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
