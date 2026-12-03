#!/usr/bin/env python3
"""Apply an explicit compare-and-swap handoff state patch."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from handoff_state import patch_state


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="CAS update for an existing handoff state")
    parser.add_argument("--project-root", default=".")
    parser.add_argument("--handoff-root", default="handoffs", help="State namespace relative to project root")
    parser.add_argument("--task-id", required=True)
    parser.add_argument("--patch-file", required=True, help="UTF-8 JSON object with an explicit field-level patch")
    parser.add_argument("--expected-state-revision", type=int, required=True)
    parser.add_argument("--expected-state-sha", required=True)
    parser.add_argument("--expected-active-task-id", default=None,
                        help="Required with --activate or --clear-active-task; use 'none' for an empty pointer")
    parser.add_argument("--activate", action="store_true")
    parser.add_argument("--clear-active-task", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.activate and args.clear_active_task:
        raise SystemExit("--activate and --clear-active-task are mutually exclusive")
    if (args.activate or args.clear_active_task) and args.expected_active_task_id is None:
        raise SystemExit("ACTIVE_TASK changes require --expected-active-task-id (use 'none' when empty)")
    patch = json.loads(Path(args.patch_file).read_text(encoding="utf-8"))
    expected_active = ...
    new_active = ...
    if args.activate or args.clear_active_task:
        expected_active = None if args.expected_active_task_id.lower() == "none" else args.expected_active_task_id
        new_active = None if args.clear_active_task else args.task_id
    state, new_sha = patch_state(
        Path(args.project_root).resolve(), args.task_id, patch,
        expected_state_revision=args.expected_state_revision,
        expected_state_sha=args.expected_state_sha,
        expected_active_task_id=expected_active,
        new_active_task_id=new_active,
        handoff_root=Path(args.handoff_root),
    )
    print(f"[OK] State revision: {state['handoff']['state_revision']}")
    print(f"[OK] State SHA-256: {new_sha}")
    if args.activate or args.clear_active_task:
        print("[OK] ACTIVE_TASK compare-and-swap completed")


if __name__ == "__main__":
    main()
