from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import FrozenSet, Protocol, Tuple


@dataclass(frozen=True)
class RepositoryBaseline:
    repository_id: str
    path: Path
    branch: str
    sha: str
    allowed_paths: Tuple[str, ...] = ()

    def to_dict(self) -> dict:
        return {
            "repository_id": self.repository_id,
            "path": str(self.path.resolve()),
            "branch": self.branch,
            "sha": self.sha,
            "allowed_paths": list(self.allowed_paths),
        }


@dataclass(frozen=True)
class ProjectContext:
    project_id: str
    domain_id: str
    adapter_id: str
    project_root: Path
    planning_enabled: bool
    execution_enabled: bool
    repositories: Tuple[RepositoryBaseline, ...]
    allowed_actions: FrozenSet[str]
    forbidden_actions: FrozenSet[str]
    human_gates: Tuple[str, ...] = ()
    quality_gates: Tuple[str, ...] = ()
    require_independent_review: bool = True
    reviewer_must_exclude_all_artifact_authors: bool = True
    branch_policy: str = "main_only"
    state_root: str = "automation/handoffs"
    plan_root: str = "automation/plans"


class ProjectContextProvider(Protocol):
    def resolve(self, project_id: str) -> ProjectContext:
        """Resolve a trusted, reviewed project adapter; never accept raw user paths as policy."""
        ...
