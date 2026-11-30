#!/usr/bin/env python3
"""Validate common and vertical Agent Skills using Python standard library only."""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CORE_DIR = ROOT / "skills"
VERTICALS_DIR = ROOT / "verticals"
NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
FIELD_RE = re.compile(r"^([A-Za-z0-9_-]+):\s*(.*)$")


def parse_front_matter(text: str) -> dict[str, str]:
    if not text.startswith("---\n"):
        raise ValueError("missing YAML front matter")
    end = text.find("\n---", 4)
    if end < 0:
        raise ValueError("front matter is not closed")
    result: dict[str, str] = {}
    for line in text[4:end].splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        match = FIELD_RE.match(line)
        if match:
            key, value = match.groups()
            result[key] = value.strip().strip('"').strip("'")
    return result


def main() -> int:
    errors: list[str] = []
    seen: dict[str, Path] = {}
    core_files = sorted(CORE_DIR.glob("*/SKILL.md"))
    skill_files = list(core_files)

    for domain in sorted(VERTICALS_DIR.iterdir()) if VERTICALS_DIR.exists() else []:
        if not domain.is_dir():
            continue
        if not (domain / "DOMAIN.md").is_file():
            errors.append(f"{domain.relative_to(ROOT)}: missing DOMAIN.md")
        if not (domain / "adapter.yaml").is_file():
            errors.append(f"{domain.relative_to(ROOT)}: missing adapter.yaml")
        skill_files.extend(sorted((domain / "skills").glob("*/SKILL.md")))

    if not skill_files:
        errors.append("no Skill files found")

    for skill_file in skill_files:
        folder = skill_file.parent.name
        relative = skill_file.relative_to(ROOT)
        try:
            metadata = parse_front_matter(skill_file.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, ValueError) as exc:
            errors.append(f"{relative}: {exc}")
            continue
        name = metadata.get("name", "")
        description = metadata.get("description", "")
        if not NAME_RE.fullmatch(folder):
            errors.append(f"{relative}: invalid folder name '{folder}'")
        if not name:
            errors.append(f"{relative}: missing name")
        elif name != folder:
            errors.append(f"{relative}: name '{name}' != folder '{folder}'")
        if not description:
            errors.append(f"{relative}: missing description")
        if name in seen:
            errors.append(f"duplicate Skill ID '{name}': {seen[name]} and {relative}")
        elif name:
            seen[name] = relative

    if errors:
        print("Skill validation failed:")
        for error in errors:
            print(f"- {error}")
        return 1

    core_count = len(core_files)
    vertical_count = len(skill_files) - core_count
    print(f"Skill validation passed: {core_count} core Skills + {vertical_count} vertical Skills")
    return 0


if __name__ == "__main__":
    sys.exit(main())
