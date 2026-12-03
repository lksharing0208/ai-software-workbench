"""Plan freezing, exclusive worktree ownership, whitelist enforcement and isolated quality gates."""

from __future__ import annotations

import contextlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from runtime.config import (
    Blocked,
    POLICY,
    ROOT,
    TASK,
    clean_text,
    digest,
    file_at,
    git,
    graph,
    relative,
    require,
    safe_name,
    write,
)
from runtime.tools.cli_bridge import execute

GATE_DENY_CMD = re.compile(
    r"(?:^|/)(?:sudo|rm|dd|mkfs|shutdown|reboot|psql|mysql|redis-cli|scp|ssh|curl|wget)$",
    re.I,
)


def adapter(path: Path) -> dict[str, Any]:
    path = path.resolve(strict=True)
    cfg = json.loads(path.read_text(encoding="utf-8"))
    require(
        re.fullmatch(r"[a-zA-Z0-9._-]+", cfg["codex_model"]), "invalid Codex model ID"
    )
    require(cfg["domain"] in ("generic", "finance", "zhida"), "unknown vertical")
    require(cfg.get("environment") == "isolated-test", "test environment required")
    return cfg


def freeze(
    cfgpath: Path, spec: dict[str, Any], prior: dict[str, Any] | None = None
) -> dict[str, Any]:
    cfg = adapter(cfgpath)
    task = spec["task_id"]
    require(
        TASK.fullmatch(task) and spec["risk_level"] in ("L1", "L2", "L3"),
        "invalid task or risk",
    )
    require(
        spec["goal"].strip() and spec.get("files") and any(spec["files"].values()),
        "empty goal or scope",
    )
    all_aliases = list(dict.fromkeys([*(prior["repos"].keys() if prior else []), *spec["files"].keys()]))
    repos: dict[str, dict[str, str]] = {}
    gates: dict[str, list[list[str]]] = {}
    files_map: dict[str, list[str]] = {}

    for alias in all_aliases:
        safe_name(alias)
        require(alias in cfg["repos"], "unknown repository alias: " + alias)
        item = cfg["repos"][alias]
        repo = (cfgpath.parent / item["path"]).resolve(strict=True)
        require(
            Path(git(repo, "rev-parse", "--show-toplevel").strip()).resolve() == repo,
            "not repository root",
        )
        files = spec["files"].get(alias, [])
        require(
            isinstance(files, list) and len(files) == len(set(files)),
            "invalid file list",
        )
        for name in [*files, *spec.get("context", {}).get(alias, [])]:
            relative(name)
        for name in files:
            require(
                any(
                    name == prefix or name.startswith(prefix.rstrip("/") + "/")
                    for prefix in item["allow"]
                ),
                "file outside adapter allowlist: " + name,
            )
        branch = item.get("branch", "main")
        require(branch in ("main", "master"), "unsupported baseline branch")
        sha = git(
            repo, "rev-parse", "--verify", f"refs/heads/{branch}^{{commit}}"
        ).strip()
        if prior and alias in prior["repos"]:
            require(prior["repos"][alias]["sha"] == sha, "refine baseline drift")
        url = git(repo, "remote", "get-url", "origin").strip()
        require(
            url == item["url"] and not re.search(r"https?://[^/]+@", url),
            "origin mismatch or credentials in URL",
        )
        repos[alias] = dict(url=url, branch=branch, sha=sha)
        gates[alias] = item["gates"]
        files_map[alias] = files
        require(
            gates[alias]
            and all(
                isinstance(cmd, list)
                and cmd
                and all(isinstance(arg, str) and arg for arg in cmd)
                for cmd in gates[alias]
            ),
            "missing gate argv",
        )
    require(set(spec.get("context", {})) <= repos.keys(), "unknown context repository")
    require(
        len({(cfgpath.parent / cfg["repos"][a]["path"]).resolve() for a in repos})
        == len(repos),
        "duplicate repository path",
    )
    plan = dict(
        task_id=task,
        execution_track="FULL_AUTO",
        working_branch="auto/" + task,
        risk_level=spec["risk_level"],
        goal=spec["goal"],
        repos=repos,
        files=files_map,
        context=spec.get("context", {}),
        adapter_sha256=digest(cfgpath.read_bytes()),
        steps=graph(spec["risk_level"], files_map, gates),
    )
    Draft202012Validator(
        json.loads((ROOT / "templates/auto-plan.schema.json").read_text(encoding="utf-8"))
    ).validate(plan)
    return plan


@contextlib.contextmanager
def exclusive(path: Path):
    """Kernel releases advisory lock on process death. Lock file remains stable."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+b") as f:
        try:
            if os.name == "nt":
                import msvcrt

                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise Blocked("writer_lease busy: " + str(path)) from exc
        yield


def materialize(
    alias: str, source: Path, tree: Path, plan: dict[str, Any], previous: str | None
) -> None:
    repo = plan["repos"][alias]
    require(
        git(source, "rev-parse", "refs/heads/" + repo["branch"]).strip() == repo["sha"],
        "baseline drift: " + alias,
    )
    branch = plan["working_branch"]
    if previous is None:
        require(not tree.exists(), "existing worktree requires reconciliation")
        tree.parent.mkdir(parents=True, exist_ok=True)
        git(source, "worktree", "add", "-b", branch, str(tree), repo["sha"])
    expected = previous or repo["sha"]
    verify_tree(tree, branch, expected)
    require(
        not git(tree, "status", "--porcelain", "--untracked-files=all"),
        "dirty worktree at entry",
    )


def verify_tree(tree: Path, branch: str, head: str) -> None:
    require(
        git(tree, "symbolic-ref", "--short", "HEAD").strip() == branch
        and git(tree, "rev-parse", "HEAD").strip() == head,
        "task branch or HEAD drift",
    )


def context_files(trees: dict[str, Path], plan: dict[str, Any]) -> dict[str, str | None]:
    sources: dict[str, str | None] = {}
    for alias, tree in trees.items():
        for name in sorted(set(plan["context"].get(alias, []) + plan["files"].get(alias, []))):
            path = file_at(tree, name)
            if path.exists():
                require(
                    path.stat().st_size <= POLICY["max_file_bytes"],
                    "oversize context file",
                )
                sources[alias + "/" + name] = clean_text(
                    path.read_text(encoding="utf-8")
                )
            else:
                require(name in plan["files"].get(alias, []), "missing frozen context: " + name)
                sources[alias + "/" + name] = None
    return sources


def _rollback_path(tree: Path, rel_name: str) -> None:
    tracked = bool(
        git(tree, "--literal-pathspecs", "ls-files", "--", rel_name).strip()
    )
    target = tree / rel_name
    if tracked:
        git(tree, "--literal-pathspecs", "checkout", "HEAD", "--", rel_name)
    elif target.is_symlink() or target.is_file():
        target.unlink()
    elif target.is_dir():
        shutil.rmtree(target)


def apply_edits(
    trees: dict[str, Path],
    plan: dict[str, Any],
    edits: list[dict[str, Any]] | None = None,
    violation_policy: str | None = None,
    rolled_back_out: list[str] | None = None,
) -> int:
    """Apply structured edits and/or reconcile direct worktree edits against file_whitelist."""
    policy_mode = violation_policy or POLICY.get("whitelist_violation_policy", "block")
    before_trees = {
        alias: git(tree, "write-tree").strip() for alias, tree in trees.items()
    }
    pending: dict[Path, str | None] = {}
    if edits is not None:
        require(isinstance(edits, list), "invalid edits payload")
        for edit in edits:
            alias, name, value = edit["repo"], edit["path"], edit["content"]
            require(
                alias in trees and name in plan["files"].get(alias, []),
                "edit outside file whitelist",
            )
            path = file_at(trees[alias], name)
            require(
                path not in pending and (value is None or isinstance(value, str)),
                "invalid or duplicate edit",
            )
            if value is not None:
                require(
                    len(clean_text(value).encode("utf-8")) <= POLICY["max_file_bytes"],
                    "oversize edit",
                )
            pending[path] = value

    changed = 0
    for path, value in pending.items():
        before = path.read_text(encoding="utf-8") if path.exists() else None
        if before == value:
            continue
        if value is None:
            if path.exists():
                path.unlink()
                changed += 1
        else:
            mode = path.stat().st_mode & 0o777 if path.exists() else 0o644
            write(path, value)
            path.chmod(mode)
            changed += 1

    direct_changed = 0
    for alias, tree in trees.items():
        allowed_paths = set(plan["files"].get(alias, []))
        changed_names = set(
            filter(
                None,
                (
                    git(tree, "diff", "--name-only", "--no-renames", "-z", "HEAD")
                    + git(tree, "ls-files", "--others", "--exclude-standard", "-z")
                ).split("\x00"),
            )
        )
        out_of_scope = sorted(changed_names - allowed_paths)
        if out_of_scope:
            if policy_mode == "rollback":
                for bad in out_of_scope:
                    _rollback_path(tree, bad)
                    if rolled_back_out is not None:
                        rolled_back_out.append(f"{alias}/{bad}")
                changed_names -= set(out_of_scope)
            else:
                raise Blocked(
                    "worktree contains out-of-scope changes: "
                    + ", ".join(f"{alias}/{x}" for x in out_of_scope)
                )
        for name in sorted(changed_names):
            dest = file_at(tree, name)
            if dest.exists():
                clean_text(dest.read_text(encoding="utf-8"))
        if changed_names:
            git(tree, "--literal-pathspecs", "add", "-A", "--", *sorted(changed_names))
            direct_changed += len(changed_names)
        for path, value in pending.items():
            if value is not None and tree in path.parents:
                name = path.relative_to(tree).as_posix()
                require(
                    git(tree, "--literal-pathspecs", "ls-files", "--", name).strip()
                    == name,
                    "edit absent from staged tree: " + name,
                )

    total_changed = changed or direct_changed
    require(total_changed > 0, "NO_OP")
    require(
        any(
            git(tree, "write-tree").strip() != before_trees[a]
            for a, tree in trees.items()
        ),
        "NO_OP: unchanged index",
    )
    return total_changed


def _link_readonly_deps(tree: Path, source: Path, item: dict[str, Any]) -> None:
    for dep in item.get("readonly_deps", []):
        require(
            isinstance(dep, str) and dep in (".venv", "node_modules", "vendor"),
            f"unsupported readonly_dep: {dep}",
        )
        origin_dep = (tree / dep).resolve()
        if origin_dep.exists() and not (source / dep).exists():
            os.symlink(origin_dep, source / dep, target_is_directory=True)


def gate(tree: Path, argv: list[str], item: dict[str, Any]) -> dict[str, Any]:
    """Run the staged tree in a disposable filesystem, without host credentials or network."""
    timeout = POLICY["gate_timeout_seconds"]
    require(bool(argv) and not GATE_DENY_CMD.search(argv[0]), "denied gate executable")
    if argv[0] == "git":
        require(
            len(argv) > 1 and argv[1] not in ("push", "merge", "rebase", "reset", "clean"),
            "denied git gate subcommand",
        )
    backend = item.get("gate_backend")
    if not backend:
        image = item.get("gate_image", "")
        backend = (
            "docker"
            if re.fullmatch(r"[\w./:-]+@sha256:[a-f0-9]{64}", image)
            else "local-isolated"
        )

    with tempfile.TemporaryDirectory(prefix="auto-gate-") as tmp:
        scratch = Path(tmp).resolve()
        source = scratch / "src"
        source.mkdir()
        git(tree, "checkout-index", "--all", "--prefix=" + str(source) + "/")

        if backend == "macos-seatbelt":
            require(sys.platform == "darwin", "macOS gate backend unavailable")
            _link_readonly_deps(tree, source, item)
            extra_ro = [
                str(Path(p).resolve())
                for p in item.get("readonly_paths", [])
                if Path(p).exists()
            ]
            for dep in item.get("readonly_deps", []):
                if (tree / dep).exists():
                    extra_ro.append(str((tree / dep).resolve()))
            ro_clauses = " ".join(f"(subpath {json.dumps(p)})" for p in extra_ro)
            profile = (
                "(version 1)(deny default)(allow process-fork process-exec sysctl-read)"
                '(allow file-read* (subpath "/usr") (subpath "/bin") (subpath "/sbin")'
                ' (subpath "/opt/homebrew") (subpath "/Library") (subpath "/System")'
                f" {ro_clauses}"
                ' (literal "/dev/null") (literal "/dev/urandom") (literal "/"))'
                "(allow file-read* file-write* (subpath "
                + json.dumps(str(scratch))
                + "))"
                '(allow file-write* (literal "/dev/null"))'
            )
            cmd = ["/usr/bin/sandbox-exec", "-p", profile, *argv]
            env = dict(
                PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin",
                HOME=str(scratch),
                TMPDIR=str(scratch),
                LANG="en_US.UTF-8",
                CI="1",
                PYTHONDONTWRITEBYTECODE="1",
                DATABASE_URL="sqlite:///:memory:",
            )
        elif backend == "local-isolated":
            _link_readonly_deps(tree, source, item)
            cmd = list(argv)
            path_entries = [
                str((source / ".venv" / ("Scripts" if os.name == "nt" else "bin"))),
                str((source / "node_modules" / ".bin")),
                os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"),
            ]
            env = dict(
                PATH=os.pathsep.join(path_entries),
                HOME=str(scratch),
                USERPROFILE=str(scratch),
                TMPDIR=str(scratch),
                TEMP=str(scratch),
                TMP=str(scratch),
                LANG=os.environ.get("LANG", "en_US.UTF-8"),
                CI="1",
                GIT_TERMINAL_PROMPT="0",
                PYTHONDONTWRITEBYTECODE="1",
                DATABASE_URL="sqlite:///:memory:",
            )
            if os.name == "nt" and "SYSTEMROOT" in os.environ:
                env["SYSTEMROOT"] = os.environ["SYSTEMROOT"]
        elif backend == "docker":
            image = item.get("gate_image", "")
            require(
                re.fullmatch(r"[\w./:-]+@sha256:[a-f0-9]{64}", image),
                "pinned offline gate image required",
            )
            require("," not in str(source), "unsupported bind mount path")
            container = "auto-gate-" + uuid.uuid4().hex
            cmd = [
                "docker",
                "run",
                "--name",
                container,
                "--rm",
                "--pull=never",
                "--network=none",
                "--read-only",
                "--cap-drop=ALL",
                "--security-opt=no-new-privileges",
                "--pids-limit=256",
                "--memory=2g",
                "--cpus=2",
                "--tmpfs",
                "/tmp",
                "--env",
                "HOME=/tmp",
                "--env",
                "DATABASE_URL=sqlite:///:memory:",
                "--mount",
                f"type=bind,source={source},target=/src",
                "--workdir",
                "/src",
                "--entrypoint",
                argv[0],
                image,
                *argv[1:],
            ]
            env = None
        else:
            raise Blocked(f"unknown gate_backend: {backend}")

        try:
            rc, out, err, elapsed = execute(cmd, source, timeout, env=env)
        finally:
            if cmd[0] == "docker":
                subprocess.run(
                    ["docker", "rm", "-f", container], capture_output=True, timeout=30
                )
        if cmd[0] == "docker" and rc in (125, 126, 127):
            raise Blocked(
                "container or gate executable unavailable (exit " + str(rc) + ")"
            )
        return dict(
            argv=argv,
            exit_code=rc,
            elapsed_seconds=elapsed,
            log=clean_text((out + "\n" + err)[-32000:]),
        )
