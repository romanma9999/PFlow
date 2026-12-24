"""Build public references from the installed contracts. Never use checkout preferences."""
import argparse
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
import tempfile
from urllib.parse import unquote

sys.dont_write_bytecode = True

import refresh_skill_discovery as discovery
import rconfigrepo
import rinitrepo
from rflow_catalog import built_in_catalog, definition
from rflow_config import EFFORTS, parse_mapping, read_settings, resolve, schema_validator
from rflow_flags import ALIASES, FLAGS, PERSONAL, SKILLS, defaults_schema, resolve_flags
from settings_menu import Preferences

ROOT = discovery.repo_root()
DOCS = ROOT / "docs"
SHARED = ROOT / ".agents/skills/_rflow_shared"
# Editorial notes only. Syntax, field names, choices and defaults come from their owners.
# Each entry covers the input, observable effect, example and next step on a blocker.
NOTES = {
    "rinitrepo": ("A trusted project root", "Review setup files and host selection before writing.",
                  "doctor", "Check missing dependencies and host access, then use rconfigrepo."),
    "rconfigrepo": ("A checkout with valid policy", "Inspect or change settings. Review scope before saving.",
                    "explain rfinalize --exec", "Correct the reported key or finish active runs before changing policy."),
    "rinitproject": ("Project decisions or an existing definition", "Review the source or draft decisions in chat. No publication.",
                     "menu", "Clarify gaps. Only rfinalize --spec can publish an approved diff."),
    "rcreate": ("A request with a goal", "Prepare a task draft without execution.",
                "Reject blank names.", "Resolve missing requirements with rclarify."),
    "rclarify": ("A draft and new answers", "Update the draft while preserving settled decisions.",
                 "Treat whitespace as blank.", "Resolve conflicts before rrefine or rfinalize."),
    "rrefine": ("A draft or prompt", "Assess readiness. Automatic mode can apply eligible suggestions.",
                "--no-auto", "Use rclarify to settle material choices."),
    "rfinalize": ("A resolved draft", "Return a prompt or delegate the selected operation. Publishing requires exact approval.",
                  "--save", "On missing decisions return to rclarify. After success preview with rplan."),
    "rsavefinal": ("A successful finalized task in context", "Save the raw prompt under the prompt root and verify the file.",
                   "", "Recover the original prompt before retrying. Use the reported path with rexec."),
    "rplan": ("A successful finalized task", "Preview or prepare a handoff, plan or batch. Execution depends on the resolved options.",
              "--dry-run", "Return semantic gaps to rclarify. Otherwise follow the recommended command."),
    "rexec": ("An authorized finalized source", "Edit and check directly. Optional independent verdict without durable acceptance.",
              "--assurance verify prompts/task.md", "Review failed checks before a new attempt. Use a plan for durable acceptance."),
    "rexecplan": ("A cohesive plan and isolated roles", "Run work and independent audits with durable Git evidence.",
                  "prompts/plan-login.md", "Inspect the run with rstate before resuming."),
    "rcreatebatch": ("Prepared child plans and independence evidence", "Validate a flat batch and write its index unless previewing.",
                     "--dry-run prompts/batch-login", "Return overlapping changes to rplan before scheduling."),
    "rexecbatch": ("A validated batch index and available capacity", "Schedule isolated child runs, integrate commits and audit the result.",
                   "--max-concurrency 2 prompts/batch-login/batch-index.md", "Inspect the parent with rstate before recovery."),
    "rplanspecs": ("Approved managed sources and a current index", "Plan chunks, check consistency and stage waves unless previewing.",
                   "--dry-run 001-login", "Resolve stale sources before rexecspecs."),
    "rexecspecs": ("A verified stage", "Execute approved waves or preview a selected stage.",
                   "001-login --dry-run", "Inspect freshness with rstate specs and resume the matching stage."),
    "rstate": ("A project, managed feature or run", "Read status and evidence without changing state.",
               "project", "Correct missing evidence through its owner. Resume through the original executor."),
    "rreview": ("A target or uncommitted changes", "Report advisory findings without edits or acceptance.",
                "src/ for missing boundary tests", "Start rcreate with selected finding IDs to authorize follow-up work."),
    "rverify": ("An assigned exact candidate and check scope", "Return an independent verdict without edits or acceptance.",
                "judge_assignment.json", "Return missing evidence to the assigning owner."),
    "rsimplify": ("An explicitly authorized code scope", "Simplify existing code inside the stated behavior boundary.",
                  "src/names.py preserve public behavior", "Stop on conflicting requirements and seek a decision."),
    "reditjson": ("A repository JSON path and operation", "Read or mechanically update JSON. Protected state requires its owner.",
                  "classify data/example.json", "Resolve schema or ownership errors before writing."),
    "rbench": ("Explicit benchmark authorization and enabled benchmarks", "Run isolated trials and record results. This can use paid models.",
               "simple --repetitions 2", "Check the controller report and compare only qualified trials."),
    "file-delivery-guard": ("A request for an output file", "Save and verify the requested artifact before reporting its location.",
                            "Prepare the report for download.", "Resolve missing or empty output before handoff."),
}

FLAG_HELP = {
    "exec": "Delegate execution after preparation. Personal opt-in only.",
    "plan": "Save and plan, then stop.",
    "save": "Save the finalized prompt and stop.",
    "spec": "Review a publication separately. Explicit use and owner approval only.",
    "auto": "Apply eligible refinement suggestions. Personal opt-in only.",
    "dry_run": "Preview without publishing changes or starting work.",
    "route": "Select routing. A route alone never requests execution.",
    "assurance": "Choose the evidence required for completion.",
    "model": "Implementation worker alias subject to host restrictions.",
    "effort": "Request worker reasoning effort when supported.",
    "fix_cycles": "Direct review and fix cycles. Zero disables optional cycles.",
    "max_concurrency": "Upper bound within the policy, proof and live capacity.",
    "plan_group": "Relative subfolder under the prompt root.",
    "plan_prefix": "Plan filename slug. Use letters, digits, underscores or hyphens.",
    "candidate": "Git revision to benchmark.",
    "repetitions": "Trial count.",
    "timeout_seconds": "Time budget in seconds.",
    "baseline_result": "Prior result for comparison or tuning.",
    "matrix": "Benchmark comparison matrix file.",
    "search_space": "Tuning search space file.",
}

SETTING_HELP = {
    "lessons.recording": "Save pain files for future work.",
    "lessons.retrieval": "Allow owner retrieval of a named record.",
    "paths.prompts": "Saved prompts, plans, batches and run folders.",
    "paths.runtime": "Temporary work and local transport metadata.",
    "paths.specs": "Specification root, consistent with the selected provider.",
    "paths.reports": "Reports and optional project readiness records.",
    "paths.lessons": "Storage location for pain files.",
    "execution.level": "Requested execution level and team ceiling.",
    "execution.max_concurrency": "Upper bound on simultaneous work. The effective limit can be lower.",
    "execution.max_repairs": "Maximum durable repair attempts.",
    "execution.allow_fallback": "Permit an eligible lower execution level.",
    "verification.strategy": "Select relevant checks or all applicable checks.",
    "verification.independent_review": "Policy for separate review.",
    "features.benchmarks": "Permit explicitly requested benchmarks.",
    "features.lessons_learned": "Legacy recording switch. Explicit project false blocks both lesson operations.",
    "rules": "Project guidance files. Each path must exist.",
    "capabilities.multi_agent": "Dispatch additional roles.",
    "capabilities.parallel_execution": "Run independent work concurrently.",
    "capabilities.independent_context": "Isolate reviewer context.",
    "capabilities.persistent_agents": "Keep resident roles across turns.",
    "capabilities.git_worktrees": "Use isolated Git worktrees.",
    "capabilities.model_selection": "Request specific worker models.",
}


def same_keys(label, actual, expected):
    difference = set(actual) ^ set(expected)
    if difference:
        raise ValueError(f"Update {label} for {sorted(difference)}")


def fmt(value):
    if value is None:
        return "Unset"
    raw = value if isinstance(value, str) else json.dumps(value)
    return "`" + raw.replace("|", r"\|") + "`"


def page(title, body):
    return (f"# {title}\n\n[Documentation](../README.md) · "
            "[How this page is generated](../architecture/maintenance.md)\n\n"
            "<!-- Generated by refresh_documentation.py. Edit the source definitions or editorial notes. -->\n\n"
            + "\n".join(body).strip() + "\n")


def option(key):
    return "--" + key.replace("_", "-")


def skills_page(entries):
    same_keys("skill notes", [s["name"] for s in entries], NOTES)
    lines = ["Examples are assistant prompts. Replace sample files, IDs and paths with real inputs. "
             "Some examples change files or start work. Review [effective settings](settings.md) first.",
             "", " · ".join(f"[{name}](#{name})" for name in NOTES), ""]
    for entry in entries:
        name = entry["name"]
        need, effect, example, next_step = NOTES[name]
        syntax = f"{name} {entry['argument_hint']}"
        if name == "rbench":
            syntax = (ROOT / entry["path"]).read_text(encoding="utf-8").split(
                "Supported user forms are:", 1)[1].split("```text\n", 1)[1].split("```", 1)[0].strip()
        lines += [f"## {name}", "", effect, "", f"**Requires** {need[0].lower() + need[1:]}.",
                  "", "```plaintext", syntax, "```", "", f"**Example** `{(name + ' ' + example).strip()}`", "",
                  f"**Next** {next_step}", ""]
        links = [f"[Operating instructions](../../{entry['path']})"]
        if name in SKILLS:
            links += [f"[Options and defaults](flags.md#{name})"]
        lines += [" · ".join(links), ""]
    return page("Skills by name", lines)


def flag_page():
    same_keys("flag descriptions", FLAGS, FLAG_HELP)
    lines = ["[Configure a default](settings.md#workflow-defaults) · [Planning examples](../guides/planning.md)",
             "", "Boolean workflow options also accept `--no-NAME` except `--spec`. "
             "Unset leaves the choice to the owning skill or host. Values must also satisfy project and route constraints.",
             "", "| Flag | Values | Built-in | Effect |", "| --- | --- | --- | --- |"]
    for key, flag in FLAGS.items():
        values = ", ".join(map(fmt, flag.choices)) or flag.parameter or "On or off"
        if key == "spec":
            values = "Explicit only"
        if flag.minimum is not None:
            values = ("`auto` or " if flag.default == "auto" else "") + f"integer ≥ {flag.minimum}"
        lines.append(f"| {fmt(option(key))} | {values} | {fmt(flag.default)} | {FLAG_HELP[key]} |")
    lines += ["", "## Choosing assurance", "",
              "`auto` follows the eligible route and project policy. `development` is direct only. "
              "`verify` requests independent review. `accept` requires durable execution. "
              "`strict` adds judge rotation on a required full re-audit. "
              "Check [what each result establishes](../guides/verification.md) before choosing.",
              "", "## Compatibility spellings", "", "| Skill | Alias | Equivalent |", "| --- | --- | --- |"]
    for (name, alias), values in ALIASES.items():
        args = " ".join(option(k) if v is True else f"{option(k)} {v}" for k, v in values.items())
        lines.append(f"| {name} | {fmt(alias)} | {fmt(args)} |")
    lines += ["", "## Flags by skill", "",
              "These lists cover the shared workflow options. Setup operations, JSON mechanics and read-only queries "
              "have their own [command syntax](skills.md). Benchmark options depend on subcommand. "
              "Use `--spec` alone. Direct work cannot grant durable acceptance. Planned work cannot use development-only assurance."]
    for name, keys in SKILLS.items():
        lines += ["", f"### {name}", "", f"[Usage](skills.md#{name}) · " + ", ".join(fmt(option(k)) for k in keys)]
    return page("Workflow flags", lines)


def fields(root):
    return {row.key: row for group in Preferences(root).fields().values()
            for row in group if not row.key.startswith("defaults.")}


def settings_page(root):
    before = fields(root)
    args = rinitrepo.argument_parser().parse_args(["init", "--root", str(root)])
    rinitrepo.run(args)
    after = fields(root)
    same_keys("setting descriptions", before, SETTING_HELP)
    schema = schema_validator().schema["properties"]
    if defaults_schema() != schema["defaults"]:
        raise ValueError("Flag registry and configuration schema disagree")
    lines = ["[Keyboard menu](../configuration/interactive-menus.md) · [Examples](../configuration/examples/README.md) · [Models](models.md)",
             "", "Built-in uses an empty checkout. Fresh uses `rinitrepo init` before selecting a host or adding rules. "
             "Setup can detect existing instruction files. Unset means there is no explicit override. "
             "Inspect your checkout with `rconfigrepo show` or `rconfigrepo explain rfinalize --exec`.",
             "", "## Repository settings", "",
             "The scope column names where `rconfigrepo` writes. Personal or project settings default to the ignored "
             "`rflow.local.yml`. Choose `--project` for the shared `rflow.yml`. Capability `enabled` requires actual host support.",
             "", "| Key | Values | Built-in | Fresh | Scope | Purpose |", "| --- | --- | --- | --- | --- | --- |"]
    for key, field in before.items():
        group, _, name = key.partition(".")
        spec = schema[group]["properties"][name] if name else schema[group]
        values = ", ".join(map(fmt, field.choices))
        if not values:
            values = {"integer": f"Integer ≥ {spec.get('minimum')}", "list": "Path list"}.get(field.kind, "Relative path")
        scope = "Project" if group in rconfigrepo.SHARED else "Personal or project"
        lines.append(f"| {fmt(key)} | {values} | {fmt(field.value)} | {fmt(after[key].value)} | {scope} | {SETTING_HELP[key]} |")
    lines += ["", "## Workflow defaults", "",
              "Use `defaults.global.KEY` for every compatible skill or `defaults.skills.SKILL.KEY` for one. "
              "The [flag table](flags.md) lists accepted values, built-ins and skill compatibility. "
              "Fresh setup adds no workflow overrides. Explicit invocation wins within policy.",
              "", "| Key | Setting | Scope |", "| --- | --- | --- |"]
    for key in schema["defaults"]["properties"]["global"]["properties"]:
        scope = "Personal opt-in only" if key in PERSONAL else "Personal or project"
        lines.append(f"| {fmt(key)} | {fmt(option(key))} | {scope} |")
    lines += ["", "```text", "rconfigrepo --dry-run set defaults.skills.rfinalize.route direct",
              "rconfigrepo set defaults.skills.rfinalize.route direct", "rconfigrepo explain rfinalize --exec",
              "rconfigrepo reset defaults.skills.rfinalize.route", "```", "",
              "The route changes how execution proceeds. Execution still needs an explicit request or a personal opt-in. "
              "Publication always requires `--spec` and owner approval.", "",
              "## Limits and timing", "",
              "Preferences affect future work. Resume uses the saved run settings. Finish active work before changing structural "
              "policy or host profiles. Changing paths leaves previous files in place. "
              "Keep prompt and lesson paths space-free, repository-relative and outside symlinks. "
              "Review [trusted checks and manual settings](../configuration/compatibility.md#files-and-precedence) separately. "
              "Existing libraries use the [migration procedure](../library.md#adopt-an-existing-pure-library)."]
    return page("Settings and defaults", lines)


def model_page(root):
    environments, profiles, ids = built_in_catalog()
    lines = ["Choose a host through `rinitrepo` or **Environment and models** in `rconfigrepo`. "
             "These tables cover bundled profiles. Use `rinitrepo list` for installed extensions. "
             "Check actual availability in your client before dispatch.",
             "", "## Environments", "", "| Client | ID | Default profile | Allowed profiles |", "| --- | --- | --- | --- |"]
    for key in environments:
        item = definition(root, "configuration", key)
        choices = ", ".join(map(fmt, item["model_profiles"]))
        lines.append(f"| {item['name']} | {fmt(key)} | {fmt(item['defaults']['model_profile'])} | {choices} |")
    lines += ["", "## Assignments by role", "", "Entries are aliases. Compact profiles request shorter context and sequential execution. "
              "For `custom`, supply a default ID and optional overrides by role. `inherit` leaves selection to the client.",
              "", "| Profile | " + " | ".join(k.replace("_", " ").title() for k in EFFORTS) + " | Compact |",
              "| --- " * (len(EFFORTS) + 2) + "|"]
    for key in profiles:
        item = definition(root, "profile", key)
        cells = [fmt(item["roles"].get(role, item["default"])) if key != "custom" else "User ID" for role in EFFORTS]
        lines.append(f"| {fmt(key)} | " + " | ".join(cells) + f" | {'Yes' if item.get('compact') else 'No'} |")
    lines += ["", "## Bundled provider IDs", "", *[f"- {fmt(k)} → {fmt(v)}" for k, v in ids.items()],
              "", "Supply provider IDs for unbound aliases. Store credentials only in your client. "
              "See [custom assignments](../configuration/catalog.md#advanced-commands-and-automation)."]
    return page("Environments and model profiles", lines)


def generate(root):
    manifest = json.loads((ROOT / discovery.DEFAULT_MANIFEST).read_text(encoding="utf-8"))
    return {"skills.md": skills_page(manifest["skills"]), "flags.md": flag_page(),
            "models.md": model_page(root), "settings.md": settings_page(root)}


FENCE = re.compile(r"^```(\w*)\n(.*?)^```[ \t]*$", re.M | re.S)
LINK = re.compile(r"\]\(([^)\s]+)\)")


def anchors(text):
    result = set()
    for title in re.findall(r"^#{1,6} (.+)$", FENCE.sub("", text), re.M):
        slug = re.sub(r"[^\w -]", "", title.lower().strip()).replace(" ", "-")
        candidate = slug
        i = 0
        while candidate in result:
            i += 1
            candidate = f"{slug}-{i}"
        result.add(candidate)
    return result


def check_links(path, text):
    prose = FENCE.sub("", text)
    for link in LINK.findall(prose):
        if re.match(r"(?:https?:|mailto:)", link):
            continue
        name, _, anchor = unquote(link).partition("#")
        target = (path.parent / name).resolve() if name else path
        if not target.is_relative_to(ROOT) or not target.exists():
            raise ValueError(f"Broken local link {link}")
        if anchor and target.suffix == ".md" and anchor not in anchors(target.read_text(encoding="utf-8")):
            raise ValueError(f"Missing heading {link}")
    if path.is_relative_to(ROOT / ".agents/skills"):
        for ref in re.findall(r"`((?:_rflow_shared/|(?:\.\./)?[\w-]+/)?[\w-]+\.md)`", prose):
            if ref.endswith("_contract.md") or "_rflow_shared/" in ref:
                if not any((base / ref).is_file() for base in (path.parent, SHARED.parent, SHARED)):
                    raise ValueError(f"Missing operational reference {ref}")


def check_yaml(root, data):
    if "version" in data:
        personal = "active" in data or "lessons" in data
        resolve(root, project={} if personal else data, local=data if personal else {})
    elif "checklists" in data:
        domains = data["checklists"]
        if not (data.get("owner") and data.get("reason") and isinstance(domains, list)
                and domains and len(domains) == len(set(domains))):
            raise ValueError("Incomplete checklist request example")
    else:
        # The integration test exercises the actual provider. Importing it here would
        # bind execution settings to the contributor's checkout during generation.
        if not data or not all(isinstance(row, dict) and isinstance(row.get("covers"), list)
                               for row in data.values()):
            raise ValueError("Expected configuration, checklist request or chunk mapping")


def check_prompt(root, line):
    name, *args = shlex.split(line)
    if name not in NOTES:
        raise ValueError(f"Unknown skill {name}")
    if name in SKILLS:
        resolve_flags(resolve(root), name, args)
    elif name == "rconfigrepo" and args and args != ["menu"]:
        # Never execute a shell command or write an example into a real checkout.
        if args[0] != "explain" and "--dry-run" not in args:
            args.insert(0, "--dry-run")
        rconfigrepo.run(root, args)
    elif name == "rinitrepo" and args != ["menu"]:
        rinitrepo.argument_parser().parse_args(args)
    elif name == "rstate" and (not args or args[0] not in ("validate", "summarize", "resume-point", "specs", "project")):
        raise ValueError(f"Unknown state query {line}")


def check_examples(root, text):
    for language, block in FENCE.findall(text):
        if language == "yaml":
            check_yaml(root, parse_mapping(block, "YAML example"))
        elif language in ("text", "sh"):
            for line in block.strip().splitlines():
                if not line.strip() or line.startswith("#"):
                    continue
                if language == "text":
                    check_prompt(root, line)
                else:
                    args = shlex.split(line)
                    if args[:2] == ["python", "-B"]:
                        args.pop(1)
                    if args[:1] == ["python"] and len(args) > 1 and args[1].startswith(".agents/"):
                        if not (ROOT / args[1]).is_file():
                            raise ValueError(f"Missing Python helper {args[1]}")
                        if args[1] == ".agents/scripts/rinitrepo.py" and args[2:] != ["menu"]:
                            rinitrepo.argument_parser().parse_args(args[2:])
    for example in re.findall(r"`([a-z][^`\n]*)`", FENCE.sub("", text)):
        if example.split()[0] in SKILLS and " --" in example and "<" not in example and "→" not in example:
            check_prompt(root, example)


def validate(root):
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    constitution = root / ".specify/memory/constitution.md"
    constitution.parent.mkdir(parents=True)
    constitution.write_text("# Fixture\n", encoding="utf-8")
    examples = sorted((DOCS / "examples").glob("*.yml"))
    for path in examples:
        data = read_settings(path)
        if path.name.startswith("copilot-"):
            resolve(root, project={}, local=data)
        else:
            resolve(root, project=data, local={})
    public = [ROOT / "README.md", ROOT / "CHANGELOG.md", *sorted(DOCS.rglob("*.md"))]
    operational = [ROOT / "AGENTS.md", ROOT / ".codex/agents/README.md",
                   *(p for p in SHARED.parent.rglob("*.md") if not set(p.parts) & {"tests", "_rflow_env"})]
    contracts = {p.name for p in SHARED.glob("*.md") if p.name != "README.md"}
    index = LINK.findall((SHARED / "README.md").read_text(encoding="utf-8"))
    same_keys("contract directory", (name for name in index if name.endswith(".md")), contracts)
    for path in public + operational:
        try:
            text = path.read_text(encoding="utf-8")
            check_links(path, text)
            if path in public:
                check_examples(root, text)
        except (ValueError, OSError, SystemExit) as error:
            raise ValueError(f"{path.relative_to(ROOT)}: {error}") from error
    print(f"OK: {len(public)} user pages, {len(operational)} operational pages, {len(examples)} configuration files")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("refresh", "check"), nargs="?", default="check")
    args = parser.parse_args()
    if discovery.check(ROOT, discovery.DEFAULT_MANIFEST):
        return 1
    for key in ("RFLOW_PLATFORM", "RFLOW_PYTHON", "CODEX_WORKSPACE_PYTHON",
                "GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR"):
        os.environ.pop(key, None)
    reference = DOCS / "reference"
    if DOCS.is_symlink() or reference.is_symlink():
        raise ValueError("Expected a repository-local documentation directory")
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory).resolve()
        outputs = generate(root)
        stale = []
        for name, text in outputs.items():
            path = reference / name
            if path.is_symlink():
                raise ValueError(f"Refusing symlink {name}")
            if args.action == "refresh":
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text, encoding="utf-8", newline="\n")
            elif not path.exists() or path.read_text(encoding="utf-8") != text:
                stale.append(name)
        if stale:
            raise ValueError(f"Stale references {stale}. Run refresh_documentation.py refresh")
        validate(root)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError) as exc:
        sys.exit(f"Documentation error: {exc}")
