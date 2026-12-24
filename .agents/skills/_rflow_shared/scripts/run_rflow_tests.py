from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path
import re
import subprocess
import sys
import time
import uuid


REPO_ROOT = Path(__file__).resolve().parents[4]
SKILLS_ROOT = REPO_ROOT / ".agents/skills"
SUBPROCESS_FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0)
TEST_COUNT_PATTERN = re.compile(r"\bRan\s+(\d+)\s+tests?\b")

# Only relative ordering matters. Unknown files follow these measured long suites.
DURATION_HINTS = {
    ".agents/skills/rexecplan/tests/test_execution_architecture.py": 35.0,
    ".agents/skills/reditjson/tests/test_reditjson_worker.py": 17.5,
    ".agents/skills/rexecbatch/tests/test_independent_batch_architecture.py": 17.0,
    ".agents/skills/_rflow_bench/tests/test_controller_machinery.py": 14.0,
    ".agents/skills/rexec/tests/test_direct_execution_flow.py": 4.0,
    ".agents/skills/rexecplan/tests/test_worktree_lifecycle.py": 3.8,
    ".agents/skills/rplan/tests/test_lifecycle_planning_contract.py": 3.2,
    ".agents/skills/rstate/tests/test_state_semantics.py": 2.9,
    ".agents/skills/rplan/tests/test_direct_routing.py": 2.0,
}

TEST_PATHS = {
    "bench_controller": ".agents/skills/_rflow_bench/tests/test_controller_machinery.py",
    "bench_routing": ".agents/skills/_rflow_bench/tests/test_routing_cases.py",
    "bench_static": ".agents/skills/_rflow_bench/tests/test_suite_static.py",
    "library": ".agents/skills/_rflow_shared/tests/test_library.py",
    "project": ".agents/skills/rinitproject/tests/test_project_definition.py",
    "handoff": ".agents/skills/_rflow_shared/tests/test_finalized_task_definition_flow.py",
    "speckit": ".agents/skills/_rflow_shared/tests/test_speckit.py",
    "check_evidence": ".agents/skills/_rflow_shared/tests/test_check_evidence.py",
    "shared_flowspec": ".agents/skills/_rflow_shared/tests/test_flowspec_wave_architecture.py",
    "shared_pain": ".agents/skills/_rflow_shared/tests/test_pain_store_system.py",
    "shared_infrastructure": ".agents/skills/_rflow_shared/tests/test_rflow_test_infrastructure.py",
    "shared_timestamp": ".agents/skills/_rflow_shared/tests/test_rflow_timestamp.py",
    "shared_phase_selection": ".agents/skills/_rflow_shared/tests/test_phase_gate_selection.py",
    "shared_phase_semantics": ".agents/skills/_rflow_shared/tests/test_phase_gate_semantics.py",
    "shared_progressive": ".agents/skills/_rflow_shared/tests/test_progressive_disclosure.py",
    "shared_rule": ".agents/skills/_rflow_shared/tests/test_rule_ownership.py",
    "reditjson": ".agents/skills/reditjson/tests/test_reditjson.py",
    "reditjson_worker": ".agents/skills/reditjson/tests/test_reditjson_worker.py",
    "rexec": ".agents/skills/rexec/tests/test_direct_execution_flow.py",
    "rfinalize": ".agents/skills/rfinalize/tests/test_delegation_modes.py",
    "rrefine": ".agents/skills/rrefine/tests/test_rrefine_contract.py",
    "rexecbatch": ".agents/skills/rexecbatch/tests/test_independent_batch_architecture.py",
    "rexecplan": ".agents/skills/rexecplan/tests/test_execution_architecture.py",
    "worktree": ".agents/skills/rexecplan/tests/test_worktree_lifecycle.py",
    "rplan_direct": ".agents/skills/rplan/tests/test_direct_routing.py",
    "rplan_independence": ".agents/skills/rplan/tests/test_independence_architecture.py",
    "rplan_lifecycle": ".agents/skills/rplan/tests/test_lifecycle_planning_contract.py",
    "rstate": ".agents/skills/rstate/tests/test_state_semantics.py",
}

GENERIC_SKILL_DOCUMENT_TESTS = {
    TEST_PATHS["shared_phase_selection"],
    TEST_PATHS["shared_progressive"],
    TEST_PATHS["shared_rule"],
}

KNOWN_RFLOW_SKILLS = {
    "rbench",
    "rclarify",
    "rcreate",
    "rcreatebatch",
    "reditjson",
    "rexec",
    "rexecbatch",
    "rexecplan",
    "rexecspecs",
    "rfinalize",
    "rrefine",
    "rinitproject",
    "rinitrepo",
    "rconfigrepo",
    "rplan",
    "rplanspecs",
    "rreview",
    "rsavefinal",
    "rsimplify",
    "rstate",
    "rverify",
}

SKILL_DOCUMENT_IMPACTS = {
    "rbench": {TEST_PATHS["bench_static"]},
    "reditjson": set(),
    "rexec": {
        TEST_PATHS["bench_controller"],
        TEST_PATHS["bench_routing"],
        TEST_PATHS["rexec"],
    },
    "rexecbatch": {
        TEST_PATHS["shared_flowspec"],
        TEST_PATHS["speckit"],
        TEST_PATHS["rexecbatch"],
        TEST_PATHS["rexecplan"],
    },
    "rexecplan": {
        TEST_PATHS["shared_pain"],
        TEST_PATHS["rexecbatch"],
        TEST_PATHS["rexecplan"],
    },
    "rfinalize": {TEST_PATHS["rfinalize"]},
    "rrefine": {TEST_PATHS["rrefine"]},
    "rplan": {
        TEST_PATHS["shared_phase_selection"],
        TEST_PATHS["shared_phase_semantics"],
        TEST_PATHS["rplan_direct"],
        TEST_PATHS["rplan_independence"],
        TEST_PATHS["rplan_lifecycle"],
    },
    "rinitproject": {TEST_PATHS["project"], TEST_PATHS["handoff"], TEST_PATHS["library"]},
    "rstate": {TEST_PATHS["rstate"], TEST_PATHS["project"]},
}

SKILL_SCRIPT_IMPACTS = {
    "reditjson": {
        TEST_PATHS["bench_controller"],
        TEST_PATHS["reditjson"],
        TEST_PATHS["reditjson_worker"],
    },
    "rexec": {
        TEST_PATHS["bench_controller"],
        TEST_PATHS["bench_routing"],
        TEST_PATHS["rexec"],
    },
    "rexecbatch": {
        TEST_PATHS["shared_flowspec"],
        TEST_PATHS["speckit"],
        TEST_PATHS["rexecbatch"],
        TEST_PATHS["rplan_independence"],
    },
    "rexecplan": {
        TEST_PATHS["rexecbatch"],
        TEST_PATHS["rexecplan"],
        TEST_PATHS["worktree"],
        TEST_PATHS["rstate"],
    },
    "rplan": {
        TEST_PATHS["bench_controller"],
        TEST_PATHS["bench_routing"],
        TEST_PATHS["bench_static"],
        TEST_PATHS["shared_flowspec"],
        TEST_PATHS["speckit"],
        TEST_PATHS["shared_phase_selection"],
        TEST_PATHS["shared_phase_semantics"],
        TEST_PATHS["rexecbatch"],
        TEST_PATHS["rplan_direct"],
        TEST_PATHS["rplan_independence"],
        TEST_PATHS["rplan_lifecycle"],
    },
    "rstate": {TEST_PATHS["rstate"]},
}

SHARED_SCRIPT_IMPACTS = {
    **{name: {TEST_PATHS["library"], TEST_PATHS["speckit"], TEST_PATHS["shared_flowspec"]}
       for name in ("speckit.py", "spec_execution.py", "speckit_provider.py", "library.py", "library_text.py",
                    "library_change.py", "library_identity.py", "engineering.py")},
    "execution_runtime.py": {
        TEST_PATHS["check_evidence"],
        TEST_PATHS["rexec"],
        TEST_PATHS["worktree"],
        TEST_PATHS["bench_controller"],
        TEST_PATHS["shared_pain"],
        TEST_PATHS["shared_rule"],
        TEST_PATHS["reditjson"],
        TEST_PATHS["reditjson_worker"],
        TEST_PATHS["rexecbatch"],
        TEST_PATHS["rexecplan"],
        TEST_PATHS["rstate"],
    },
    "json_schema_registry.py": {
        TEST_PATHS["bench_controller"],
        TEST_PATHS["bench_routing"],
        TEST_PATHS["shared_phase_semantics"],
        TEST_PATHS["shared_rule"],
        TEST_PATHS["shared_timestamp"],
        TEST_PATHS["reditjson"],
        TEST_PATHS["reditjson_worker"],
        TEST_PATHS["rexecbatch"],
        TEST_PATHS["rexecplan"],
        TEST_PATHS["rplan_direct"],
        TEST_PATHS["rplan_independence"],
        TEST_PATHS["rplan_lifecycle"],
        TEST_PATHS["rstate"],
    },
    "rflow_timestamp.py": {
        TEST_PATHS["bench_controller"],
        TEST_PATHS["shared_rule"],
        TEST_PATHS["shared_timestamp"],
        TEST_PATHS["reditjson"],
        TEST_PATHS["reditjson_worker"],
        TEST_PATHS["rexecbatch"],
        TEST_PATHS["rexecplan"],
        TEST_PATHS["rstate"],
    },
    "rflow_yaml.py": {
        TEST_PATHS["shared_flowspec"],
        TEST_PATHS["speckit"],
        TEST_PATHS["shared_phase_selection"],
        TEST_PATHS["shared_phase_semantics"],
        TEST_PATHS["rexecbatch"],
        TEST_PATHS["rplan_direct"],
        TEST_PATHS["rplan_independence"],
        TEST_PATHS["rplan_lifecycle"],
    },
    "validate_flowspec_workflow.py": {
        TEST_PATHS["shared_flowspec"],
        TEST_PATHS["speckit"],
        TEST_PATHS["rexecbatch"],
        TEST_PATHS["rplan_independence"],
    },
    "validate_phase_gates.py": {
        TEST_PATHS["shared_flowspec"],
        TEST_PATHS["speckit"],
        TEST_PATHS["shared_phase_selection"],
        TEST_PATHS["shared_phase_semantics"],
        TEST_PATHS["rplan_direct"],
        TEST_PATHS["rplan_independence"],
        TEST_PATHS["rplan_lifecycle"],
    },
}

FULL_SUITE_PATHS = {
    ".agents/skills/_rflow_shared/scripts/run_rflow_tests.py",
    ".agents/skills/_rflow_shared/tests/execution_test_helpers.py",
    TEST_PATHS["shared_infrastructure"],
    ".agents/skill_discovery_manifest.json",
    ".gitignore",
    "rflow.yml",
    ".agents/skills/_rflow_shared/config.schema.json",
    "agents.md",
    "AGENTS.md",
    ".codex/config.toml",
    "requirements.txt",
}

FULL_SUITE_PREFIXES = (
    ".agents/scripts/",
    "specs/",
)


@dataclass(frozen=True)
class TestFileResult:
    path: str
    seconds: float
    returncode: int
    tests: int | None
    stdout: str
    stderr: str
    timed_out: bool = False

    @property
    def passed(self) -> bool:
        return self.returncode == 0 and self.tests is not None and self.tests > 0 and not self.timed_out


@dataclass(frozen=True)
class ImpactSelection:
    paths: tuple[Path, ...]
    changed_files: tuple[str, ...]
    full_suite: bool
    reasons: tuple[str, ...]


def relative_path(path: Path, *, repo_root: Path = REPO_ROOT) -> str:
    return path.resolve().relative_to(repo_root.resolve()).as_posix()


def is_benchmark_seed_test(path: Path) -> bool:
    parts = path.parts
    return any(
        parts[index : index + 2] == ("_rflow_bench", "cases")
        for index in range(len(parts) - 1)
    )


def discover_test_files(
    *,
    repo_root: Path = REPO_ROOT,
    skills_root: Path | None = None,
) -> list[Path]:
    root = skills_root or repo_root / ".agents/skills"
    discovered = {
        path.resolve()
        for path in root.rglob("test_*.py")
        if "tests" in path.parts and not is_benchmark_seed_test(path)
    }
    return sorted(discovered, key=lambda path: relative_path(path, repo_root=repo_root))


def schedule_test_files(paths: list[Path], *, repo_root: Path = REPO_ROOT) -> list[Path]:
    return sorted(
        paths,
        key=lambda path: (
            -DURATION_HINTS.get(relative_path(path, repo_root=repo_root), 0.0),
            relative_path(path, repo_root=repo_root),
        ),
    )


def extract_test_count(stdout: str, stderr: str) -> int | None:
    matches = TEST_COUNT_PATTERN.findall(stdout + "\n" + stderr)
    return int(matches[-1]) if matches else None


def run_test_file(
    path: Path,
    *,
    repo_root: Path = REPO_ROOT,
    run_id: str,
    timeout_seconds: float,
) -> TestFileResult:
    relative = relative_path(path, repo_root=repo_root)
    environment = os.environ.copy()
    environment["RFLOW_TEST_RUN_ID"] = run_id
    environment["RFLOW_TEST_FILE_ID"] = hashlib.sha256(relative.encode("utf-8")).hexdigest()[:16]
    environment.setdefault("PYTHONHASHSEED", "0")
    started_at = time.perf_counter()
    process = subprocess.Popen(
        [sys.executable, str(path)],
        cwd=repo_root,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        env=environment,
        creationflags=SUBPROCESS_FLAGS,
    )
    timed_out = False
    try:
        stdout, stderr = process.communicate(timeout=timeout_seconds)
    except subprocess.TimeoutExpired:
        timed_out = True
        process.kill()
        stdout, stderr = process.communicate()
        stderr += f"\nTimed out after {timeout_seconds:.3f} seconds.\n"
    return TestFileResult(
        path=relative,
        seconds=time.perf_counter() - started_at,
        returncode=process.returncode,
        tests=extract_test_count(stdout, stderr),
        stdout=stdout,
        stderr=stderr,
        timed_out=timed_out,
    )


def run_test_files(
    paths: list[Path],
    *,
    jobs: int,
    timeout_seconds: float,
    repo_root: Path = REPO_ROOT,
    run_id: str | None = None,
) -> list[TestFileResult]:
    if jobs < 1:
        raise ValueError("jobs must be at least 1")
    if timeout_seconds <= 0:
        raise ValueError("timeout_seconds must be positive")
    resolved = [path.resolve() for path in paths]
    if len(set(resolved)) != len(resolved):
        raise ValueError("test file list contains duplicates")
    scheduled = schedule_test_files(resolved, repo_root=repo_root)
    current_run_id = run_id or f"rflow-tests-{uuid.uuid4().hex}"
    results: dict[str, TestFileResult] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=min(jobs, len(scheduled) or 1)) as executor:
        futures = {
            executor.submit(
                run_test_file,
                path,
                repo_root=repo_root,
                run_id=current_run_id,
                timeout_seconds=timeout_seconds,
            ): relative_path(path, repo_root=repo_root)
            for path in scheduled
        }
        try:
            for future in concurrent.futures.as_completed(futures):
                result = future.result()
                results[result.path] = result
        except KeyboardInterrupt:
            for future in futures:
                future.cancel()
            raise
    return [results[relative_path(path, repo_root=repo_root)] for path in scheduled]


def resolve_requested_tests(
    requested: list[str],
    discovered: list[Path],
    *,
    repo_root: Path = REPO_ROOT,
) -> list[Path]:
    by_relative = {relative_path(path, repo_root=repo_root): path for path in discovered}
    if not requested:
        return discovered
    if len(set(requested)) != len(requested):
        raise ValueError("requested test paths contain duplicates")
    missing = [path for path in requested if path not in by_relative]
    if missing:
        raise ValueError(f"requested paths are not discovered rflow tests: {', '.join(missing)}")
    return [by_relative[path] for path in requested]


def normalize_changed_path(value: str) -> str:
    normalized = value.strip().replace("\\", "/")
    while normalized.startswith("./"):
        normalized = normalized[2:]
    if not normalized:
        raise ValueError("changed paths must be non-empty")
    if normalized.startswith("/") or re.match(r"^[A-Za-z]:", normalized):
        raise ValueError(f"changed path must be repository-relative: {value}")
    parts = normalized.split("/")
    if any(part in {"", ".", ".."} for part in parts):
        raise ValueError(f"changed path contains unsafe traversal or empty components: {value}")
    return "/".join(parts)


def changed_files_from_git(
    reference: str,
    *,
    repo_root: Path = REPO_ROOT,
) -> list[str]:
    if not reference.strip() or reference.startswith("-"):
        raise ValueError("changed-from must name a non-option Git reference")
    try:
        subprocess.run(
            ["git", "-C", str(repo_root), "rev-parse", "--verify", "--quiet", f"{reference}^{{commit}}"],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            creationflags=SUBPROCESS_FLAGS,
        )
        changed = subprocess.run(
            ["git", "-C", str(repo_root), "diff", "--name-only", "--diff-filter=ACMRD", "-z", reference, "--"],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            creationflags=SUBPROCESS_FLAGS,
        ).stdout
        untracked = subprocess.run(
            ["git", "-C", str(repo_root), "ls-files", "--others", "--exclude-standard", "-z"],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            creationflags=SUBPROCESS_FLAGS,
        ).stdout
    except subprocess.CalledProcessError as exc:
        detail = exc.stderr.decode("utf-8", errors="replace").strip() if exc.stderr else ""
        suffix = f": {detail}" if detail else ""
        raise ValueError(f"cannot determine changed files from Git reference {reference!r}{suffix}") from exc
    values = changed.decode("utf-8", errors="surrogateescape").split("\0")
    values.extend(untracked.decode("utf-8", errors="surrogateescape").split("\0"))
    return sorted({normalize_changed_path(value) for value in values if value})


def _tests_for_skill(discovered_relative: set[str], skill: str) -> set[str]:
    prefix = f".agents/skills/{skill}/tests/"
    return {path for path in discovered_relative if path.startswith(prefix)}


def _impact_for_change(path: str, discovered_relative: set[str]) -> tuple[set[str] | None, str]:
    if path in FULL_SUITE_PATHS or path.startswith(FULL_SUITE_PREFIXES):
        return None, f"critical test or governance infrastructure changed: {path}"

    if path in discovered_relative:
        return {path}, f"changed test selects itself: {path}"

    if path.startswith(".codex/agents/"):
        return {
            TEST_PATHS["shared_rule"],
            TEST_PATHS["rexecbatch"],
            TEST_PATHS["rexecplan"],
        }, f"resident-role configuration changed: {path}"

    skills_prefix = ".agents/skills/"
    if not path.startswith(skills_prefix):
        return None, f"unmapped repository path changed: {path}"

    remainder = path[len(skills_prefix) :]
    skill, separator, child = remainder.partition("/")
    if not separator:
        return None, f"unmapped skill-root path changed: {path}"

    if skill == "_rflow_bench":
        if child.startswith("tests/"):
            tests = _tests_for_skill(discovered_relative, skill)
            return tests, f"benchmark test fixture changed: {path}"
        return {
            TEST_PATHS["bench_controller"],
            TEST_PATHS["bench_routing"],
            TEST_PATHS["bench_static"],
        }, f"benchmark controller, corpus, or schema changed: {path}"

    if skill == "_rflow_shared":
        if child.startswith("schemas/") or child.startswith("tests/fixtures/"):
            return None, f"shared schema or cross-suite fixture changed: {path}"
        if child.startswith("tests/"):
            return None, f"unmapped shared test support changed: {path}"
        if child.startswith("scripts/"):
            script = child.removeprefix("scripts/")
            if script.startswith("rflow_runtime/") and script.endswith(".py"):
                script = "execution_runtime.py"
            impacts = SHARED_SCRIPT_IMPACTS.get(script)
            if impacts is None:
                return None, f"unmapped shared runtime changed: {path}"
            return set(impacts), f"shared runtime {script} changed"
        return None, f"shared rflow contract or unclassified shared file changed: {path}"

    if skill not in KNOWN_RFLOW_SKILLS:
        return None, f"unknown or newly introduced skill changed: {path}"

    if child.startswith("tests/"):
        tests = _tests_for_skill(discovered_relative, skill)
        if not tests:
            return None, f"test support changed for a skill with no discovered owner tests: {path}"
        return tests, f"test fixture or support changed for {skill}: {path}"

    if child.startswith("scripts/"):
        impacts = SKILL_SCRIPT_IMPACTS.get(skill)
        if impacts is None:
            return None, f"unmapped executable skill implementation changed: {path}"
        return set(impacts), f"executable implementation changed for {skill}: {path}"

    if skill == "reditjson" and child == "rflow_json_registry.json":
        return set(SKILL_SCRIPT_IMPACTS["reditjson"]), "reditjson runtime registry changed"

    impacts = set(GENERIC_SKILL_DOCUMENT_TESTS)
    impacts.update(SKILL_DOCUMENT_IMPACTS.get(skill, set()))
    if skill in {"rinitrepo", "rconfigrepo", "rfinalize", "rplanspecs", "rexecspecs",
                 "rstate", "rplan", "rverify"}:
        impacts.add(TEST_PATHS["speckit"])
    return impacts, f"known declarative skill surface changed for {skill}: {path}"


def select_tests_for_changes(
    changed_files: list[str],
    discovered: list[Path],
    *,
    repo_root: Path = REPO_ROOT,
) -> ImpactSelection:
    normalized = tuple(sorted({normalize_changed_path(path) for path in changed_files}))
    discovered_by_relative = {relative_path(path, repo_root=repo_root): path for path in discovered}
    if not normalized:
        return ImpactSelection(
            paths=tuple(discovered),
            changed_files=normalized,
            full_suite=True,
            reasons=("no changed paths were supplied or detected; selecting the full suite",),
        )

    selected_relative: set[str] = set()
    reasons: list[str] = []
    for changed in normalized:
        impacts, reason = _impact_for_change(changed, set(discovered_by_relative))
        reasons.append(reason)
        if impacts is None:
            return ImpactSelection(
                paths=tuple(discovered),
                changed_files=normalized,
                full_suite=True,
                reasons=tuple(reasons),
            )
        missing = sorted(impacts - set(discovered_by_relative))
        if missing:
            reasons.append(f"impact map references undiscovered tests: {', '.join(missing)}")
            return ImpactSelection(
                paths=tuple(discovered),
                changed_files=normalized,
                full_suite=True,
                reasons=tuple(reasons),
            )
        selected_relative.update(impacts)

    if not selected_relative:
        reasons.append("impact rules selected no tests; selecting the full suite")
        return ImpactSelection(
            paths=tuple(discovered),
            changed_files=normalized,
            full_suite=True,
            reasons=tuple(reasons),
        )
    return ImpactSelection(
        paths=tuple(discovered_by_relative[path] for path in sorted(selected_relative)),
        changed_files=normalized,
        full_suite=False,
        reasons=tuple(reasons),
    )


def print_selection(selection: ImpactSelection, *, repo_root: Path = REPO_ROOT) -> None:
    mode = "full" if selection.full_suite else "targeted"
    print(
        f"SELECTION mode={mode} changed={len(selection.changed_files)} "
        f"tests={len(selection.paths)}"
    )
    for reason in selection.reasons:
        print(f"SELECTION reason: {reason}")
    for path in selection.paths:
        print(f"SELECTION test: {relative_path(path, repo_root=repo_root)}")


def write_profile(path: Path, payload: dict) -> None:
    resolved = path.resolve()
    try:
        resolved.relative_to(REPO_ROOT)
    except ValueError as exc:
        raise ValueError("profile JSON must be written inside the repository") from exc
    resolved.parent.mkdir(parents=True, exist_ok=True)
    resolved.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8", newline="\n")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run the complete rflow test corpus with bounded file-level concurrency.")
    parser.add_argument("--jobs", type=int, default=min(4, os.cpu_count() or 1))
    parser.add_argument("--timeout-seconds", type=float, default=300.0)
    parser.add_argument("--list", action="store_true", help="List discovered tests without running them.")
    parser.add_argument("--test", action="append", default=[], help="Run one discovered repository-relative test path; repeatable.")
    parser.add_argument(
        "--changed-from",
        help="Select tests for tracked changes since this Git commit plus all untracked files.",
    )
    parser.add_argument(
        "--changed-file",
        action="append",
        default=[],
        help="Add one repository-relative changed path to impact selection; repeatable.",
    )
    parser.add_argument(
        "--explain-selection",
        action="store_true",
        help="Print whether selection was targeted or failed closed to the full suite.",
    )
    parser.add_argument("--profile-json", type=Path, help="Write deterministic result and timing evidence inside the repository.")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        discovered = discover_test_files()
        if not discovered:
            raise ValueError("no rflow test files were discovered")
        if args.test and (args.changed_from or args.changed_file):
            raise ValueError("--test cannot be combined with --changed-from or --changed-file")
        if args.changed_from or args.changed_file:
            changed_files = list(args.changed_file)
            if args.changed_from:
                changed_files.extend(changed_files_from_git(args.changed_from))
            selection = select_tests_for_changes(changed_files, discovered)
            selected = list(selection.paths)
        else:
            selected = resolve_requested_tests(args.test, discovered)
            selection = ImpactSelection(
                paths=tuple(selected),
                changed_files=(),
                full_suite=not args.test,
                reasons=("explicit test paths selected",) if args.test else ("default full-suite execution",),
            )
        if args.explain_selection:
            print_selection(selection)
        if args.list:
            for path in selected:
                print(relative_path(path))
            return 0
        started_at = time.perf_counter()
        results = run_test_files(
            selected,
            jobs=args.jobs,
            timeout_seconds=args.timeout_seconds,
        )
        wall_seconds = time.perf_counter() - started_at
    except (OSError, ValueError) as exc:
        print(f"rflow test runner error: {exc}", file=sys.stderr)
        return 2

    for result in results:
        status = "PASS" if result.passed else "FAIL"
        count = "?" if result.tests is None else str(result.tests)
        print(f"{status} {result.seconds:8.3f}s {count:>3} tests {result.path}")
        if not result.passed:
            if result.stdout:
                print(result.stdout.rstrip(), file=sys.stderr)
            if result.stderr:
                print(result.stderr.rstrip(), file=sys.stderr)

    total_tests = sum(result.tests or 0 for result in results)
    passed_files = sum(result.passed for result in results)
    print(
        f"SUMMARY {passed_files}/{len(results)} files, {total_tests} tests, "
        f"{wall_seconds:.3f}s wall, jobs={args.jobs}"
    )
    payload = {
        "kind": "rflow_test_profile",
        "files": len(results),
        "passed_files": passed_files,
        "tests": total_tests,
        "wall_seconds": wall_seconds,
        "jobs": args.jobs,
        "selection": {
            "mode": "full" if selection.full_suite else "targeted",
            "changed_files": list(selection.changed_files),
            "reasons": list(selection.reasons),
        },
        "results": [asdict(result) for result in results],
    }
    if args.profile_json:
        try:
            write_profile(args.profile_json, payload)
        except (OSError, ValueError) as exc:
            print(f"rflow test runner error: {exc}", file=sys.stderr)
            return 2
    return 0 if passed_files == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
