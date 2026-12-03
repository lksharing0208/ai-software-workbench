"""Evidence-bound decisions and strict independent verdicts."""

from __future__ import annotations

import datetime as dt
import json
import re
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from runtime.config import ROOT, digest, require, write


def verdict(data: dict[str, Any], author_ids: set[str] | list[str], reviewer_id: str) -> str:
    schema = json.loads(
        (ROOT / "templates/review-verdict.schema.json").read_text(encoding="utf-8")
    )
    errors = list(Draft202012Validator(schema).iter_errors(data))
    require(
        not errors,
        "invalid structured verdict: " + (errors[0].json_path if errors else ""),
    )
    require(
        bool(reviewer_id) and reviewer_id not in set(author_ids),
        "reviewer overlaps an author",
    )
    for severity in ("P0", "P1"):
        require(
            data[severity.lower() + "_count"]
            == sum(x["severity"] == severity for x in data["findings"]),
            "inconsistent finding counts",
        )
    require(
        data["verdict"] != "PASS" or data["p0_count"] + data["p1_count"] == 0,
        "PASS with unresolved P0/P1",
    )
    return data["verdict"]


def decision(path: Path, result: dict[str, Any], actor: str, stage: str = "ARBITER") -> None:
    fields = ("question", "options", "choice", "reason")
    require(
        all(isinstance(result.get(k), str) and result[k].strip() for k in fields),
        "incomplete arbitration decision",
    )
    timestamp = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    prior = path.read_text(encoding="utf-8") if path.exists() else "# AI 自主拍板清单\n"
    entry = (
        f"\n## [{stage}] {timestamp}\n"
        + "\n".join(f"- {k}: {result[k].strip()}" for k in fields)
        + f"\n- model: {actor}\n"
    )
    write(path, prior + entry)


def error_signature(repo: str, argv: list[str], log: str) -> str:
    stable = re.sub(
        r"0x[0-9a-fA-F]+|\b\d+(?:\.\d+)?(?:ms|s)\b|/tmp/[^ /\n]+|/var/folders/[^ /\n]+",
        "<variable>",
        log,
    )
    return digest(json.dumps([repo, argv, stable.strip()], ensure_ascii=False))
