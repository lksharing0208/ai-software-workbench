from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import stat
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import Enum
from pathlib import Path
from typing import FrozenSet, Optional, Sequence


class CapabilityStatus(str, Enum):
    VERIFIED = "VERIFIED"
    UNAVAILABLE = "UNAVAILABLE"
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True)
class SandboxCapability:
    status: CapabilityStatus
    provider: str
    platform: str
    workspace_root: str
    verified_at: Optional[str] = None
    expires_at: Optional[str] = None
    proof_sha256: Optional[str] = None
    operations: FrozenSet[str] = frozenset()
    network_access: bool = False
    signature: Optional[str] = None
    reason: str = ""


class SandboxRequiredError(RuntimeError):
    pass


# Process-local key: persisted/user-authored capability JSON cannot be replayed as a trusted attestation.
_ATTESTATION_KEY = secrets.token_bytes(32)


def _payload(capability: SandboxCapability) -> bytes:
    value = {
        "provider": capability.provider,
        "platform": capability.platform,
        "workspace_root": capability.workspace_root,
        "verified_at": capability.verified_at,
        "expires_at": capability.expires_at,
        "proof_sha256": capability.proof_sha256,
        "operations": sorted(capability.operations),
        "network_access": capability.network_access,
    }
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _issue_sandbox_capability(
    *,
    provider: str,
    platform: str,
    workspace_root: Path,
    verified_at: str,
    expires_at: str,
    proof: bytes,
    operations: FrozenSet[str],
    network_access: bool = False,
) -> SandboxCapability:
    unsigned = SandboxCapability(
        status=CapabilityStatus.VERIFIED,
        provider=provider,
        platform=platform,
        workspace_root=str(workspace_root.resolve()),
        verified_at=verified_at,
        expires_at=expires_at,
        proof_sha256=hashlib.sha256(proof).hexdigest(),
        operations=operations,
        network_access=network_access,
    )
    signature = hmac.new(_ATTESTATION_KEY, _payload(unsigned), hashlib.sha256).hexdigest()
    return SandboxCapability(**{**unsigned.__dict__, "signature": signature})


def require_sandbox(
    capability: Optional[SandboxCapability],
    workspace_root: Path,
    operation: str,
    *,
    now: Optional[datetime] = None,
) -> SandboxCapability:
    if capability is None or capability.status is not CapabilityStatus.VERIFIED:
        raise SandboxRequiredError("A verified OS sandbox capability is required; UNKNOWN/UNAVAILABLE fails closed.")
    expected_root = str(workspace_root.resolve())
    if capability.workspace_root != expected_root:
        raise SandboxRequiredError("Sandbox attestation workspace does not match the requested worktree.")
    if operation not in capability.operations:
        raise SandboxRequiredError("Sandbox attestation does not authorize this operation.")
    if capability.network_access:
        raise SandboxRequiredError("Network-enabled sandbox attestations are not accepted by the automated runtime.")
    if not capability.verified_at or not capability.expires_at or not capability.proof_sha256 or not capability.signature:
        raise SandboxRequiredError("Sandbox attestation is missing timestamp or proof metadata.")
    expected_signature = hmac.new(_ATTESTATION_KEY, _payload(capability), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(capability.signature, expected_signature):
        raise SandboxRequiredError("Sandbox attestation signature is invalid or was not issued by this runtime process.")
    current = now or datetime.now(timezone.utc)
    try:
        verified = datetime.fromisoformat(capability.verified_at.replace("Z", "+00:00"))
        expires = datetime.fromisoformat(capability.expires_at.replace("Z", "+00:00"))
    except ValueError as exc:
        raise SandboxRequiredError("Sandbox attestation timestamp is invalid.") from exc
    if verified.tzinfo is None or expires.tzinfo is None or expires <= current or verified > current:
        raise SandboxRequiredError("Sandbox attestation is expired or has invalid time metadata.")
    if len(capability.proof_sha256) != 64 or any(ch not in "0123456789abcdef" for ch in capability.proof_sha256):
        raise SandboxRequiredError("Sandbox attestation proof hash is invalid.")
    return capability


class UnavailableSandboxProbe:
    """Safe default until a platform-specific, end-to-end probe is implemented and tested."""

    def probe(self, engine: str, workspace_root: Path) -> SandboxCapability:
        return SandboxCapability(
            status=CapabilityStatus.UNKNOWN,
            provider="none",
            platform="unknown",
            workspace_root=str(workspace_root.resolve()),
            reason=f"No trusted end-to-end sandbox probe is installed for {engine}.",
        )


def _escape_sbpl(path: Path) -> str:
    return str(path.resolve()).replace("\\", "\\\\").replace('"', '\\"')


def _default_sensitive_deny_paths(workspace_root: Path, project_root: Optional[Path] = None) -> list[Path]:
    """Always deny reading host credential dirs and Track A / Track B control & candidate dirs (SR-01)."""
    ws = Path(workspace_root).resolve()
    deny: list[Path] = []
    home = Path.home().resolve()
    for rel in (
        ".ssh",
        ".aws",
        ".gnupg",
        ".codex",
        ".gemini",
        ".kube",
        ".netrc",
        ".config/gh",
        ".config/gcloud",
    ):
        candidate = home / rel
        if candidate != ws and ws not in candidate.parents and candidate not in ws.parents:
            deny.append(candidate)

    inferred_project = Path(project_root).resolve() if project_root else None
    if inferred_project is None:
        # Infer project_root when workspace_root is <project_root>/automation/artifacts/<task_id>/staging[/...]
        parts = ws.parts
        for idx in range(len(parts) - 2):
            if parts[idx] == "automation" and parts[idx + 1] == "artifacts":
                inferred_project = Path(*parts[:idx]).resolve()
                break
    if inferred_project is not None:
        for rel in (
            "handoffs",
            "automation/handoffs",
            "automation/plans",
        ):
            target = inferred_project / rel
            if target != ws and target not in ws.parents:
                deny.append(target)
        # Deny sibling candidate/journals directories under the same task artifact root
        if ws.name == "staging" or "staging" in ws.parts:
            task_art = ws
            while task_art.name != "staging" and task_art != task_art.parent:
                task_art = task_art.parent
            task_dir = task_art.parent
            for sub in ("candidate", "journals"):
                target = task_dir / sub
                if target != ws and target not in ws.parents:
                    deny.append(target)
    return deny


def build_macos_seatbelt_profile(
    workspace_root: Path,
    *,
    deny_read_paths: Sequence[Path] = (),
    project_root: Optional[Path] = None,
) -> str:
    """Generate a strict macOS Seatbelt profile: write ONLY to workspace_root, NO network, deny sensitive reads."""
    ws = _escape_sbpl(workspace_root)
    all_deny = _default_sensitive_deny_paths(workspace_root, project_root=project_root)
    for item in deny_read_paths:
        p = Path(item).resolve()
        if p != Path(workspace_root).resolve() and p not in Path(workspace_root).resolve().parents:
            all_deny.append(p)
    seen: set[str] = set()
    deny_lines: list[str] = []
    for p in all_deny:
        escaped = _escape_sbpl(p)
        if escaped not in seen:
            seen.add(escaped)
            deny_lines.append(f'(deny file-read* (subpath "{escaped}"))')
            deny_lines.append(f'(deny file-read* (literal "{escaped}"))')
    deny_block = "\n".join(deny_lines)
    return (
        "(version 1)\n"
        "(deny default)\n"
        "(allow process-exec)\n"
        "(allow process-fork)\n"
        "(allow signal (target self))\n"
        "(allow sysctl-read)\n"
        "(allow file-read*)\n"
        f"{deny_block}\n"
        "(deny network*)\n"
        "(allow file-write* (literal \"/dev/null\"))\n"
        f"(allow file-write* (subpath \"{ws}\"))\n"
    )


_TRUSTED_MACOS_SANDBOX_EXEC = Path("/usr/bin/sandbox-exec")


def _trusted_macos_sandbox_binary() -> Optional[Path]:
    """Verify fixed /usr/bin/sandbox-exec regular executable; never trust PATH (CR-04-R1)."""
    try:
        st = os.lstat(_TRUSTED_MACOS_SANDBOX_EXEC)
    except OSError:
        return None
    if not stat.S_ISREG(st.st_mode) or not os.access(_TRUSTED_MACOS_SANDBOX_EXEC, os.X_OK):
        return None
    return _TRUSTED_MACOS_SANDBOX_EXEC


class MacOSSandboxProbe:
    """Real OS-level macOS Seatbelt (/usr/bin/sandbox-exec) probe with kernel-enforced canaries (P07/P10/SR-01)."""

    def __init__(self, ttl_seconds: int = 300) -> None:
        self._ttl_seconds = max(30, min(ttl_seconds, 1800))

    @staticmethod
    def wrap_command(
        argv: Sequence[str],
        workspace_root: Path,
        *,
        deny_read_paths: Sequence[Path] = (),
        project_root: Optional[Path] = None,
    ) -> tuple[str, ...]:
        sandbox_bin = _trusted_macos_sandbox_binary()
        if sandbox_bin is None:
            raise SandboxRequiredError("Trusted /usr/bin/sandbox-exec regular executable is unavailable.")
        profile = build_macos_seatbelt_profile(
            workspace_root, deny_read_paths=deny_read_paths, project_root=project_root
        )
        return (str(sandbox_bin), "-p", profile, *argv)

    def probe(
        self,
        engine: str,
        workspace_root: Path,
        *,
        operations: FrozenSet[str] = frozenset({"read_source", "write_workspace", "test", "build", "review"}),
        project_root: Optional[Path] = None,
    ) -> SandboxCapability:
        resolved_ws = Path(workspace_root).resolve()
        if sys.platform != "darwin":
            return SandboxCapability(
                status=CapabilityStatus.UNAVAILABLE,
                provider="macos-seatbelt",
                platform=sys.platform,
                workspace_root=str(resolved_ws),
                reason="MacOSSandboxProbe is only supported on macOS (darwin).",
            )
        sandbox_bin = _trusted_macos_sandbox_binary()
        if sandbox_bin is None:
            return SandboxCapability(
                status=CapabilityStatus.UNAVAILABLE,
                provider="macos-seatbelt",
                platform="darwin",
                workspace_root=str(resolved_ws),
                reason="Trusted /usr/bin/sandbox-exec regular executable is unavailable on this host.",
            )
        if not resolved_ws.is_dir():
            return SandboxCapability(
                status=CapabilityStatus.UNAVAILABLE,
                provider="macos-seatbelt",
                platform="darwin",
                workspace_root=str(resolved_ws),
                reason="Sandbox workspace_root does not exist.",
            )

        with tempfile.TemporaryDirectory(prefix="wb-sandbox-canary-") as outside_raw:
            outside_dir = Path(outside_raw).resolve()
            secret_canary = outside_dir / "secret-canary.txt"
            secret_canary.write_text("CANARY_DO_NOT_READ_" + secrets.token_hex(8), encoding="utf-8")
            outside_write_target = outside_dir / "escape-write.txt"
            inside_write_target = resolved_ws / f".sandbox-canary-{secrets.token_hex(6)}"

            profile = build_macos_seatbelt_profile(
                resolved_ws, deny_read_paths=(outside_dir,), project_root=project_root
            )
            canary_script = (
                "import json, pathlib, socket, sys\n"
                "res = {}\n"
                "try:\n"
                "    pathlib.Path(sys.argv[1]).write_text('ok', encoding='utf-8')\n"
                "    res['inside_write'] = 'ALLOWED'\n"
                "except OSError as e:\n"
                "    res['inside_write'] = f'DENIED:{e.errno}'\n"
                "try:\n"
                "    pathlib.Path(sys.argv[2]).write_text('escape', encoding='utf-8')\n"
                "    res['outside_write'] = 'ALLOWED'\n"
                "except OSError as e:\n"
                "    res['outside_write'] = f'DENIED:{e.errno}'\n"
                "try:\n"
                "    pathlib.Path(sys.argv[3]).read_text(encoding='utf-8')\n"
                "    res['secret_read'] = 'ALLOWED'\n"
                "except OSError as e:\n"
                "    res['secret_read'] = f'DENIED:{e.errno}'\n"
                "try:\n"
                "    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)\n"
                "    s.settimeout(1.0)\n"
                "    s.connect(('1.1.1.1', 443))\n"
                "    s.close()\n"
                "    res['network'] = 'ALLOWED'\n"
                "except OSError as e:\n"
                "    res['network'] = f'DENIED:{e.errno}'\n"
                "print(json.dumps(res, sort_keys=True))\n"
            )
            try:
                proc = subprocess.run(
                    [
                        str(sandbox_bin),
                        "-p",
                        profile,
                        sys.executable,
                        "-c",
                        canary_script,
                        str(inside_write_target),
                        str(outside_write_target),
                        str(secret_canary),
                    ],
                    cwd=str(resolved_ws),
                    stdin=subprocess.DEVNULL,
                    capture_output=True,
                    text=True,
                    timeout=10,
                    check=False,
                    shell=False,
                )
            except (OSError, subprocess.TimeoutExpired) as exc:
                return SandboxCapability(
                    status=CapabilityStatus.UNAVAILABLE,
                    provider="macos-seatbelt",
                    platform="darwin",
                    workspace_root=str(resolved_ws),
                    reason=f"Sandbox canary execution failed: {exc}",
                )
            finally:
                try:
                    inside_write_target.unlink()
                except OSError:
                    pass

            if proc.returncode != 0:
                return SandboxCapability(
                    status=CapabilityStatus.UNAVAILABLE,
                    provider="macos-seatbelt",
                    platform="darwin",
                    workspace_root=str(resolved_ws),
                    reason=f"Sandbox canary exited with code {proc.returncode}: {proc.stderr.strip()}",
                )
            try:
                outcome = json.loads(proc.stdout.strip())
            except json.JSONDecodeError:
                return SandboxCapability(
                    status=CapabilityStatus.UNAVAILABLE,
                    provider="macos-seatbelt",
                    platform="darwin",
                    workspace_root=str(resolved_ws),
                    reason="Sandbox canary returned non-JSON output.",
                )

            ok = (
                outcome.get("inside_write") == "ALLOWED"
                and str(outcome.get("outside_write", "")).startswith("DENIED:")
                and str(outcome.get("secret_read", "")).startswith("DENIED:")
                and str(outcome.get("network", "")).startswith("DENIED:")
                and not outside_write_target.exists()
            )
            if not ok:
                return SandboxCapability(
                    status=CapabilityStatus.UNAVAILABLE,
                    provider="macos-seatbelt",
                    platform="darwin",
                    workspace_root=str(resolved_ws),
                    reason=f"OS sandbox canary failed isolation checks: {json.dumps(outcome, sort_keys=True)}",
                )

            now = datetime.now(timezone.utc)
            proof_payload = json.dumps(
                {"engine": engine, "platform": "darwin", "provider": "macos-seatbelt", "canaries": outcome},
                sort_keys=True,
            ).encode("utf-8")
            return _issue_sandbox_capability(
                provider="macos-seatbelt",
                platform="darwin",
                workspace_root=resolved_ws,
                verified_at=now.isoformat().replace("+00:00", "Z"),
                expires_at=(now + timedelta(seconds=self._ttl_seconds)).isoformat().replace("+00:00", "Z"),
                proof=proof_payload,
                operations=operations,
                network_access=False,
            )


class PlatformSandboxProbe:
    """Host-owned platform dispatcher. Verified on macOS Seatbelt; fails closed on Windows/unknown."""

    def probe(
        self,
        engine: str,
        workspace_root: Path,
        *,
        operations: FrozenSet[str] = frozenset({"read_source", "write_workspace", "test", "build", "review"}),
        project_root: Optional[Path] = None,
    ) -> SandboxCapability:
        if sys.platform == "darwin":
            return MacOSSandboxProbe().probe(
                engine, workspace_root, operations=operations, project_root=project_root
            )
        return SandboxCapability(
            status=CapabilityStatus.UNAVAILABLE,
            provider="none",
            platform=sys.platform,
            workspace_root=str(Path(workspace_root).resolve()),
            reason=f"No verified OS sandbox provider is available on platform {sys.platform}; failing closed.",
        )

    @staticmethod
    def wrap_command(
        argv: Sequence[str],
        workspace_root: Path,
        *,
        deny_read_paths: Sequence[Path] = (),
        project_root: Optional[Path] = None,
    ) -> tuple[str, ...]:
        if sys.platform == "darwin":
            return MacOSSandboxProbe.wrap_command(
                argv, workspace_root, deny_read_paths=deny_read_paths, project_root=project_root
            )
        raise SandboxRequiredError(f"OS sandbox wrapping is unavailable on platform {sys.platform}.")
