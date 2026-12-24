"""Resolve managed skill requests. Only the host dispatches agents or judges results."""
from __future__ import annotations

from uuid import uuid4

from rflow_flags import resolve_flags

from library_text import fingerprint
from rflow_config import read_mapping
from validate_flowspec_workflow import CheckFailure


def options(tokens, allowed):
    positional, flags = [], set()
    for token in tokens:
        if not token.startswith("-"):
            positional.append(token)
        elif token not in allowed or token in flags:
            raise ValueError(f"Unsupported or duplicate option {token}. Use feature IDs and the current skill syntax.")
        else:
            flags.add(token)
    if len(flags) > 1:
        raise ValueError("--dry-run and --exec are mutually exclusive")
    if not positional or len(set(positional)) != len(positional):
        raise ValueError("Supply distinct feature IDs or one explicit path")
    return positional, flags


def planning_request(project, tokens):
    request = resolve_flags(project.config, "rplanspecs", tokens)
    features, _ = options(request["arguments"], set())
    flags = request["values"]
    for feature in features:
        project.folder(feature)  # Validate the ID before resolving source paths.
        if not project.path(f"{project.specs}/{feature}/spec.md").is_file():
            raise ValueError(f"Missing feature {feature}. Omit the old stage ID. Use rplanspecs FEATURE [FEATURE ...].")
    if len(features) > 1 and project.path(f"{project.prompts}/specexec/{features[0]}").exists():
        raise ValueError("First argument also names a stage. Omit the stage ID or put another feature first.")
    reports = [project.sync(feature, "status") for feature in features]
    return {"mode": "execute" if flags["exec"] else "preview" if flags["dry_run"] else "plan",
            "features": reports, "blockers": [b for report in reports for b in report["blockers"]]}


def find_stage(project, targets):
    root = f"{project.prompts}/specexec"
    if any("/" in token for token in targets):
        if len(targets) != 1 or project.path(targets[0]).parent != project.path(root):
            raise ValueError(f"Expected one stage directory under {root}")
        return targets[0], project.verify(targets[0].split("/")[-1])

    for feature in targets:
        project.folder(feature)
    current, stale = [], []
    for folder in sorted(project.path(root).glob("*")):
        if folder.name.startswith("."):
            continue
        stage = f"{root}/{folder.name}"
        path = project.path(f"{stage}/spec-execution-plan.yml")
        if not path.is_file():
            continue
        saved = read_mapping(path)
        if sorted(saved.get("features", [])) != sorted(targets):
            continue
        try:
            current.append((stage, project.verify(folder.name)))
        except (CheckFailure, ValueError, KeyError, TypeError, OSError) as exc:
            stale.append(f"{stage}: {exc}")
    if not current:
        reason = "Stale or invalid stages: " + " | ".join(stale) if stale else "No prepared stage"
        raise ValueError(f"{reason}. Review with rplanspecs {' '.join(targets)}")
    if len(current) > 1:
        raise ValueError(f"Multiple current stages. Select a stage path: {[path for path, _ in current]}")
    return current[0]


def selected_chunks(selection, waves):
    """Validate both live selectors and the scope restored from a run."""
    if selection == {}:
        return {chunk for wave in waves for chunk in wave["chunk_ids"]}
    if isinstance(selection, dict) and len(selection) == 1:
        for wave in waves:
            if selection.get("wave") == wave["wave_id"]:
                return set(wave["chunk_ids"])
            if selection.get("chunk") in wave["chunk_ids"]:
                return {selection["chunk"]}
    raise ValueError(f"Unknown wave or chunk selection: {selection}")


def scope_digest(run_id, verified, selection):
    selected_chunks(selection, verified["waves"])
    return fingerprint([run_id, verified["stage_sha256"], selection])


def run_history(project, stage, verified):
    runs = {}
    for folder in sorted(project.path(f"{stage}/runs").glob("*")):
        path = f"{stage}/runs/{folder.name}"
        if not project.path(path).is_dir():
            continue
        record = read_mapping(project.path(f"{path}/spec-run.yml"))
        if (record.get("run_id") != folder.name or record.get("stage_sha256") != verified["stage_sha256"]
                or record.get("status") not in ("running", "interrupted", "completed", "failed", "blocked")
                or record.get("scope_sha256") != scope_digest(folder.name, verified, record.get("selection"))):
            raise ValueError(f"Missing or inconsistent run manifest in {path}. Inspect before continuing.")
        runs[path] = record
    return runs


def resolve_execution(project, tokens):
    request = resolve_flags(project.config, "rexecspecs", tokens)
    dry, tokens = request["values"]["dry_run"], request["arguments"]
    if not tokens or any(t.startswith("-") for t in tokens):
        raise ValueError("Expected feature IDs or one stage path followed by optional --dry-run")
    mode = tokens[0] if tokens[0] in ("resume", "wave", "chunk") else "all"
    selected, explicit_run = {}, None
    if mode == "resume":
        if dry or len(tokens) != 2:
            raise ValueError("Use resume FEATURE or resume RUN_PATH")
        target = tokens[1]
        if "/" in target and project.path(target).parent.name == "runs":
            explicit_run = target
            target = target.rsplit("/", 2)[0]
        targets = [target]
    elif mode != "all":
        if len(tokens) != 3:
            raise ValueError(f"Use {mode} ID FEATURE or {mode} ID STAGE_PATH")
        selected = {mode: tokens[1]}
        targets = tokens[2:]
    else:
        targets, _ = options(tokens, set())

    stage, verified = find_stage(project, targets)
    waves = verified["waves"]
    requested = selected_chunks(selected, waves)
    runs = run_history(project, stage, verified)
    active = [path for path, r in runs.items() if r["status"] in ("running", "interrupted")]
    result = {**verified, "stage": stage, "dry_run": dry, "selection": selected}
    if mode == "resume":
        if explicit_run:
            active = [path for path in active if path == explicit_run]
        if len(active) != 1:
            raise ValueError(f"Expected one resumable run. Select an exact run path from {active}")
        path = active[0]
        return {**result, "action": "resume", "run": path, "selection": runs[path]["selection"]}
    if active:
        return {**result, "action": "offer_resume", "runs": active}
    completed = [path for path, r in runs.items() if r["status"] == "completed"
                 and (not r["selection"] or r["selection"] == selected)]
    if completed:
        return {**result, "action": "already_completed", "runs": completed}
    overlap = [path for path, r in runs.items() if r["status"] == "completed"
               and requested & selected_chunks(r["selection"], waves)]
    if overlap:
        return {**result, "action": "review_overlap", "runs": overlap}
    return {**result, "action": "preview" if dry else "start"}


def begin(project, tokens, digest, repeat=False):
    """Reserve a separate run after authorization and recheck the exact stage."""
    from filelock import FileLock
    import yaml

    request = resolve_execution(project, tokens)
    if request["dry_run"] or request["action"] == "resume" or request["stage_sha256"] != digest:
        raise ValueError("Expected a reviewed new execution and matching stage digest")
    stage = request["stage"]
    if request["action"] == "offer_resume":
        return request
    lock = project.path(f"{stage}/runs/.start.lock")
    lock.parent.mkdir(parents=True, exist_ok=True)
    with FileLock(str(lock), timeout=10):
        current = resolve_execution(project, tokens)
        if current["stage_sha256"] != digest or current["stage"] != stage:
            raise ValueError("Stage changed before starting execution")
        if current["action"] != "start" and not (repeat and current["action"] in ("already_completed", "review_overlap")):
            return current
        run_id = uuid4().hex
        run = f"{stage}/runs/{run_id}"
        folder = project.path(run)
        folder.mkdir()
        record = {"run_id": run_id, "stage_sha256": digest, "selection": current["selection"],
                  "scope_sha256": scope_digest(run_id, current, current["selection"]),
                  "status": "running", "current_wave": None, "evidence": [], "coverage": {}, "blockers": []}
        with (folder / "spec-run.yml").open("x", encoding="utf-8") as stream:
            yaml.safe_dump(record, stream)
        return {**current, "action": "started", "run": run}
