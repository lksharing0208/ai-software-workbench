from __future__ import annotations

import shutil
from pathlib import Path
from typing import Optional

from runtime.cli.base import CliCapabilities, extract_flags, read_cli_text
from runtime.security.sandbox import SandboxCapability, require_sandbox


class CodexAdapter:
    REQUIRED_FLAGS = ("--sandbox", "--ask-for-approval", "--ephemeral", "--json", "--cd", "--model", "--config")

    def probe(self) -> CliCapabilities:
        executable = shutil.which("codex")
        if not executable:
            return CliCapabilities("codex", None, None, False, frozenset(), reasons=("codex executable not found",))
        version_code, version_text = read_cli_text(executable, ["--version"])
        help_code, exec_help = read_cli_text(executable, ["exec", "--help"])
        sandbox_code, sandbox_help = read_cli_text(executable, ["sandbox", "--help"])
        combined = version_text + "\n" + exec_help + "\n" + sandbox_help
        flags = extract_flags(combined)
        reasons = []
        if version_code != 0:
            reasons.append("codex --version did not return success")
        if help_code != 0:
            reasons.append("codex exec --help did not return success")
        if sandbox_code != 0:
            reasons.append("codex sandbox --help did not return success")
        missing = [flag for flag in self.REQUIRED_FLAGS if flag not in flags]
        if missing:
            reasons.append("required CLI flags not found: " + ", ".join(missing))
        # CLI presence and advertised flags are not proof that the OS sandbox actually confines this process.
        reasons.append("sandbox remains UNKNOWN until a trusted end-to-end OS probe succeeds")
        return CliCapabilities(
            engine="codex",
            executable=executable,
            version=version_text.strip().splitlines()[0] if version_text.strip() else None,
            available=version_code == 0 and help_code == 0 and not missing,
            supported_flags=flags,
            sandbox_status="UNKNOWN",
            auto_mode_status="NOT_APPLICABLE",
            reasons=tuple(reasons),
        )

    def build_exec_argv(
        self,
        capabilities: CliCapabilities,
        *,
        workspace_root: Path,
        prompt: str,
        model_id: str,
        role: str,
        sandbox: SandboxCapability,
        output_schema: Optional[Path] = None,
    ) -> list[str]:
        if not capabilities.available or not capabilities.executable:
            raise RuntimeError("Codex CLI capability probe failed.")
        missing = [flag for flag in self.REQUIRED_FLAGS if not capabilities.supports(flag)]
        if missing:
            raise RuntimeError("Codex CLI lacks required flags: " + ", ".join(missing))
        if not prompt.strip() or not model_id.strip():
            raise ValueError("prompt and requested model_id are required.")
        if role not in {"implementer", "reviewer", "planner", "tester"}:
            raise ValueError("unsupported Codex role.")
        operation = "review" if role in {"reviewer", "planner"} else "write_workspace"
        require_sandbox(sandbox, workspace_root, operation)
        sandbox_mode = "read-only" if role in {"reviewer", "planner"} else "workspace-write"
        argv = [
            capabilities.executable, "exec",
            "--ephemeral",
            "--sandbox", sandbox_mode,
            "--ask-for-approval", "never",
            "--config", "sandbox_workspace_write.network_access=false",
            "--json",
            "--cd", str(workspace_root.resolve()),
            "--model", model_id,
        ]
        if output_schema is not None:
            if not capabilities.supports("--output-schema"):
                raise RuntimeError("Installed Codex CLI does not advertise --output-schema.")
            argv.extend(["--output-schema", str(output_schema.resolve())])
        argv.append(prompt)
        return argv
