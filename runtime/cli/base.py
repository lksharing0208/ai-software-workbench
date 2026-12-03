from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from typing import FrozenSet, Optional, Sequence


_VERSION_RE = re.compile(r"(\d+)\.(\d+)\.(\d+)")


@dataclass(frozen=True)
class CliCapabilities:
    engine: str
    executable: Optional[str]
    version: Optional[str]
    available: bool
    supported_flags: FrozenSet[str]
    sandbox_status: str = "UNKNOWN"
    auto_mode_status: str = "UNKNOWN"
    reasons: tuple[str, ...] = ()

    def supports(self, *flags: str) -> bool:
        return all(flag in self.supported_flags for flag in flags)


def parse_version(value: str) -> Optional[tuple[int, int, int]]:
    match = _VERSION_RE.search(value or "")
    if not match:
        return None
    return tuple(int(part) for part in match.groups())


def version_at_least(value: str, minimum: tuple[int, int, int]) -> bool:
    parsed = parse_version(value)
    return parsed is not None and parsed >= minimum


def read_cli_text(executable: str, args: Sequence[str], timeout_seconds: float = 10.0) -> tuple[int, str]:
    try:
        result = subprocess.run(
            [executable, *args],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_seconds,
            check=False,
            shell=False,
        )
        return result.returncode, (result.stdout or "") + "\n" + (result.stderr or "")
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 127, f"{type(exc).__name__}: {exc}"


def extract_flags(help_text: str) -> FrozenSet[str]:
    return frozenset(re.findall(r"(?<![\w-])--[a-z][a-z0-9-]*", help_text or ""))
