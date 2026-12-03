from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from typing import Iterable


@dataclass(frozen=True)
class SecretFinding:
    kind: str
    line: int
    value_sha256: str


_PATTERNS = (
    ("private_key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----")),
    ("authorization_header", re.compile(r"(?i)\bAuthorization\s*:\s*(?:Bearer|Basic)\s+[A-Za-z0-9._~+/=-]{12,}")),
    ("github_token", re.compile(r"\b(?:ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b")),
    ("provider_token", re.compile(r"\b(?:sk-[A-Za-z0-9_-]{20,}|xox[baprs]-[A-Za-z0-9-]{15,}|AKIA[A-Z0-9]{16})\b")),
    ("credential_assignment", re.compile(
        r"""(?i)\b(?:api[_-]?key|client[_-]?secret|access[_-]?token|refresh[_-]?token|token|password|passwd|secret)\b\s*[:=]\s*['"]?([A-Za-z0-9_./+=-]{12,})"""
    )),
    ("connection_password", re.compile(r"(?i)\b(?:password|pwd)\s*=\s*([^;,\s]{8,})")),
    ("credential_url", re.compile(r"\b[a-z][a-z0-9+.-]*://[^/\s:@]+:[^/\s@]+@")),
)


def scan_text(value: str) -> list[SecretFinding]:
    findings: list[SecretFinding] = []
    seen: set[tuple[str, int, str]] = set()
    for kind, pattern in _PATTERNS:
        for match in pattern.finditer(value):
            line = value.count("\n", 0, match.start()) + 1
            matched_value = match.group(1) if match.lastindex else match.group(0)
            digest = hashlib.sha256(matched_value.encode("utf-8", errors="replace")).hexdigest()
            key = (kind, line, digest)
            if key not in seen:
                seen.add(key)
                findings.append(SecretFinding(kind, line, digest))
    return sorted(findings, key=lambda item: (item.line, item.kind, item.value_sha256))


def redact_sensitive_text(value: str) -> str:
    result = value
    for _, pattern in _PATTERNS:
        result = pattern.sub("[REDACTED]", result)
    return result


def summarize_findings(findings: Iterable[SecretFinding]) -> str:
    items = list(findings)
    if not items:
        return "no sensitive content detected"
    kinds = sorted({item.kind for item in items})
    lines = sorted({item.line for item in items})
    return "sensitive content blocked; kinds=" + ",".join(kinds) + "; lines=" + ",".join(str(line) for line in lines)
