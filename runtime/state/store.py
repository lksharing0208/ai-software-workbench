from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any, Mapping, Optional

from runtime.plan import ExecutionPlan
from runtime.state.paths import automation_root, checked_path
from runtime.state.lease import LeaseConflict, LeaseError, _atomic_write_json, _exclusive_lock, _read_json


_TASK_ID_RE = re.compile(r"^TASK-[0-9]{8}-[A-Z0-9-]+$")
_ALLOWED_PATCH_FIELDS = frozenset({
    "task_status", "current_step_id", "completed_steps", "blocked_reason",
    "approval_ref", "approved_at", "review_status", "last_error", "updated_by",
    "plan_sha256", "plan_revision", "plan_history", "baseline",
})
_TRANSITIONS = {
    "PLANNED": {"PLANNED", "APPROVED", "BLOCKED"},
    "APPROVED": {"PLANNED", "EXECUTING", "BLOCKED"},
    "EXECUTING": {"WAITING_REVIEW", "BLOCKED", "FAILED"},
    "WAITING_REVIEW": {"PLANNED", "EXECUTING", "COMPLETED", "BLOCKED"},
    "BLOCKED": {"PLANNED", "APPROVED", "FAILED"},
    "FAILED": {"PLANNED"},
    "COMPLETED": set(),
}


class RuntimeStateStore:
    """Create-only plan/state storage under automation/, isolated from assistant handoffs/."""

    def __init__(
        self,
        project_root: Path,
        state_root: Path = Path("automation/handoffs"),
        plan_root: Path = Path("automation/plans"),
    ) -> None:
        self.project_root = Path(project_root).resolve()
        try:
            self.state_root = automation_root(self.project_root, state_root, "handoffs")
            self.plan_root = automation_root(self.project_root, plan_root, "plans")
        except ValueError as exc:
            raise LeaseError(str(exc)) from exc

    def _lock_path(self) -> Path:
        try:
            automation_root(self.project_root, self.state_root, "handoffs")
            return checked_path(self.project_root, self.state_root / ".lease.lock")
        except ValueError as exc:
            raise LeaseError(str(exc)) from exc

    def _paths(self, task_id: str) -> tuple[Path, Path]:
        if not _TASK_ID_RE.fullmatch(task_id):
            raise LeaseError("task_id must match TASK-YYYYMMDD-TOPIC.")
        state_path = self.state_root / task_id / "state.json"
        plan_path = self.plan_root / task_id / "plan.json"
        try:
            automation_root(self.project_root, self.state_root, "handoffs")
            automation_root(self.project_root, self.plan_root, "plans")
            return checked_path(self.project_root, state_path), checked_path(self.project_root, plan_path)
        except ValueError as exc:
            raise LeaseError(str(exc)) from exc

    def create(self, plan: ExecutionPlan) -> tuple[dict[str, Any], int, str]:
        state_path, plan_path = self._paths(plan.task_id)
        self.state_root.mkdir(parents=True, exist_ok=True)
        plan_payload = plan.to_dict()
        state: dict[str, Any] = {
            "task_id": plan.task_id,
            "workflow": "AUTOMATED",
            "task_status": "PLANNED",
            "current_step_id": None,
            "completed_steps": [],
            "blocked_reason": None,
            "approval_ref": None,
            "review_status": "NOT_STARTED",
            "baseline": {item.repository_id: {"branch": item.branch, "sha": item.sha} for item in plan.repositories},
            "handoff": {"state_revision": 1, "lease_fencing_token": 0},
            "writer_lease": {"status": "free", "fencing_token": 0},
        }
        with _exclusive_lock(self._lock_path()):
            if state_path.exists() or plan_path.exists():
                raise LeaseConflict("Automation task already exists; create-only semantics prevent overwrite.")
            plan_raw = _atomic_write_json(plan_path, plan_payload)
            state["plan_sha256"] = hashlib.sha256(plan_raw).hexdigest()
            try:
                state_raw = _atomic_write_json(state_path, state)
            except BaseException:
                try:
                    plan_path.unlink()
                except OSError:
                    pass
                raise
        return state, 1, hashlib.sha256(state_raw).hexdigest()

    def read_plan(self, task_id: str) -> ExecutionPlan:
        state_path, plan_path = self._paths(task_id)
        value, plan_raw = _read_json(plan_path)
        state, _ = _read_json(state_path)
        expected_digest = state.get("plan_sha256")
        actual_digest = hashlib.sha256(plan_raw).hexdigest()
        if not expected_digest or expected_digest != actual_digest:
            raise LeaseError("Frozen plan SHA mismatch; plan tampering or drift detected.")
        return ExecutionPlan.from_dict(value)

    def read_state(self, task_id: str) -> tuple[dict[str, Any], int, str]:
        state_path, _ = self._paths(task_id)
        state, raw = _read_json(state_path)
        handoff = state.get("handoff")
        if not isinstance(handoff, dict) or not isinstance(handoff.get("state_revision"), int):
            raise LeaseError("Runtime state revision is missing or invalid.")
        return state, handoff["state_revision"], hashlib.sha256(raw).hexdigest()

    def update_state(
        self,
        task_id: str,
        patch: Mapping[str, Any],
        *,
        expected_revision: int,
        expected_sha256: str,
    ) -> tuple[dict[str, Any], int, str]:
        unknown = set(patch) - _ALLOWED_PATCH_FIELDS
        if unknown:
            raise LeaseError("Runtime state patch contains protected or unknown fields: " + ", ".join(sorted(unknown)))
        state_path, _ = self._paths(task_id)
        with _exclusive_lock(self._lock_path()):
            state, raw = _read_json(state_path)
            handoff = state.get("handoff") or {}
            revision = handoff.get("state_revision")
            digest = hashlib.sha256(raw).hexdigest()
            if revision != expected_revision or digest != expected_sha256:
                raise LeaseConflict("Runtime state CAS conflict.")
            if state.get("task_id") != task_id:
                raise LeaseError("Runtime state task_id mismatch.")
            if "task_status" in patch:
                current = state.get("task_status")
                target = patch["task_status"]
                if target not in _TRANSITIONS.get(current, set()):
                    raise LeaseError(f"Invalid task status transition: {current} -> {target}")
            if "completed_steps" in patch and (
                not isinstance(patch["completed_steps"], list)
                or any(not isinstance(item, str) for item in patch["completed_steps"])
            ):
                raise LeaseError("completed_steps must be a string array.")
            state.update(dict(patch))
            handoff["previous_state_sha"] = digest
            handoff["state_revision"] = revision + 1
            state["handoff"] = handoff
            state_raw = _atomic_write_json(state_path, state)
        return state, handoff["state_revision"], hashlib.sha256(state_raw).hexdigest()

    def refine_plan(
        self,
        new_plan: ExecutionPlan,
        *,
        feedback: str,
        expected_revision: int,
        expected_sha256: str,
    ) -> tuple[dict[str, Any], int, str]:
        """Freeze a new plan revision, archive prior plan, and invalidate prior approval/review."""
        if not feedback.strip():
            raise LeaseError("Refinement requires non-empty feedback.")
        state_path, plan_path = self._paths(new_plan.task_id)
        with _exclusive_lock(self._lock_path()):
            state, raw = _read_json(state_path)
            handoff = state.get("handoff") or {}
            revision = handoff.get("state_revision")
            digest = hashlib.sha256(raw).hexdigest()
            if revision != expected_revision or digest != expected_sha256:
                raise LeaseConflict("Runtime state CAS conflict during plan refine.")
            if state.get("task_status") in {"EXECUTING", "COMPLETED"}:
                raise LeaseConflict(f"Cannot refine task in status {state.get('task_status')}.")
            lease = state.get("writer_lease") or {}
            if lease.get("status") not in {"free", None}:
                raise LeaseConflict("Cannot refine task while writer lease is held.")

            # Block refine if unresolved promotion journal intents exist (CR-07)
            from runtime.state.promotion import PromotionJournal

            unresolved = PromotionJournal(self.project_root, new_plan.task_id).unresolved_intents()
            if unresolved:
                raise LeaseConflict(
                    f"Cannot refine task while unresolved promotion journal intent "
                    f"({unresolved[0]['journal_id']}) exists."
                )

            prev_plan_rev = int(state.get("plan_revision", 1))
            prev_plan_sha = state.get("plan_sha256")
            if plan_path.is_file():
                prev_obj, prev_raw = _read_json(plan_path)
                actual_prev_sha = hashlib.sha256(prev_raw).hexdigest()
                if not prev_plan_sha or actual_prev_sha != prev_plan_sha:
                    raise LeaseConflict(
                        "Frozen plan SHA mismatch during refine; plan tampering or drift detected."
                    )
                archive_path = checked_path(
                    self.project_root,
                    plan_path.parent / f"plan-v{prev_plan_rev}.json",
                )
                if not archive_path.exists():
                    _atomic_write_json(archive_path, prev_obj)

            next_plan_rev = prev_plan_rev + 1
            plan_payload = new_plan.to_dict()
            plan_payload["plan_revision"] = next_plan_rev
            plan_raw = _atomic_write_json(plan_path, plan_payload)
            new_plan_sha = hashlib.sha256(plan_raw).hexdigest()

            history = list(state.get("plan_history", []))
            history.append({
                "plan_revision": prev_plan_rev,
                "plan_sha256": prev_plan_sha,
                "feedback": feedback.strip(),
            })
            state.update({
                "task_status": "PLANNED",
                "plan_sha256": new_plan_sha,
                "plan_revision": next_plan_rev,
                "plan_history": history,
                "approval_ref": None,
                "review_status": "INVALIDATED_BY_REFINE",
                "completed_steps": [],
                "current_step_id": None,
                "blocked_reason": None,
                "baseline": {
                    item.repository_id: {"branch": item.branch, "sha": item.sha}
                    for item in new_plan.repositories
                },
            })
            handoff["previous_state_sha"] = digest
            handoff["state_revision"] = revision + 1
            state["handoff"] = handoff
            state_raw = _atomic_write_json(state_path, state)
        return state, handoff["state_revision"], hashlib.sha256(state_raw).hexdigest()
