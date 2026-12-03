from __future__ import annotations

import hashlib
import hmac
import json
import secrets
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import FrozenSet, Optional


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
