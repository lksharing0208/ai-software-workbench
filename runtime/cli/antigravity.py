from __future__ import annotations

import json
import platform
import shutil
from pathlib import Path
from typing import Optional

from runtime.cli.base import CliCapabilities, extract_flags, read_cli_text, version_at_least
from runtime.security.sandbox import SandboxCapability, require_sandbox


class AntigravityAdapter:
    REQUIRED_FLAGS = ("--mode", "--model", "--effort", "--print", "--output-format", "--print-timeout", "--sandbox")
    REQUIRED_DENY_RULES = frozenset({
        "unsandboxed(*)",
        "read_url(*)",
        "execute_url(*)",
        "mcp(*)",
        "command(regex:git push.*)",
        "command(regex:git merge.*)",
        "command(regex:git reset --hard.*)",
        "command(regex:git clean.*)",
        "command(regex:gh pr merge.*)",
        "command(regex:gh workflow.*)",
        "command(regex:gh release.*)",
        "command(regex:mvn deploy.*)",
        "command(regex:gradle publish.*)",
        "command(regex:npm publish.*)",
        "command(regex:pnpm publish.*)",
        "command(regex:yarn publish.*)",
        "command(regex:kubectl.*)",
        "command(regex:helm.*)",
        "command(regex:terraform.*)",
        "command(regex:psql.*)",
        "command(regex:mysql.*)",
        "command(regex:curl.*)",
        "command(regex:wget.*)",
        "command(regex:rm -rf.*)",
        "command(regex:Remove-Item.*)",
        "command(regex:del /s.*)",
        "command(sudo)",
        "write_file(.git/)",
    })

    @staticmethod
    def default_settings_path() -> Path:
        return Path.home() / ".gemini" / "antigravity-cli" / "settings.json"

    def validate_permission_settings(self, settings_path: Optional[Path] = None) -> tuple[bool, tuple[str, ...]]:
        path = settings_path or self.default_settings_path()
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return False, ("settings.json missing or invalid",)
        permissions = value.get("permissions") if isinstance(value, dict) else None
        deny = permissions.get("deny") if isinstance(permissions, dict) else None
        if not isinstance(deny, list) or any(not isinstance(item, str) for item in deny):
            return False, ("permissions.deny must be a string array",)
        missing = tuple(sorted(self.REQUIRED_DENY_RULES - set(deny)))
        return not missing, missing

    def probe(self) -> CliCapabilities:
        executable = shutil.which("agy")
        if not executable:
            return CliCapabilities("antigravity", None, None, False, frozenset(), reasons=("agy executable not found",))
        version_code, version_text = read_cli_text(executable, ["--version"])
        help_code, help_text = read_cli_text(executable, ["--help"])
        combined = version_text + "\n" + help_text
        flags = extract_flags(combined)
        version_line = version_text.strip().splitlines()[0] if version_text.strip() else None
        version_ok = False
        if version_line:
            system = platform.system().lower()
            minimum = (1, 4, 4) if system == "windows" else (1, 3, 5)
            version_ok = version_at_least(version_line, minimum)
        missing = [flag for flag in self.REQUIRED_FLAGS if flag not in flags]
        reasons = []
        if version_code != 0:
            reasons.append("agy --version did not return success")
        if help_code != 0:
            reasons.append("agy --help did not return success")
        if missing:
            reasons.append("required CLI flags not found: " + ", ".join(missing))
        if not version_ok:
            reasons.append("installed AGY version is below the documented auto-mode minimum for this platform")
        else:
            reasons.append("version may support auto mode, but account eligibility and actual sandbox availability remain UNKNOWN")
        if platform.system().lower() == "windows":
            reasons.append("Windows uses a different permission system; a verified Windows policy/sandbox provider is required")
        reasons.append("headless auto mode may fall back to default mode when sandbox is unavailable; never infer sandbox success from the requested flag")
        return CliCapabilities(
            engine="antigravity",
            executable=executable,
            version=version_line,
            available=version_code == 0 and help_code == 0 and not missing,
            supported_flags=flags,
            sandbox_status="UNKNOWN",
            auto_mode_status="UNKNOWN" if version_ok else "UNAVAILABLE",
            reasons=tuple(reasons),
        )

    def build_print_argv(
        self,
        capabilities: CliCapabilities,
        *,
        workspace_root: Path,
        prompt: str,
        model_id: str,
        effort: str,
        role: str,
        timeout_seconds: int,
        sandbox: SandboxCapability,
        output_schema: Optional[Path] = None,
        settings_path: Optional[Path] = None,
        agent_name: Optional[str] = None,
    ) -> list[str]:
        if not capabilities.available or not capabilities.executable:
            raise RuntimeError("Antigravity CLI capability probe failed.")
        missing = [flag for flag in self.REQUIRED_FLAGS if not capabilities.supports(flag)]
        if missing:
            raise RuntimeError("Antigravity CLI lacks required flags: " + ", ".join(missing))
        if not prompt.strip() or not model_id.strip():
            raise ValueError("prompt and requested model_id are required.")
        if agent_name is not None and (not agent_name.strip() or "--agent" not in capabilities.supported_flags):
            raise RuntimeError("Requested AGY custom agent is not available in the installed CLI.")
        if role not in {"implementer", "reviewer", "planner", "tester"}:
            raise ValueError("unsupported Antigravity role.")
        if effort not in {"low", "medium", "high", "xhigh", "max"}:
            raise ValueError("unsupported Antigravity effort value.")
        if timeout_seconds <= 0 or timeout_seconds > 7200:
            raise ValueError("timeout_seconds must be between 1 and 7200.")
        if platform.system().lower() == "windows":
            raise RuntimeError("AGY unattended execution is blocked on Windows until a verified Windows permission/sandbox provider is implemented.")
        settings_ok, missing_rules = self.validate_permission_settings(settings_path)
        if not settings_ok:
            raise RuntimeError("AGY permission policy is not hardened; missing deny rules: " + ", ".join(missing_rules))
        operation = "agy_auto" if role in {"implementer", "tester"} else "review"
        require_sandbox(sandbox, workspace_root, operation)
        if role in {"implementer", "tester"} and capabilities.auto_mode_status != "VERIFIED":
            raise RuntimeError("AGY auto mode is not verified for this account, platform and CLI build.")
        mode = "auto" if role in {"implementer", "tester"} else "plan"
        argv = [
            capabilities.executable,
            "--print", prompt,
            "--mode", mode,
            "--sandbox",
            "--model", model_id,
            "--effort", effort,
            "--output-format", "json",
            "--print-timeout", f"{timeout_seconds}s",
        ]
        if output_schema is not None:
            if "--json-schema" not in capabilities.supported_flags:
                raise RuntimeError("Installed AGY CLI does not advertise --json-schema.")
            argv.extend(["--json-schema", str(output_schema.resolve())])
        if agent_name is not None:
            argv.extend(["--agent", agent_name])
        return argv
