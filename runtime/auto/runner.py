"""Track B entry point: python -m runtime.auto.runner {plan,goal,refine} ..."""

from __future__ import annotations

import argparse
import contextlib
import inspect
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from runtime.auto.arbiter import decision, error_signature, verdict
from runtime.auto.delivery_brief import brief
from runtime.auto.state import persist
from runtime.auto.workspace import (
    adapter,
    apply_edits,
    context_files,
    exclusive,
    freeze,
    gate,
    materialize,
    verify_tree,
)
from runtime.config import (
    Blocked,
    POLICY,
    ROOT,
    TASK,
    code_review_effort,
    design_review_route,
    design_route,
    digest,
    git,
    is_high_cost_call,
    require,
    route,
    write,
)
from runtime.tools.cli_bridge import invoke, models

VERDICT = ROOT / "templates/review-verdict.schema.json"


LEGACY_TRACK_BLOCKED = (
    "TRACK_B_LEGACY_DISABLED: main-only/state isolation and secure executor "
    "are not verified; use the independent Runtime plan-only path."
)


def _reject_legacy_track() -> None:
    """No configuration, environment variable or caller opt-in can reopen this entry."""
    raise Blocked(LEGACY_TRACK_BLOCKED)


def load(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def instructions(skill: str) -> str:
    return (ROOT / "skills" / skill / "SKILL.md").read_text(encoding="utf-8")


def _invoke_compat(
    fn: Any,
    engine: str,
    model: str,
    effort: str,
    text: str,
    stage: str,
    schema: Path | None = None,
    worktrees: dict[str, Path] | None = None,
) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    params = inspect.signature(fn).parameters
    if worktrees is not None and "worktrees" in params:
        return fn(engine, model, effort, text, stage, schema, worktrees=worktrees)
    return fn(engine, model, effort, text, stage, schema)


def auto_explore_spec(
    cfgpath: Path,
    cfg: dict[str, Any],
    task_id: str,
    goal_text: str,
    prior_plan: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Legacy Explorer is disabled before repository access or model calls."""
    _reject_legacy_track()
    repo_trees: dict[str, list[str]] = {}
    for alias, item in cfg["repos"].items():
        repo_root = (cfgpath.parent / item["path"]).resolve(strict=True)
        tracked = git(repo_root, "ls-files").splitlines()
        allowed = [
            f
            for f in tracked
            if any(
                f == p or f.startswith(p.rstrip("/") + "/") for p in item["allow"]
            )
        ]
        repo_trees[alias] = allowed[:400]
    prompt = (
        instructions("project-analysis")
        + "\nBuild a JSON scope object with keys: task_id, goal, risk_level (L1|L2|L3), "
        "files ({repo_alias: [editable_paths]}), context ({repo_alias: [readonly_paths]}). "
        "Only select files under the adapter allowlists.\n"
        + json.dumps(
            dict(
                task_id=task_id,
                goal=goal_text,
                allowlists={k: v["allow"] for k, v in cfg["repos"].items()},
                candidates=repo_trees,
                prior_files=prior_plan["files"] if prior_plan else None,
            ),
            ensure_ascii=False,
        )
    )
    payload, event = _invoke_compat(
        invoke, "codex", cfg["codex_model"], "medium", prompt, "EXPLORE"
    )
    require(payload is not None, event.get("failure", "EXPLORE failed"))
    payload["task_id"] = task_id
    if not payload.get("goal"):
        payload["goal"] = goal_text
    return payload


class Run:
    def __init__(
        self,
        task: Path,
        plan: dict[str, Any],
        cfg: dict[str, Any],
        trees: dict[str, Path],
        state: dict[str, Any],
    ):
        self.task, self.plan, self.cfg, self.trees, self.state = (
            task,
            plan,
            cfg,
            trees,
            state,
        )
        self.routes: dict[str, str] = {}

    def save(self, stage: str | None = None) -> None:
        _reject_legacy_track()
        if stage:
            self.state["auto_stage"] = stage
        persist(self.task, self.plan, self.state)

    def call(
        self,
        stage: str,
        engine: str,
        model: str,
        effort: str,
        text: str,
        schema: Path | None = None,
        worktrees: dict[str, Path] | None = None,
    ) -> tuple[dict[str, Any], str, list[str]]:
        self.save(stage)
        payload, event = _invoke_compat(
            invoke, engine, model, effort, text, stage, schema, worktrees=worktrees
        )
        self.state["calls"].append(event)
        self.save()
        require(payload is not None, event.get("failure", "CLI failed"))
        actual = event["runtime_model_id"]
        participants = event.get("participating_models") or ([actual] if actual else [])
        return payload, actual, participants

    def arbitrate(
        self,
        question: str,
        sources: Any,
        rescue: bool = False,
        design: bool = False,
    ) -> dict[str, Any]:
        s = self.state
        s["arbitrations"] += 1
        require(
            s["arbitrations"] <= POLICY["max_arbitrations_per_revision"],
            "arbitration limit",
        )
        stage_name = "RESCUE" if rescue else "ARBITER"
        result, actor, participants = self.call(
            stage_name,
            "codex",
            self.cfg["codex_model"],
            "xhigh",
            "Resolve this issue using the frozen goal and evidence. No code or permission changes. "
            "Return JSON with nonempty strings question, options, choice, reason.\n"
            + json.dumps([self.plan["goal"], sources, question], ensure_ascii=False),
        )
        decision(self.task / "auto-decisions.md", result, actor, stage=stage_name)
        target_set = "design_authors" if design else "authors"
        s[target_set] = sorted(set(s.get(target_set, [])) | set(participants))
        if rescue:
            s["code_authors"] = sorted(
                set(s.get("code_authors", [])) | set(participants)
            )
        else:
            s["policy_arbiters"] = sorted(
                set(s.get("policy_arbiters", [])) | set(participants)
            )
        return result

    def role(
        self,
        stage: str,
        engine: str,
        model: str,
        effort: str,
        text: str,
        sources: Any,
        schema: Path | None = None,
        worktrees: dict[str, Path] | None = None,
    ) -> tuple[dict[str, Any], str, list[str]]:
        while True:
            result, actor, participants = self.call(
                stage, engine, model, effort, text, schema, worktrees=worktrees
            )
            if not result.get("ambiguity"):
                return result, actor, participants
            ruling = self.arbitrate(
                result["ambiguity"], sources, design=stage == "DESIGN"
            )
            text += "\nBinding decision: " + json.dumps(ruling, ensure_ascii=False)

    def _select_code_reviewer(self, default_effort: str) -> tuple[str, str, str]:
        """Select an independent blind code reviewer across Codex and AGY pools."""
        authors = set(self.state.get("authors", []))
        code_authors = set(self.state.get("code_authors", []))
        codex_candidates = [
            self.cfg["codex_model"],
            *self.cfg.get("alternate_review_models", []),
        ]
        # 1. Prefer a Codex reviewer that did not participate in any role (including ARBITER/RESCUE).
        for candidate in codex_candidates:
            if candidate not in authors:
                return "codex", candidate, default_effort
        # 2. Cross-family fallback: independent AGY flagship reviewer (read-only --mode=plan) not in authors.
        for profile in ("Carbon", "Neon"):
            slug = self.routes.get(profile)
            if slug and slug not in authors and slug not in code_authors:
                return "agy", slug, "high"
        # 3. Last-resort Codex reviewer if it only answered requirement policy questions (never authored code/rescue).
        for candidate in codex_candidates:
            if candidate not in code_authors:
                return "codex", candidate, default_effort
        raise Blocked("no independent code reviewer available")

    def review(
        self,
        stage: str,
        engine: str,
        model: str,
        effort: str,
        prompt: str,
        sources: Any,
    ) -> tuple[dict[str, Any], str, set[str]]:
        prompt += (
            "\nFor unresolved requirements return BLOCKED with a finding (line >= 1) whose reason starts "
            "AMBIGUITY: followed by a concrete question (or populate the ambiguity string). "
            "Security or authorization blocks stay BLOCKED."
        )
        while True:
            active_engine, active_model, active_effort = engine, model, effort
            excluded_authors = (
                set(self.state.get("design_authors", []))
                if stage == "DESIGN_REVIEW"
                else set(self.state.get("authors", []))
            )
            if stage == "CODE_BLIND_REVIEW":
                active_engine, active_model, active_effort = self._select_code_reviewer(
                    effort
                )
                if active_model in excluded_authors:
                    # Matched via priority-3 (non-code arbiter); enforce exclusion against code_authors.
                    excluded_authors = set(self.state.get("code_authors", []))
            result, actor, _ = self.call(
                stage, active_engine, active_model, active_effort, prompt, VERDICT
            )
            questions = [
                f["reason"][10:].strip()
                for f in result.get("findings", [])
                if isinstance(f.get("reason"), str)
                and f["reason"].startswith("AMBIGUITY:")
            ]
            question = result.get("ambiguity")
            if not question and result.get("verdict") == "BLOCKED" and questions:
                question = "\n".join(questions)
            if not question:
                return result, actor, excluded_authors
            ruling = self.arbitrate(question, sources, design=stage == "DESIGN_REVIEW")
            prompt += "\nBinding decision: " + json.dumps(ruling, ensure_ascii=False)

    def design(self, sources: dict[str, Any]) -> str:
        base = json.dumps(
            [self.plan["goal"], self.plan["files"], sources], ensure_ascii=False
        )
        _, arch_effort = design_route(self.plan["risk_level"])
        rev_profile, rev_effort = design_review_route(self.plan["risk_level"])
        prompt = (
            instructions("design-detail")
            + '\nProduce JSON {"design":"implementation contract"} or {"ambiguity":"question"}.\n'
            + base
        )
        for attempt in range(POLICY["max_design_rounds"]):
            proposal, author, participants = self.role(
                "DESIGN",
                "codex",
                self.cfg["codex_model"],
                arch_effort,
                prompt,
                sources,
            )
            design_text = proposal.get("design")
            require(
                isinstance(design_text, str) and design_text.strip(), "missing design"
            )
            write(self.task / "artifacts/design.md", design_text)
            self.state["design_authors"] = sorted(
                set(self.state.get("design_authors", [])) | set(participants)
            )
            review_data, reviewer, excluded = self.review(
                "DESIGN_REVIEW",
                "agy",
                self.routes[rev_profile],
                rev_effort,
                instructions("design-review")
                + "\nOutput only JSON matching the schema (use line >= 1 for design findings).\n"
                + base
                + "\n"
                + design_text,
                sources,
            )
            status = verdict(review_data, excluded, reviewer)
            write(self.task / f"reviews/design-{attempt + 1}.json", review_data)
            if status == "PASS":
                decision(
                    self.task / "auto-decisions.md",
                    dict(
                        question="是否签发本轮设计",
                        options="签发或退回",
                        choice="AUTO_APPROVED",
                        reason="异构设计评审通过",
                    ),
                    reviewer,
                    stage="DESIGN_REVIEW",
                )
                return design_text
            require(status != "BLOCKED", "design review blocked")
            prompt += "\nDesign findings: " + json.dumps(
                review_data, ensure_ascii=False
            )
        raise Blocked("design review limit")

    def evidence(self, author: str) -> None:
        _reject_legacy_track()
        self.save("BUILD_HANDOFF")
        event = next(
            x for x in reversed(self.state["calls"]) if x["stage"] == "IMPLEMENT"
        )
        argv = [
            sys.executable,
            str(ROOT / "scripts/build_handoff.py"),
            "--task-id",
            self.plan["task_id"],
            "--auto-evidence",
            str(self.task),
            "--runtime-model-id",
            author,
            "--identity-verified",
            "--verified-at",
            event["verified_at"],
        ]
        for alias, tree in self.trees.items():
            argv.extend(
                (
                    "--repo",
                    f"{alias}={tree}",
                    "--auto-base",
                    alias + "=" + self.plan["repos"][alias]["sha"],
                )
            )
        subprocess.run(argv, check=True, timeout=90)

    def quality(self) -> dict[str, Any] | None:
        _reject_legacy_track()
        self.save("DETERMINISTIC_GATE")
        checks: list[dict[str, Any]] = []
        for alias, tree in self.trees.items():
            item = self.cfg["repos"][alias]
            tree_id = git(tree, "write-tree").strip()
            for argv in item["gates"]:
                try:
                    result = gate(tree, argv, item)
                except TimeoutError:
                    result = dict(
                        argv=argv,
                        exit_code=124,
                        elapsed_seconds=POLICY["gate_timeout_seconds"],
                        log="gate exceeded execution deadline",
                    )
                except (OSError, Blocked) as exc:
                    checks.append(
                        dict(
                            repo=alias,
                            tree=tree_id,
                            argv=argv,
                            exit_code=None,
                            log=f"gate infrastructure unavailable: {exc}",
                        )
                    )
                    self.state["checks"] = checks
                    self.save()
                    raise
                checks.append(dict(repo=alias, tree=tree_id, **result))
                self.state["checks"] = checks
                self.save()
                if result["exit_code"]:
                    return checks[-1]
        return None

    def develop(self, design_text: str, domain: str) -> None:
        _reject_legacy_track()
        s = self.state
        repair = ""
        attempt = 0
        use_native_worktrees = bool(self.cfg.get("agy_worktree_edit", False))
        while True:
            sources = context_files(self.trees, self.plan)
            profile, effort = route(self.plan["risk_level"], attempt)
            decisions_file = self.task / "auto-decisions.md"
            decisions_text = (
                decisions_file.read_text(encoding="utf-8")
                if decisions_file.exists()
                else ""
            )
            data = dict(
                goal=self.plan["goal"],
                design=design_text,
                scope=[
                    f"{a}/{f}"
                    for a, names in self.plan["files"].items()
                    for f in names
                ],
                sources=sources,
                repair=repair,
                decisions=decisions_text,
            )
            prompt = (
                instructions("code-implementation")
                + "\n"
                + domain
                + '\nReturn JSON {"edits":[{"repo":"alias","path":"path","content":"full replacement text or JSON null for deletion"}],'
                '"summary":"implemented feature and preview path"} or {"ambiguity":"question"}. '
                "If editing worktree files directly via edit_file/write_file, return {\"edits\":[],\"summary\":\"...\"}.\n"
                + json.dumps(data, ensure_ascii=False)
            )
            result, author, participants = self.role(
                "IMPLEMENT",
                "agy",
                self.routes[profile],
                effort,
                prompt,
                sources,
                worktrees=self.trees if use_native_worktrees else None,
            )
            s["authors"] = sorted(set(s.get("authors", [])) | set(participants))
            s["code_authors"] = sorted(
                set(s.get("code_authors", [])) | set(participants)
            )
            rolled_back: list[str] = []
            edits_payload = result.get("edits")
            changed = apply_edits(
                self.trees,
                self.plan,
                edits_payload,
                rolled_back_out=rolled_back,
            )
            s["calls"][-1]["changed_files"] = changed
            if rolled_back:
                s["calls"][-1]["rolled_back_out_of_whitelist"] = rolled_back
            require(
                isinstance(result.get("summary"), str),
                "implementation summary missing",
            )
            s["outcome"] = result["summary"]
            failure = self.quality()
            if failure:
                s["gate_failures"] += 1
                lines = failure["log"].splitlines()
                repair = "\n".join(
                    lines if len(lines) <= 60 else [*lines[:30], "...", *lines[-30:]]
                )
                signature = error_signature(failure["repo"], failure["argv"], repair)
                repeat = signature == s.get("last_error_signature")
                s["last_error_signature"] = signature
                write(self.task / "next-prompt.md", repair)
                require(
                    s["gate_failures"] < POLICY["max_gate_rounds"], "gate repair limit"
                )
                if repeat:
                    attempt = 1
                    repair += "\n" + json.dumps(
                        self.arbitrate(repair, sources, True), ensure_ascii=False
                    )
                else:
                    attempt += 1
                continue
            s["last_error_signature"] = None
            self.evidence(author)
            packet: dict[str, Any] = {
                p: (self.task / p).read_text(encoding="utf-8")
                for p in (
                    "artifacts/design.md",
                    "diff.patch",
                    "evidence-bundle.md",
                )
            }
            if decisions_file.exists():
                packet["auto-decisions.md"] = decisions_file.read_text(encoding="utf-8")
            packet["goal"] = self.plan["goal"]
            prompt = (
                (ROOT / ".codex/agents/reviewer.toml").read_text(encoding="utf-8")
                + "\n"
                + instructions("code-review")
                + "\n"
                + (
                    ROOT / "skills/code-review/references/security-checklist.md"
                ).read_text(encoding="utf-8")
                + "\nReturn the required verdict JSON. Evidence follows.\n"
                + json.dumps(packet, ensure_ascii=False)
            )
            review_effort = code_review_effort(self.plan["risk_level"], s["reviews"])
            review_data, reviewer, excluded = self.review(
                "CODE_BLIND_REVIEW",
                "codex",
                self.cfg["codex_model"],
                review_effort,
                prompt,
                packet,
            )
            status = verdict(review_data, excluded, reviewer)
            s["reviews"] += 1
            s["verdict"] = status
            write(self.task / f"reviews/code-{s['reviews']}.json", review_data)
            if status == "PASS":
                return
            require(status != "BLOCKED", "code review blocked")
            repair = json.dumps(review_data["findings"], ensure_ascii=False, indent=2)
            write(self.task / "next-prompt.md", repair)
            require(
                s["reviews"] <= POLICY["max_review_revisions"], "review revision limit"
            )
            attempt = max(1, attempt + 1)

    def deliver(self) -> None:
        _reject_legacy_track()
        s = self.state
        self.save("DELIVERY")
        for alias, tree in self.trees.items():
            expected = s["start_heads"][alias]
            verify_tree(tree, self.plan["working_branch"], expected)
            tree_id = git(tree, "write-tree").strip()
            checks = [x for x in s["checks"] if x["repo"] == alias]
            require(
                checks
                and all(x["tree"] == tree_id and x["exit_code"] == 0 for x in checks),
                "tested tree changed before delivery",
            )
            require(
                not git(tree, "diff", "--name-only")
                and not git(tree, "ls-files", "--others", "--exclude-standard"),
                "unreviewed worktree changes",
            )
            source = Path(self.cfg["repos"][alias]["source"])
            repo = self.plan["repos"][alias]
            require(
                git(source, "rev-parse", "refs/heads/" + repo["branch"]).strip()
                == repo["sha"],
                "baseline drift before delivery",
            )
            commit = expected
            if tree_id != git(tree, "rev-parse", expected + "^{tree}").strip():
                commit = git(
                    tree,
                    "commit-tree",
                    tree_id,
                    "-p",
                    expected,
                    "-m",
                    self.plan["task_id"] + " automated delivery",
                ).strip()
            ref = "refs/heads/auto/" + self.plan["task_id"]
            require(
                ref == "refs/heads/" + self.plan["working_branch"],
                "invalid delivery ref",
            )
            git(tree, "update-ref", ref, commit, expected)
            if commit != expected:
                git(tree, "reset", "--hard", commit)
            s["heads"][alias] = commit
            self.save()
        s["auto_status"] = "COMPLETED"

    def go(self) -> None:
        _reject_legacy_track()
        with contextlib.ExitStack() as leases:
            for alias, _ in sorted(self.trees.items()):
                source = Path(self.cfg["repos"][alias]["source"])
                common = git(
                    source, "rev-parse", "--path-format=absolute", "--git-common-dir"
                ).strip()
                leases.enter_context(exclusive(Path(common) / "auto-track.lock"))
            self.state["writer_lease"] = dict(
                status="held",
                pid=os.getpid(),
                scope=[
                    f"{a}/{f}"
                    for a, names in self.plan["files"].items()
                    for f in names
                ],
            )
            self.save("INIT_BRANCH")
            for alias, tree in self.trees.items():
                materialize(
                    alias,
                    Path(self.cfg["repos"][alias]["source"]),
                    tree,
                    self.plan,
                    self.state["previous_heads"].get(alias),
                )
            self.routes = models(self.task)
            domain = ""
            if self.cfg["domain"] != "generic":
                domain = (
                    ROOT / "verticals" / self.cfg["domain"] / "DOMAIN.md"
                ).read_text(encoding="utf-8")
            sources = context_files(self.trees, self.plan)
            design_text = self.design(dict(sources=sources, domain_rules=domain))
            self.develop(design_text, domain)
            self.deliver()


def run(args: argparse.Namespace) -> None:
    _reject_legacy_track()
    cfgpath = args.config.resolve(strict=True)
    cfg = adapter(cfgpath)
    task_id = args.task_id
    require(bool(TASK.fullmatch(task_id)), "invalid task ID")
    handoffs = cfgpath.parent / "handoffs"
    task = handoffs / task_id
    require(
        task.resolve() == task and handoffs.resolve() == handoffs, "unsafe task path"
    )
    with exclusive(handoffs / ".auto-locks" / (task_id + ".lock")):
        planpath = task / "auto-plan.json"
        statepath = task / "state.json"
        old: dict[str, Any] | None = None
        natural_text = getattr(args, "goal_text", None) or getattr(
            args, "feedback", None
        )
        if args.action in ("plan", "refine") or args.spec or natural_text:
            prior: dict[str, Any] | None = None
            if args.action == "refine":
                old = load(statepath)
                require(
                    old["auto_status"] == "COMPLETED",
                    "refine requires completed delivery",
                )
                prior = load(planpath)
                require(
                    digest(planpath.read_bytes()) == old["plan_sha256"]
                    and digest(cfgpath.read_bytes()) == prior["adapter_sha256"],
                    "refine contract drift",
                )
            else:
                require(
                    not task.exists(),
                    "existing handoff; use goal with task ID or refine",
                )
            if args.spec:
                spec = load(args.spec)
            else:
                require(
                    bool(natural_text and str(natural_text).strip()),
                    "scoped exploration input --spec or --goal/--feedback required",
                )
                combined_goal = (
                    f"{prior['goal']}\n增量修改要求：{natural_text}"
                    if prior
                    else str(natural_text)
                )
                spec = auto_explore_spec(cfgpath, cfg, task_id, combined_goal, prior)
            require(spec["task_id"] == task_id, "spec task mismatch")
            plan = freeze(cfgpath, spec, prior)
            if old:
                archive = task / "revisions" / str(old["revision"])
                archive.mkdir(parents=True, exist_ok=False)
                for name in (
                    "auto-plan.json",
                    "state.json",
                    "auto-decisions.md",
                    "reviews",
                    "artifacts",
                    "delivery-brief.md",
                    "next-prompt.md",
                    "diffs",
                    "diff.patch",
                    "evidence-bundle.md",
                ):
                    path = task / name
                    if path.exists():
                        if name in ("state.json", "auto-plan.json"):
                            shutil.copy2(path, archive / name)
                        else:
                            path.rename(archive / name)
            write(planpath, plan)
            state: dict[str, Any] = dict(
                task_id=task_id,
                execution_track="FULL_AUTO",
                auto_status="PLANNED",
                revision=old["revision"] + 1 if old else 1,
                plan_sha256=digest(planpath.read_bytes()),
                repos=plan["repos"],
                working_branch=plan["working_branch"],
                auto_stage="PLAN",
                calls=[],
                checks=[],
                authors=old.get("authors", []) if old else [],
                code_authors=old.get("code_authors", []) if old else [],
                policy_arbiters=old.get("policy_arbiters", []) if old else [],
                arbitrations=0,
                reviews=0,
                gate_failures=0,
                previous_heads=old["heads"] if old else {},
                heads={},
                writer_lease=dict(status="free"),
            )
            persist(task, plan, state)
            write(task / "next-prompt.md", f"/goal {task_id}\n")
            if args.action == "plan":
                print(planpath)
                return
        plan, state = load(planpath), load(statepath)
        require(
            state["auto_status"] == "PLANNED"
            and state["plan_sha256"] == digest(planpath.read_bytes()),
            "existing or interrupted run requires reconciliation",
        )
        require(plan["adapter_sha256"] == digest(cfgpath.read_bytes()), "adapter drift")
        for alias in plan["repos"]:
            cfg["repos"][alias]["source"] = str(
                (cfgpath.parent / cfg["repos"][alias]["path"]).resolve()
            )
        trees = {a: task / "worktrees" / a for a in plan["repos"]}
        state.update(
            auto_status="RUNNING",
            start_heads={
                a: state["previous_heads"].get(a, repo["sha"])
                for a, repo in plan["repos"].items()
            },
        )
        runner = Run(task, plan, cfg, trees, state)
        try:
            runner.go()
        except (
            ValueError,
            KeyError,
            TypeError,
            OSError,
            subprocess.SubprocessError,
        ) as exc:
            state.update(auto_status="BLOCKED", failure=str(exc)[:600])
            note = task / "next-prompt.md"
            write(
                note,
                f"阻断节点 {state['auto_stage']}。{state['failure']}\n"
                + (note.read_text(encoding="utf-8") if note.exists() else ""),
            )
        finally:
            state["writer_lease"] = {"status": "free"}
            calls = state["calls"]
            reviews_dir = task / "reviews"
            review_rejections = (
                sum(
                    1
                    for p in reviews_dir.glob("code-*.json")
                    if load(p)["verdict"] == "REVISE"
                )
                if reviews_dir.exists()
                else 0
            )
            observed_rejections = state["gate_failures"] + review_rejections
            state["metrics"] = dict(
                calls=len(calls),
                observed_deterministic_intercept=(
                    state["gate_failures"] / observed_rejections
                    if observed_rejections
                    else None
                ),
                high_cost_share=(
                    round(
                        sum(is_high_cost_call(e, runner.routes) for e in calls)
                        / len(calls),
                        4,
                    )
                    if calls
                    else None
                ),
                gate_failures_intercepted=state["gate_failures"],
            )
            runner.save()
        if state["auto_status"] == "COMPLETED":
            write(task / "next-prompt.md", f'/refine {task_id} "改进意见"\n')
        print(brief(task, plan, state))
        require(state["auto_status"] == "COMPLETED", state.get("failure", "incomplete"))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["plan", "goal", "refine"])
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--task-id", required=True)
    parser.add_argument("--spec", type=Path, help="explorer-produced JSON scope")
    parser.add_argument("--goal", dest="goal_text", help="natural-language requirement")
    parser.add_argument("--feedback", help="natural-language refine feedback")
    args = parser.parse_args()
    try:
        run(args)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(2, f"BLOCKED: {exc}\n")


if __name__ == "__main__":
    main()
