"""Frozen Track B configuration and routing primitives. Stateless for LangGraph reuse."""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path, PurePosixPath
from typing import Any

ROOT = Path(__file__).resolve().parents[1]


def _parse_scalar(raw: str) -> Any:
    text = raw.strip()
    if not text or text in ("null", "~"):
        return None
    if text == "true":
        return True
    if text == "false":
        return False
    if (text.startswith("[") and text.endswith("]")) or (
        text.startswith("{") and text.endswith("}")
    ):
        return json.loads(text)
    if (text.startswith('"') and text.endswith('"')) or (
        text.startswith("'") and text.endswith("'")
    ):
        return text[1:-1]
    if re.fullmatch(r"-?\d+", text):
        return int(text)
    if re.fullmatch(r"-?\d+\.\d+", text):
        return float(text)
    return text


def _strip_yaml_comment(line: str) -> str:
    in_single = False
    in_double = False
    escaped = False
    for idx, ch in enumerate(line):
        if escaped:
            escaped = False
            continue
        if ch == "\\" and in_double:
            escaped = True
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif ch == "#" and not in_single and not in_double:
            return line[:idx]
    return line


def load_structured(path: Path) -> dict[str, Any]:
    """Load YAML or JSON configuration without requiring non-stdlib dependencies."""
    raw = path.read_text(encoding="utf-8")
    stripped = raw.lstrip()
    if stripped.startswith("{"):
        return json.loads(raw)
    try:
        import yaml  # type: ignore

        loaded = yaml.safe_load(raw)
        if isinstance(loaded, dict):
            return loaded
    except ImportError:
        pass
    result: dict[str, Any] = {}
    current_key: str | None = None
    for lineno, orig in enumerate(raw.splitlines(), 1):
        clean = _strip_yaml_comment(orig).rstrip()
        if not clean.strip():
            continue
        if clean.lstrip().startswith("- ") and current_key is not None:
            item = _parse_scalar(clean.lstrip()[2:])
            result.setdefault(current_key, []).append(item)
            continue
        if ":" not in clean:
            raise ValueError(f"invalid YAML line {lineno} in {path}: {orig}")
        key, val = clean.split(":", 1)
        key = key.strip().strip('"').strip("'")
        if not val.strip():
            current_key = key
            result[key] = []
        else:
            current_key = None
            result[key] = _parse_scalar(val)
    return result


POLICY = load_structured(ROOT / "runtime/auto/policy.yaml")
ROLES = load_structured(ROOT / "runtime/roles.yaml")
TASK = re.compile(r"TASK-\d{8}-[A-Z0-9]+(?:-[A-Z0-9]+)*")
SECRET = re.compile(
    r"-----BEGIN (?:[A-Z]+ )*PRIVATE KEY-----"
    r"|(?:gh[pousr]_|github_pat_|sk-(?:proj-|live-|test-)?|xox[baprs]-|AKIA)[\w-]{16,}"
    r"|(?i:Bearer)\s+[A-Za-z\d._~+/-]{24,}"
    r"|(?:postgres(?:ql)?|mysql|mariadb|mongodb(?:\+srv)?|redis)://[^/\s:@]+:[^/\s@]+@"
)
PROTECTED = {
    ".git",
    ".github",
    ".codex",
    ".claude",
    ".gemini",
    ".agents",
    "handoffs",
    ".ssh",
    ".aws",
    "node_modules",
    "target",
    ".venv",
    "auto-track.config.json",
    "agents.md",
    ".netrc",
    ".npmrc",
    ".pypirc",
    "credentials",
    ".gitmodules",
    ".gitattributes",
}


class Blocked(ValueError):
    pass


def require(condition: Any, reason: str) -> None:
    if not condition:
        raise Blocked(reason)


def digest(data: str | bytes) -> str:
    if isinstance(data, str):
        data = data.encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def write(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not isinstance(data, str):
        data = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    with tempfile.NamedTemporaryFile(
        "w", encoding="utf-8", dir=path.parent, delete=False
    ) as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name, path)


def git(repo: Path | str, *args: str) -> str:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(
        GIT_TERMINAL_PROMPT="0", GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull
    )
    proc = subprocess.run(
        [
            "git",
            "-c",
            "core.hooksPath=" + os.devnull,
            "-c",
            "core.fsmonitor=false",
            "-c",
            "core.quotePath=false",
            *args,
        ],
        cwd=repo,
        capture_output=True,
        env=env,
        timeout=90,
    )
    require(
        proc.returncode == 0,
        "git " + args[0] + ": " + proc.stderr.decode(errors="replace")[-600:],
    )
    return proc.stdout.decode("utf-8")


def safe_name(name: str) -> str:
    require(
        isinstance(name, str) and re.fullmatch(r"[A-Za-z0-9_-]+", name),
        "invalid repo alias",
    )
    return name


def relative(name: str) -> str:
    require(isinstance(name, str), "file name must be text")
    p = PurePosixPath(name)
    require(
        name == p.as_posix()
        and not p.is_absolute()
        and p.parts
        and ".." not in p.parts
        and not any(c in name for c in "\\:*?[]\x00\r\n")
        and not name.startswith("-"),
        "unsafe repository path",
    )
    require(
        not any(
            s.casefold() in PROTECTED
            or s.lower().startswith(".env")
            or s.lower().endswith((".pem", ".key", ".p12", ".pfx"))
            for s in p.parts
        ),
        "protected path: " + name,
    )
    require(
        all(
            s.rstrip(" .") == s
            and not re.fullmatch(
                r"(con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\..*)?", s, re.I
            )
            for s in p.parts
        ),
        "unsupported cross-platform path",
    )
    return name


def file_at(tree: Path, name: str) -> Path:
    dest = tree / relative(name)
    require(
        dest.resolve() == dest and (not dest.exists() or dest.is_file()),
        "symlink or non-file: " + name,
    )
    return dest


def clean_text(value: str) -> str:
    require(
        not SECRET.search(value) and "\x00" not in value,
        "sensitive or binary content in model input",
    )
    return value


def design_route(risk: str) -> tuple[str, str]:
    """Risk-tiered design effort aligned with multi-model cost governance."""
    return ("Astra", "high") if risk == "L3" else ("Astra", "medium")


def design_review_route(risk: str) -> tuple[str, str]:
    """L1 uses Neon Medium heterogeneous review; L2/L3 use Carbon High flagship review."""
    if risk == "L1":
        return "Neon", "medium"
    return "Carbon", "high"


def route(risk: str, attempt: int) -> tuple[str, str]:
    """Escalation ladder for AGY implementation rounds."""
    if attempt >= 2:
        return "Carbon", "high"
    if attempt == 1 or risk == "L3":
        return "Neon", "high"
    return ("Hydrogen", "medium") if risk == "L1" else ("Orchestrator", "high")


def code_review_effort(risk: str, review_round: int = 0) -> str:
    """L1/L2 first-pass review uses Medium; retries use High; L3 uses Extra High."""
    if risk == "L3":
        return "xhigh"
    if review_round >= 1:
        return "high"
    return "medium"


def is_high_cost_call(event: dict[str, Any], routes: dict[str, str]) -> bool:
    """Measure PRD NFR-03 high-cost tier share: Carbon High+ or Codex Astra High+."""
    effort = (event.get("thinking") or event.get("requested_thinking") or "").lower()
    high_tiers = {"high", "xhigh", "max"}
    if event.get("engine") == "codex":
        return effort in high_tiers
    carbon_slug = routes.get("Carbon")
    model = event.get("runtime_model_id") or event.get("requested_model") or ""
    is_carbon = bool(
        (carbon_slug and model == carbon_slug) or "carbon" in str(model).lower()
    )
    return is_carbon and effort in high_tiers


def graph(risk: str, files: dict[str, list[str]], gates: dict[str, list[list[str]]]) -> list[dict[str, Any]]:
    steps: list[dict[str, Any]] = []
    for stage, spec in ROLES.items():
        role, engine, profile, effort, reviewer = spec
        if stage == "DESIGN":
            profile, effort = design_route(risk)
        elif stage == "DESIGN_REVIEW":
            profile, effort = design_review_route(risk)
        elif stage == "IMPLEMENT":
            profile, effort = route(risk, 0)
        elif stage == "CODE_BLIND_REVIEW":
            effort = code_review_effort(risk, 0)
        steps.append(
            dict(
                id=stage,
                depends_on=[steps[-1]["id"]] if steps else [],
                role=role,
                engine=engine,
                model_profile=profile,
                thinking=effort,
                reviewer_role=reviewer,
                file_whitelist=files if stage == "IMPLEMENT" else {},
                gate_commands=gates if stage == "DETERMINISTIC_GATE" else {},
            )
        )
    return steps
