"""Trusted host-owned SecureGoalExecutor, SignedApprovalProvider, and TrustedRuntimeFactory (P06 / P09 / R02 / SR-04).

Arbitrary user-supplied DI objects cannot bypass host security gates. Only a
SecureGoalExecutor minted by TrustedRuntimeFactory carries the process-local
host token accepted by RuntimeOrchestrator.execute_goal().
"""
from __future__ import annotations

import datetime as dt
import hashlib
import hmac
import json
import os
import secrets
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any, Callable, Mapping, Optional, Sequence

from runtime.adapters.project import ProjectContext
from runtime.os_adapter import ExecutionBlocked, ProcessSupervisor
from runtime.plan import ExecutionPlan, PlanValidator
from runtime.security.content_scan import scan_text
from runtime.security.sandbox import (
    CapabilityStatus,
    PlatformSandboxProbe,
    SandboxCapability,
    SandboxRequiredError,
    require_sandbox,
)
from runtime.state.arbitration import ArbitrationConflict, RepositoryArbiter
from runtime.state.lease import LeaseConflict, LeaseError, LeaseManager, _atomic_write_json
from runtime.state.paths import checked_path
from runtime.state.promotion import promote_candidate
from runtime.state.store import RuntimeStateStore

# Process-local unforgeable host token binding TrustedRuntimeFactory -> RuntimeOrchestrator.
_HOST_FACTORY_TOKEN = secrets.token_bytes(32)


@dataclass(frozen=True)
class SignedApprovalRecord:
    approval_ref: str
    task_id: str
    plan_sha256: str
    adapter_id: str
    repo_shas: tuple[tuple[str, str], ...]
    approved_human_gates: tuple[str, ...]
    approver: str
    issued_at: str
    expires_at: str
    signature: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "approval_ref": self.approval_ref,
            "task_id": self.task_id,
            "plan_sha256": self.plan_sha256,
            "adapter_id": self.adapter_id,
            "repo_shas": [list(pair) for pair in self.repo_shas],
            "approved_human_gates": list(self.approved_human_gates),
            "approver": self.approver,
            "issued_at": self.issued_at,
            "expires_at": self.expires_at,
            "signature": self.signature,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "SignedApprovalRecord":
        return cls(
            approval_ref=str(data["approval_ref"]),
            task_id=str(data["task_id"]),
            plan_sha256=str(data["plan_sha256"]),
            adapter_id=str(data["adapter_id"]),
            repo_shas=tuple((str(a), str(b)) for a, b in data.get("repo_shas", [])),
            approved_human_gates=tuple(str(g) for g in data.get("approved_human_gates", [])),
            approver=str(data["approver"]),
            issued_at=str(data["issued_at"]),
            expires_at=str(data["expires_at"]),
            signature=str(data["signature"]),
        )


class SignedApprovalProvider:
    """Host-owned HMAC-signed approval store with optional 0600 disk persistence (SR-04)."""

    def __init__(
        self,
        secret_key: Optional[bytes] = None,
        *,
        storage_dir: Optional[Path] = None,
    ) -> None:
        self._key = secret_key or secrets.token_bytes(32)
        self._storage_dir = Path(storage_dir).resolve() if storage_dir else None
        self._records: dict[str, SignedApprovalRecord] = {}

    def _sign_payload(
        self,
        *,
        approval_ref: str,
        task_id: str,
        plan_sha256: str,
        adapter_id: str,
        repo_shas: Sequence[tuple[str, str]],
        approved_human_gates: Sequence[str],
        approver: str,
        issued_at: str,
        expires_at: str,
    ) -> str:
        payload = json.dumps(
            {
                "approval_ref": approval_ref,
                "task_id": task_id,
                "plan_sha256": plan_sha256,
                "adapter_id": adapter_id,
                "repo_shas": sorted([list(pair) for pair in repo_shas]),
                "approved_human_gates": sorted(approved_human_gates),
                "approver": approver,
                "issued_at": issued_at,
                "expires_at": expires_at,
            },
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
        return hmac.new(self._key, payload, hashlib.sha256).hexdigest()

    def _record_path(self, approval_ref: str) -> Optional[Path]:
        if self._storage_dir is None:
            return None
        if not approval_ref.startswith("appr-") or not approval_ref[5:].isalnum():
            return None
        return self._storage_dir / f"{approval_ref}.json"

    def issue(
        self,
        *,
        task_id: str,
        plan_sha256: str,
        adapter_id: str,
        repo_shas: Mapping[str, str],
        approved_human_gates: Sequence[str],
        approver: str,
        ttl_seconds: int = 3600,
    ) -> SignedApprovalRecord:
        if not approver.strip() or ttl_seconds < 60 or ttl_seconds > 86400:
            raise ValueError("approver is required and approval TTL must be between 60 and 86400 seconds.")
        now = dt.datetime.now(dt.timezone.utc)
        issued_at = now.isoformat().replace("+00:00", "Z")
        expires_at = (now + dt.timedelta(seconds=ttl_seconds)).isoformat().replace("+00:00", "Z")
        ref = "appr-" + secrets.token_hex(12)
        pairs = tuple(sorted((k, v) for k, v in repo_shas.items()))
        gates = tuple(sorted(set(approved_human_gates)))
        sig = self._sign_payload(
            approval_ref=ref,
            task_id=task_id,
            plan_sha256=plan_sha256,
            adapter_id=adapter_id,
            repo_shas=pairs,
            approved_human_gates=gates,
            approver=approver,
            issued_at=issued_at,
            expires_at=expires_at,
        )
        record = SignedApprovalRecord(
            approval_ref=ref,
            task_id=task_id,
            plan_sha256=plan_sha256,
            adapter_id=adapter_id,
            repo_shas=pairs,
            approved_human_gates=gates,
            approver=approver,
            issued_at=issued_at,
            expires_at=expires_at,
            signature=sig,
        )
        self._records[ref] = record
        path = self._record_path(ref)
        if path is not None:
            path.parent.mkdir(parents=True, exist_ok=True)
            _atomic_write_json(path, record.to_dict())
            try:
                os.chmod(path, 0o600)
            except OSError:
                pass
        return record

    def _load_record(self, approval_ref: str) -> Optional[SignedApprovalRecord]:
        if approval_ref in self._records:
            return self._records[approval_ref]
        path = self._record_path(approval_ref)
        if path is not None and path.is_file() and not path.is_symlink():
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                return SignedApprovalRecord.from_dict(data)
            except (OSError, KeyError, ValueError, json.JSONDecodeError):
                return None
        return None

    def verify_binding(
        self,
        *,
        task_id: str,
        approval_ref: Optional[str],
        plan_sha256: str,
        adapter_id: str,
        repo_shas: Mapping[str, str],
        required_human_gates: Sequence[str],
        now: Optional[dt.datetime] = None,
    ) -> tuple[bool, str]:
        if not approval_ref:
            return False, "Trusted signed approval record not found."
        rec = self._load_record(approval_ref)
        if rec is None:
            return False, "Trusted signed approval record not found."
        expected_sig = self._sign_payload(
            approval_ref=rec.approval_ref,
            task_id=rec.task_id,
            plan_sha256=rec.plan_sha256,
            adapter_id=rec.adapter_id,
            repo_shas=rec.repo_shas,
            approved_human_gates=rec.approved_human_gates,
            approver=rec.approver,
            issued_at=rec.issued_at,
            expires_at=rec.expires_at,
        )
        if not hmac.compare_digest(rec.signature, expected_sig):
            return False, "Approval signature verification failed."
        if rec.task_id != task_id:
            return False, "Approval task_id mismatch."
        if rec.plan_sha256 != plan_sha256:
            return False, "Approval plan_sha256 does not match frozen plan."
        if rec.adapter_id != adapter_id:
            return False, "Approval adapter_id mismatch."
        expected_pairs = tuple(sorted((k, v) for k, v in repo_shas.items()))
        if rec.repo_shas != expected_pairs:
            return False, "Approval repository SHA binding does not match frozen baseline."
        if not set(required_human_gates).issubset(set(rec.approved_human_gates)):
            return False, "Approval does not cover all required human gates."
        current = now or dt.datetime.now(dt.timezone.utc)
        expires = dt.datetime.fromisoformat(rec.expires_at.replace("Z", "+00:00"))
        if expires <= current:
            return False, "Approval record has expired."
        return True, f"verified_by:{rec.approver}"


@dataclass(frozen=True)
class IdentityEvidence:
    engine: str
    cli_available: bool
    cli_version: Optional[str]
    requested_model_id: Optional[str]
    resolved_model_id: Optional[str]
    identity_source: str
    identity_verified: bool
    evidence_sha256: Optional[str]


class TrustedIdentityProvider:
    """Probes real local CLI binaries; never fabricates resolved_model_id or identity_verified."""

    @staticmethod
    def probe_cli(engine: str, requested_model_id: Optional[str] = None) -> IdentityEvidence:
        binary = "codex" if engine.lower().startswith("codex") else "agy"
        path = shutil.which(binary)
        if not path:
            return IdentityEvidence(
                engine=engine,
                cli_available=False,
                cli_version=None,
                requested_model_id=requested_model_id,
                resolved_model_id=None,
                identity_source="cli_probe_missing",
                identity_verified=False,
                evidence_sha256=None,
            )
        try:
            res = subprocess.run(
                [path, "--version"],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
                shell=False,
            )
            version = (res.stdout.strip() or res.stderr.strip()) if res.returncode == 0 else None
        except (OSError, subprocess.TimeoutExpired):
            version = None
        payload = json.dumps(
            {"engine": engine, "binary": path, "version": version, "requested_model_id": requested_model_id},
            sort_keys=True,
        ).encode("utf-8")
        return IdentityEvidence(
            engine=engine,
            cli_available=version is not None,
            cli_version=version,
            requested_model_id=requested_model_id,
            resolved_model_id=None,
            identity_source="cli_version_probe_only",
            identity_verified=False,
            evidence_sha256=hashlib.sha256(payload).hexdigest(),
        )


@dataclass(frozen=True)
class StepExecutionOutcome:
    step_id: str
    status: str  # COMPLETED | FAILED | BLOCKED
    exit_code: Optional[int] = None
    error_signature: Optional[str] = None
    stdout_summary: str = ""
    stderr_summary: str = ""
    resolved_model_id: Optional[str] = None
    identity_verified: bool = False
    candidate_updates: tuple[tuple[str, Optional[str], Optional[bytes]], ...] = ()


StepRunner = Callable[
    [ExecutionPlan, Any, SandboxCapability, ProcessSupervisor, Callable[[], None]],
    StepExecutionOutcome,
]


class SecureGoalExecutor:
    """Host-owned executor enforcing approval, sandbox, lease, arbitration, DAG, promotion, and reviewer independence."""

    def __init__(
        self,
        *,
        _host_token: bytes,
        approval_provider: SignedApprovalProvider,
        sandbox_probe: Optional[PlatformSandboxProbe] = None,
        step_runner: Optional[StepRunner] = None,
        max_repair_rounds: int = 3,
        same_error_threshold: int = 2,
        track_a_roots: Sequence[Path] = (),
    ) -> None:
        if not hmac.compare_digest(_host_token, _HOST_FACTORY_TOKEN):
            raise PermissionError("SecureGoalExecutor may only be instantiated by TrustedRuntimeFactory.")
        self._host_token = _host_token
        self._approval = approval_provider
        self._sandbox_probe = sandbox_probe or PlatformSandboxProbe()
        self._step_runner = step_runner
        self._max_repair_rounds = max(1, max_repair_rounds)
        self._same_error_threshold = max(2, same_error_threshold)
        self._track_a_roots = tuple(track_a_roots)
        self._supervisor = ProcessSupervisor()

    def _verify_host_authenticity(self) -> bool:
        return hmac.compare_digest(self._host_token, _HOST_FACTORY_TOKEN)

    def execute_secure(
        self,
        *,
        task_id: str,
        plan: ExecutionPlan,
        plan_sha256: str,
        project: ProjectContext,
        store: RuntimeStateStore,
        approval_ref: Optional[str],
    ) -> tuple[str, tuple[str, ...], dict[str, Any]]:
        validator = PlanValidator()
        ordered_steps = validator.validate(plan, project)

        # 1. Verify host-signed approval binding BEFORE any state mutation (SR-04)
        repo_shas = {repo.repository_id: repo.sha for repo in plan.repositories}
        ok_appr, appr_msg = self._approval.verify_binding(
            task_id=task_id,
            approval_ref=approval_ref,
            plan_sha256=plan_sha256,
            adapter_id=project.adapter_id,
            repo_shas=repo_shas,
            required_human_gates=plan.human_gates,
        )
        if not ok_appr:
            return "BLOCKED", (f"Approval verification failed: {appr_msg}",), {}

        # 2. Probe real OS sandbox BEFORE any state mutation (SR-04)
        staging_root = project.project_root / "automation" / "artifacts" / task_id / "staging"
        staging_root.mkdir(parents=True, exist_ok=True)
        sandbox_cap = self._sandbox_probe.probe(
            plan.engine_mode, staging_root, project_root=project.project_root
        )
        if sandbox_cap.status is not CapabilityStatus.VERIFIED:
            return (
                "BLOCKED",
                (f"OS sandbox verification failed ({sandbox_cap.status.value}): {sandbox_cap.reason}",),
                {"sandbox": sandbox_cap.__dict__},
            )
        require_sandbox(sandbox_cap, staging_root, "write_workspace")

        # 3. Acquire fenced writer lease BEFORE mutating status to APPROVED
        arbiter = RepositoryArbiter(project.project_root, track_a_roots=self._track_a_roots)
        lease_mgr = LeaseManager(
            project.project_root,
            workspace_roots=tuple(repo.path for repo in plan.repositories) + (project.project_root,),
        )
        state, revision, digest = store.read_state(task_id)
        try:
            grant = lease_mgr.acquire(
                task_id,
                expected_revision=revision,
                expected_sha256=digest,
                owner=f"secure-executor:{plan.engine_mode}",
                workspace_root=staging_root,
                scope=(Path("."),),
            )
            revision, digest = grant.state_revision, grant.state_sha256
        except LeaseConflict as exc:
            return "BLOCKED", (f"Writer lease conflict: {exc}",), {}

        tickets = []
        try:
            # 4. Acquire cross-track & multi-worktree repository arbitration BEFORE state -> APPROVED (SR-04)
            for repo in plan.repositories:
                ticket = arbiter.acquire(
                    repo_id=repo.repository_id,
                    repo_path=repo.path,
                    task_id=task_id,
                    fencing_token=grant.fencing_token,
                    expected_sha=repo.sha,
                )
                tickets.append(ticket)

            # 5. All pre-execution gates passed; now CAS transition PLANNED -> APPROVED -> EXECUTING
            if state.get("task_status") == "PLANNED":
                state, revision, digest = store.update_state(
                    task_id,
                    {"task_status": "APPROVED", "approval_ref": approval_ref},
                    expected_revision=revision,
                    expected_sha256=digest,
                )
            state, revision, digest = store.update_state(
                task_id,
                {"task_status": "EXECUTING"},
                expected_revision=revision,
                expected_sha256=digest,
            )

            step_map = {step.step_id: step for step in plan.steps}
            completed: list[str] = list(state.get("completed_steps", []))
            step_results: list[dict[str, Any]] = []
            # Collect all observed/declared artifact authors across implementer steps
            observed_authors: set[str] = {
                a for s in plan.steps if s.role == "implementer" for a in (*s.artifact_authors, s.author_id) if a
            }

            def lease_check() -> None:
                lease_mgr.assert_current(
                    task_id, grant.lease_id, grant.fencing_token, staging_root, staging_root
                )

            for step_id in ordered_steps:
                if step_id in completed:
                    continue
                step = step_map[step_id]
                lease_check()
                if self._step_runner is None:
                    if step.role == "implementer":
                        return (
                            "BLOCKED",
                            ("No concrete step runner registered for implementer step " + step_id,),
                            {"completed_steps": completed},
                        )
                    if step.role == "reviewer":
                        # Cannot complete an independent reviewer step without verified independent identity
                        state, revision, digest = store.update_state(
                            task_id,
                            {"task_status": "WAITING_REVIEW", "review_status": "PENDING_INDEPENDENT_REVIEW"},
                            expected_revision=revision,
                            expected_sha256=digest,
                        )
                        return (
                            "WAITING_REVIEW",
                            ("Awaiting independent external reviewer with verified resolved_model_id.",),
                            {"completed_steps": completed, "step_results": step_results},
                        )
                    outcome = StepExecutionOutcome(step_id=step_id, status="COMPLETED", exit_code=0)
                else:
                    last_err: Optional[str] = None
                    same_err_count = 0
                    outcome = StepExecutionOutcome(step_id=step_id, status="BLOCKED")
                    for _attempt in range(self._max_repair_rounds):
                        lease_check()
                        outcome = self._step_runner(plan, step, sandbox_cap, self._supervisor, lease_check)
                        if scan_text(outcome.stdout_summary) or scan_text(outcome.stderr_summary):
                            state, revision, digest = store.update_state(
                                task_id,
                                {
                                    "task_status": "BLOCKED",
                                    "blocked_reason": f"Sensitive content detected in output of step {step_id}.",
                                },
                                expected_revision=revision,
                                expected_sha256=digest,
                            )
                            return (
                                "BLOCKED",
                                (f"Sensitive content detected in output of step {step_id}.",),
                                {"completed_steps": completed},
                            )
                        if outcome.status == "COMPLETED":
                            break
                        sig = outcome.error_signature or f"exit:{outcome.exit_code}"
                        if sig == last_err:
                            same_err_count += 1
                        else:
                            last_err = sig
                            same_err_count = 1
                        if same_err_count >= self._same_error_threshold:
                            state, revision, digest = store.update_state(
                                task_id,
                                {
                                    "task_status": "BLOCKED",
                                    "blocked_reason": f"Same-error circuit breaker tripped on {step_id}: {sig}",
                                    "last_error": sig,
                                },
                                expected_revision=revision,
                                expected_sha256=digest,
                            )
                            return (
                                "BLOCKED",
                                (f"Same-error circuit breaker tripped on {step_id}: {sig}",),
                                {"completed_steps": completed, "step_results": step_results},
                            )
                    if outcome.status != "COMPLETED":
                        state, revision, digest = store.update_state(
                            task_id,
                            {
                                "task_status": "FAILED",
                                "blocked_reason": f"Step {step_id} exhausted repair budget.",
                                "last_error": outcome.error_signature or "step_failed",
                            },
                            expected_revision=revision,
                            expected_sha256=digest,
                        )
                        return (
                            "FAILED",
                            (f"Step {step_id} failed after {self._max_repair_rounds} attempts.",),
                            {"completed_steps": completed, "step_results": step_results},
                        )

                    # Enforce verified implementer model identity when independent review is required (CR-06)
                    if step.role == "implementer":
                        if step.requires_independent_review or project.require_independent_review:
                            if not outcome.identity_verified or not (
                                outcome.resolved_model_id and outcome.resolved_model_id.strip()
                            ):
                                state, revision, digest = store.update_state(
                                    task_id,
                                    {
                                        "task_status": "BLOCKED",
                                        "blocked_reason": (
                                            f"Implementer step {step_id} lacks verified resolved_model_id; "
                                            "cannot enforce independent review author exclusion."
                                        ),
                                    },
                                    expected_revision=revision,
                                    expected_sha256=digest,
                                )
                                return (
                                    "BLOCKED",
                                    (
                                        f"Implementer step {step_id} lacks verified resolved_model_id; "
                                        "cannot enforce independent review author exclusion.",
                                    ),
                                    {"completed_steps": completed, "step_results": step_results},
                                )
                        if outcome.resolved_model_id:
                            observed_authors.add(outcome.resolved_model_id)

                    # Enforce independent reviewer identity verification (SR-04)
                    if step.role == "reviewer":
                        if not outcome.identity_verified or not outcome.resolved_model_id:
                            state, revision, digest = store.update_state(
                                task_id,
                                {
                                    "task_status": "BLOCKED",
                                    "blocked_reason": (
                                        f"Reviewer step {step_id} lacks verified resolved_model_id; "
                                        "independent Review fails closed."
                                    ),
                                },
                                expected_revision=revision,
                                expected_sha256=digest,
                            )
                            return (
                                "BLOCKED",
                                (
                                    f"Reviewer step {step_id} lacks verified resolved_model_id; "
                                    "independent Review fails closed.",
                                ),
                                {"completed_steps": completed, "step_results": step_results},
                            )
                        if outcome.resolved_model_id in observed_authors:
                            state, revision, digest = store.update_state(
                                task_id,
                                {
                                    "task_status": "BLOCKED",
                                    "blocked_reason": (
                                        f"Reviewer model {outcome.resolved_model_id} overlaps with artifact authors."
                                    ),
                                },
                                expected_revision=revision,
                                expected_sha256=digest,
                            )
                            return (
                                "BLOCKED",
                                (f"Reviewer model {outcome.resolved_model_id} overlaps with artifact authors.",),
                                {"completed_steps": completed, "step_results": step_results},
                            )

                    # If implementer returned candidate_updates, validate PurePosixPath strictly FIRST,
                    # retarget lease, then safely create symlink-free parent dirs only for non-delete payloads (CR-05)
                    if step.role == "implementer" and outcome.candidate_updates:
                        cand_repo = (
                            project.project_root
                            / "automation"
                            / "artifacts"
                            / task_id
                            / "candidate"
                            / step.repository_id
                        )
                        validated_updates: list[tuple[str, PurePosixPath, Optional[str], Optional[bytes]]] = []
                        for rel_path, expected_sha, payload in outcome.candidate_updates:
                            posix_rel = PurePosixPath(rel_path)
                            if (
                                not posix_rel.parts
                                or posix_rel.is_absolute()
                                or posix_rel.as_posix() != rel_path
                                or any(
                                    p in {".", "..", ".git", "handoffs", "automation"} or "\\" in p or ":" in p
                                    for p in posix_rel.parts
                                )
                            ):
                                raise LeaseConflict(f"Unsafe candidate update path in step {step_id}: {rel_path}")
                            if not any(
                                posix_rel == PurePosixPath(allowed)
                                or PurePosixPath(allowed) in posix_rel.parents
                                for allowed in step.allowlisted_paths
                            ):
                                raise LeaseConflict(
                                    f"Candidate update {rel_path} is outside step {step_id} allowlist."
                                )
                            validated_updates.append((rel_path, posix_rel, expected_sha, payload))

                        # Atomically retarget the held lease to candidate scope without dropping to free (CR-02)
                        grant = lease_mgr.retarget_lease(
                            task_id,
                            grant.lease_id,
                            grant.fencing_token,
                            owner=f"host-promoter:{step_id}",
                            workspace_root=cand_repo,
                            scope=tuple(Path(p) for p in step.allowlisted_paths),
                        )
                        revision, digest = grant.state_revision, grant.state_sha256

                        for rel_path, posix_rel, expected_sha, payload in validated_updates:
                            if payload is not None:
                                current_dir = project.project_root
                                for part in (
                                    "automation",
                                    "artifacts",
                                    task_id,
                                    "candidate",
                                    step.repository_id,
                                    *posix_rel.parts[:-1],
                                ):
                                    current_dir = checked_path(project.project_root, current_dir / part)
                                    current_dir.mkdir(exist_ok=True)
                            promote_candidate(
                                lease_mgr,
                                grant,
                                rel_path,
                                expected_sha256=expected_sha,
                                replacement=payload,
                                repo_id=step.repository_id,
                                expected_plan_sha256=plan_sha256,
                                require_executing_status=True,
                            )
                        # Atomically retarget back to staging scope for subsequent steps (CR-02)
                        grant = lease_mgr.retarget_lease(
                            task_id,
                            grant.lease_id,
                            grant.fencing_token,
                            owner=f"secure-executor:{plan.engine_mode}",
                            workspace_root=staging_root,
                            scope=(Path("."),),
                        )
                        revision, digest = grant.state_revision, grant.state_sha256

                completed.append(step_id)
                step_results.append({
                    "step_id": step_id,
                    "status": outcome.status,
                    "exit_code": outcome.exit_code,
                    "resolved_model_id": outcome.resolved_model_id,
                    "identity_verified": outcome.identity_verified,
                })
                state, revision, digest = store.update_state(
                    task_id,
                    {"current_step_id": step_id, "completed_steps": completed},
                    expected_revision=revision,
                    expected_sha256=digest,
                )

            # Successful execution NEVER marks COMPLETED directly — always transitions to WAITING_REVIEW.
            state, revision, digest = store.update_state(
                task_id,
                {"task_status": "WAITING_REVIEW", "review_status": "PENDING_HUMAN_ACCEPTANCE"},
                expected_revision=revision,
                expected_sha256=digest,
            )
            return (
                "WAITING_REVIEW",
                ("All DAG steps completed in verified OS sandbox; awaiting human acceptance.",),
                {
                    "completed_steps": completed,
                    "step_results": step_results,
                    "sandbox_proof_sha256": sandbox_cap.proof_sha256,
                    "fencing_token": grant.fencing_token,
                },
            )
        except (ArbitrationConflict, LeaseConflict, LeaseError, SandboxRequiredError, ExecutionBlocked) as exc:
            try:
                cur_state, cur_rev, cur_sha = store.read_state(task_id)
                if cur_state.get("task_status") in {"PLANNED", "APPROVED", "EXECUTING"}:
                    store.update_state(
                        task_id,
                        {"task_status": "BLOCKED", "blocked_reason": str(exc)},
                        expected_revision=cur_rev,
                        expected_sha256=cur_sha,
                    )
            except Exception:
                pass
            return "BLOCKED", (str(exc),), {}
        finally:
            for ticket in reversed(tickets):
                try:
                    arbiter.release(ticket)
                except Exception:
                    pass
            try:
                lease_mgr.release(task_id, grant.lease_id, grant.fencing_token)
            except Exception:
                pass


class TrustedRuntimeFactory:
    """Single host-owned factory that mints verified SecureGoalExecutor instances."""

    @staticmethod
    def create_executor(
        *,
        approval_provider: SignedApprovalProvider,
        sandbox_probe: Optional[PlatformSandboxProbe] = None,
        step_runner: Optional[StepRunner] = None,
        max_repair_rounds: int = 3,
        same_error_threshold: int = 2,
        track_a_roots: Sequence[Path] = (),
    ) -> SecureGoalExecutor:
        return SecureGoalExecutor(
            _host_token=_HOST_FACTORY_TOKEN,
            approval_provider=approval_provider,
            sandbox_probe=sandbox_probe,
            step_runner=step_runner,
            max_repair_rounds=max_repair_rounds,
            same_error_threshold=same_error_threshold,
            track_a_roots=track_a_roots,
        )
