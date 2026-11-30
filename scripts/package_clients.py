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


def package_chatgpt_vertical(domain: Path, output: Path) -> None:
    manifest_path = CHATGPT / "plugin.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["name"] = f"ai-{domain.name}-domain"
    manifest["description"] = (
        f"{domain.name} vertical Skills for AI Software Workbench; "
        "requires the generic workbench core plugin."
    )
    with ZipFile(output, "w", ZIP_DEFLATED) as archive:
        archive.writestr("plugin.json", json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
        for path in sorted(CHATGPT.rglob("*")):
            if path.is_file() and path.name != "plugin.json":
                archive.write(path, path.relative_to(CHATGPT).as_posix())
        add_tree(archive, domain / "skills", "skills/")


def main() -> int:
    subprocess.run([sys.executable, str(ROOT / "scripts/validate_skills.py")], check=True)
    DIST.mkdir(exist_ok=True)

    # ChatGPT generic bundle: keep the base plugin lean; domain plugins remain optional.
    chatgpt_zip = DIST / "ai-software-workbench-chatgpt.zip"
    with ZipFile(chatgpt_zip, "w", ZIP_DEFLATED) as archive:
        add_tree(archive, CHATGPT)
        add_tree(archive, CORE, "skills/")

    chatgpt_vertical_dir = DIST / "chatgpt" / "verticals"
    for domain in sorted(VERTICALS.iterdir()):
        if not domain.is_dir() or not (domain / "DOMAIN.md").is_file():
            continue
        if not list((domain / "skills").glob("*/SKILL.md")) if (domain / "skills").is_dir() else True:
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

    # Portable vertical domain bundle for compatible clients.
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
    codex_zip = codex_dir / "ai-software-workbench-codex.zip"
    with ZipFile(codex_zip, "w", ZIP_DEFLATED) as archive:
        archive.write(ROOT / "AGENTS.md", "AGENTS.md")
        add_tree(archive, ROOT / ".codex/agents", ".codex/agents/")
        for entry in sorted(CORE.glob("*/SKILL.md")):
            add_skill(archive, entry.parent, ".agents/skills/")

    for domain in sorted(VERTICALS.iterdir()):
        skill_root = domain / "skills"
        if not skill_root.is_dir():
            continue
        target = codex_dir / "verticals" / f"{domain.name}.zip"
        target.parent.mkdir(parents=True, exist_ok=True)
        with ZipFile(target, "w", ZIP_DEFLATED) as archive:
            archive.write(domain / "DOMAIN.md", "DOMAIN.md")
            archive.write(domain / "adapter.yaml", "adapter.yaml")
            for name in ("references", "templates", "scripts", "roles"):
                add_tree(archive, domain / name, f"{name}/")
            for entry in sorted(skill_root.glob("*/SKILL.md")):
                add_skill(archive, entry.parent, ".agents/skills/")

    core_count = len(list(CORE.glob("*/SKILL.md")))
    vertical_count = sum(len(list((d / "skills").glob("*/SKILL.md"))) for d in VERTICALS.iterdir() if (d / "skills").is_dir())
    print(f"Packaged {core_count} core Skills and {vertical_count} vertical Skills.")
    print("Created ChatGPT core/domain plugins, Claude single-Skill archives, vertical bundles and Codex workspace package.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
