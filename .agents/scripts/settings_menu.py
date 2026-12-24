"""Settings and choices shared by assistant pickers and the interactive terminal."""
from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import sys

import yaml
import rconfigrepo as prefs
import rinitrepo as setup
import configuration as active
import project_definition as project
from rflow_catalog import catalog, preferences, select
from rflow_config import ALIASES, EFFORTS, contained, read_settings, resolve, schema_validator
from rflow_flags import FLAGS, PERSONAL, SKILLS, resolve_flags


@dataclass
class Field:
    key: str
    title: str
    value: object
    choices: tuple = ()
    detail: str = ""
    kind: str = "text"
    reset: bool = False


def display(value):
    if value is None:
        return "Unset"
    if isinstance(value, bool):
        return "On" if value else "Off"
    if isinstance(value, list):
        return ", ".join(value)
    return str(value)


def snapshot(root, names):
    files = {}
    for name in names:
        path = contained(root, name)
        files[name] = path.read_bytes() if path.exists() else None
    return files


class Settings:
    """Keep edits in memory. A preview must still match when the user confirms."""
    def __init__(self, root):
        self.root = root
        self.files = snapshot(root, (prefs.PROJECT, active.LOCAL, ".gitignore"))
        self.config = resolve(root)
        self.local = read_settings(root / active.LOCAL)
        self.shared = read_settings(root / prefs.PROJECT)
        self.pending = {}
        self.reviewed = None

    def check(self):
        if snapshot(self.root, self.files) != self.files:
            raise ValueError("Files changed during editing. Reopen the menu to review the new values.")

    def change(self, field, value):
        if value == field.value:
            self.pending.pop(field.key, None)
        else:
            self.pending[field.key] = value

    def review(self):
        self.check()
        report = self.run(True)
        self.files.update(snapshot(self.root, set(report["changes"]) - self.files.keys()))
        self.reviewed = (self.pending.copy(), report)
        return report

    def save(self):
        self.check()
        if self.reviewed is None or (self.pending, self.run(True)) != self.reviewed:
            raise ValueError("Preview changed. Review again before saving.")
        return self.run(False)


class Setup(Settings):
    title = "Repository setup"

    def __init__(self, root):
        super().__init__(root)
        self.catalog, _ = catalog(root)
        self.previous = preferences(self.local)
        self.host = self.previous["active"]

    def fields(self):
        host = self.pending.get("host", self.host)
        fields = [Field("host", "Environment", self.host, (*self.catalog, None),
                        "Select your client. Unset uses shared setup. Changing clients discards unsaved model edits.")]
        if host:
            item = self.catalog[host]
            saved = self.previous["preferences"].get(host, {})
            profile = saved.get("profile", item["defaults"]["model_profile"])
            fields.append(Field("profile", "Model profile", profile, tuple(item["model_profiles"]),
                                "Inherit uses the client model. Custom enables per-role IDs. Switching clears unsaved IDs."))
            profile = self.pending.get("profile", profile)
            models = saved.get("models", {})
            _, _, roles = select(self.root, {"configuration": host, "model_profile": profile, "models": models})
            aliases = ["default", *EFFORTS] if profile == "custom" else sorted(set(roles.values()) - {"inherit"})
            for alias in aliases:
                value = models.get(alias, item.get("models", {}).get(alias))
                fields.append(Field("models." + alias, "Model / " + alias, value,
                                    detail="Provider model ID, never a credential. Custom roles inherit default if unset."))
        mode = self.config["library"]["mode"]
        if self.shared:
            fields.append(Field("library", "Specification library", mode, detail=
                                "Use the reviewed migration procedure to change library mode.", kind="readonly"))
        else:
            fields.append(Field("library", "Specification library", mode, ("pure", "managed"),
                                "Shared choice. Managed uses Spec Kit. No provider is installed."))
        return {"Host and models": fields}

    def change(self, field, value):
        if field.key in ("host", "profile") and value != self.pending.get(field.key, field.value):
            self.pending = {k: v for k, v in self.pending.items()
                            if k == "library" or (field.key == "profile" and k == "host")}
        super().change(field, value)

    def run(self, dry):
        host = self.pending.get("host", self.host)
        if host:
            args = ["use", host]
            if "profile" in self.pending:
                args.extend(["--profile", self.pending["profile"]])
            for key, value in self.pending.items():
                if key.startswith("models."):
                    args.extend(["--model", key.split(".", 1)[1] + "=" + value])
        else:
            args = ["reset" if self.host else "init"]
        if dry:
            args.append("--dry-run")
        parsed = setup.argument_parser().parse_args(["--root", str(self.root), *args])
        return setup.run(parsed, managed_setup=self.pending.get("library") == "managed")


class Preferences(Settings):
    title = "Repository preferences"
    scope = active.LOCAL

    def fields(self):
        personal = self.scope == active.LOCAL
        layer = self.local if personal else self.shared
        config = self.config if personal else resolve(self.root, project=self.shared, local={})
        schema = schema_validator().schema["properties"]
        categories = {}
        for group, title in (("lessons", "Lessons / pain files"), ("paths", "Artifact paths"),
                             ("execution", "Execution limits"), ("verification", "Verification"),
                             ("features", "Features and rules"), ("capabilities", "Host capabilities")):
            scope = self.scope if group == "lessons" else prefs.PROJECT
            raw = self.local if scope == active.LOCAL else self.shared
            rows = categories[title] = []
            for name, spec in schema[group]["properties"].items():
                if name in ("commands", "specifications"):
                    continue
                key = group + "." + name
                value = config.get(group, {}).get(name)
                if group == "lessons" and value is None:
                    value = name == "recording" and config["features"]["lessons_learned"]
                options = spec.get("enum", ())
                if spec.get("type") == "boolean":
                    options = (False, True)
                if "maximum" in spec:
                    options = range(spec["minimum"], spec["maximum"] + 1)
                detail = scope + " / " + key
                if key == "features.lessons_learned":
                    detail += " / Off blocks both lesson operations for everyone."
                    value = self.shared.get(group, {}).get(name)
                if key == "lessons.recording":
                    detail += " / Save pain files from future runs."
                if key == "lessons.retrieval":
                    detail += " / Allow reading a named record on request."
                rows.append(Field(key, name.replace("_", " ").capitalize(), value, tuple(options),
                                  detail, spec.get("type", "text"), name in raw.get(group, {})))
        categories["Features and rules"].append(Field(
            "rules", "Rule files", config["rules"], detail="rflow.yml / Comma-separated paths",
            kind="list", reset="rules" in self.shared))
        for skill, names in [("global", FLAGS), *SKILLS.items()]:
            global_row = skill == "global"
            prefix = "global" if global_row else "skills." + skill
            rows = categories["All workflows" if global_row else skill] = []
            if not global_row:
                effective = resolve_flags(config, skill)
            for key in names:
                if key == "spec" or (key in PERSONAL and not personal):
                    continue
                flag = FLAGS[key]
                path = "defaults." + prefix + "." + key
                if global_row:
                    value, source = flag.default, "built-in"
                    for filename, data in ((prefs.PROJECT, self.shared), (active.LOCAL, self.local if personal else {})):
                        values = data.get("defaults", {}).get("global", {})
                        if key in values:
                            value, source = values[key], filename
                    saved = layer.get("defaults", {}).get("global", {})
                else:
                    value, source = effective["values"][key], effective["sources"][key]
                    saved = layer.get("defaults", {}).get("skills", {}).get(skill, {})
                options = flag.choices if flag.parameter else (False, True)
                kind = "text"
                if flag.minimum is not None:
                    kind = "integer"
                    if flag.default == "auto":
                        options = ("auto",)
                if key == "assurance":
                    if skill == "rexec":
                        options = tuple(x for x in options if x not in ("strict", "accept"))
                    elif skill in ("rexecplan", "rexecbatch"):
                        options = tuple(x for x in options if x != "development")
                if key == "model":
                    ids = config.get("model_ids", ALIASES)
                    executor = config["roles"]["executor"]["model"]
                    options = tuple(ids) + ((executor,) if executor not in ids.values() else ())
                    if config.get("configuration") and config["environment"]["platform"] == "copilot":
                        options = tuple(x for x in options if ids.get(x, x) == executor)
                detail = f"{self.scope} / {path} / effective from {source}"
                if key == "route":
                    detail += " / Selects how to run. Does not start execution."
                if key == "fix_cycles":
                    detail += " / Direct work only. Enter 0 to disable repairs."
                if key in saved:
                    detail += " / stored " + display(saved[key])
                if key in PERSONAL:
                    detail += " / On enables automatic action."
                rows.append(Field(path, "--" + key.replace("_", "-"), value,
                                  options, detail, kind, key in saved))
        return categories

    def run(self, dry):
        pairs = [(k, None if v is None else json.dumps(v)) for k, v in self.pending.items()]
        return prefs.update(self.root, pairs, None if self.scope == active.LOCAL else prefs.PROJECT, dry)


class Project(Settings):
    title = "Project definition"
    disciplines = ("software", "embedded", "electronics", "mechanical", "research")
    trls = ("Basic principles", "Application concept", "Proof of concept", "Lab validation",
            "Relevant environment validation", "Representative prototype", "Operational prototype",
            "Qualified system", "Actual operation")

    def __init__(self, root):
        super().__init__(root)
        self.source = project.inspect(root, self.config)
        self.current = self.source["policy"] or {}
        self.intent = self.source["default_action"]

    def fields(self):
        data = self.current
        summary = [
            Field("scope", "Mission and scope", data.get("scope")),
            Field("disciplines", "Disciplines", data.get("disciplines", []), self.disciplines,
                  "Toggle one or more disciplines or add a custom discipline.", "multi"),
            Field("target_trl", "Next milestone TRL", data.get("target_trl"), tuple(range(1, 10)),
                  "Target technology readiness level, never an assessment."),
            Field("ultimate_target_trl", "Ultimate TRL", data.get("ultimate_target_trl"), tuple(range(1, 10))),
            Field("success", "Success criteria", data.get("success"))]
        environments = [Field("environments." + name, name.capitalize(), data.get("environments", {}).get(name))
                        for name in ("laboratory", "relevant", "operational")]
        existing = data.get("deliverables", {})
        names = dict.fromkeys([*existing, "SRS", "SDD", "STPD", "STR", "RTM"])
        for key in self.pending:
            if key.startswith("deliverables."):
                names[key.split(".", 1)[1]] = None
        obligations = [Field("deliverables." + name, name, existing.get(name), detail=
                             "Owner, due gate, scope, evidence and approval. Leave unrelated items unset.",
                             reset=name in existing) for name in names]
        obligations.append(Field("+", "Add custom deliverable", None, kind="add"))
        reviews = [Field("verification", "Verification", data.get("verification")),
                   Field("governance", "Approval and change policy", data.get("governance")),
                   Field("constraints", "Standards and constraints", data.get("constraints"))]
        return {"Scope and readiness targets": summary, "Environments": environments,
                "Deliverables": obligations, "Verification and governance": reviews}

    def run(self, dry):
        if self.intent not in ("amend", "create") or not self.pending:
            raise ValueError("Choose an explicit amendment or enter draft answers first.")
        current = project.inspect(self.root, resolve(self.root))
        if current["binding"] != self.source["binding"]:
            raise ValueError("Project definition changed. Reopen the menu.")
        answers = dict(self.current)
        for key, value in self.pending.items():
            group, _, name = key.partition(".")
            if name:
                items = answers[group] = dict(answers.get(group, {}))
                if value is None:
                    items.pop(name, None)
                else:
                    items[name] = value
            else:
                answers[key] = value
        if answers.get("target_trl", 1) > answers.get("ultimate_target_trl", 9):
            raise ValueError("Next milestone TRL cannot exceed ultimate TRL.")
        missing = [f.key for fields in self.fields().values() for f in fields
                   if f.kind != "add" and not f.key.startswith("deliverables.")
                   and not self.pending.get(f.key, f.value)]
        if not answers.get("deliverables"):
            missing.append("deliverables")
        if not missing:
            project.policy(("```rflow-project\n" + yaml.safe_dump(answers) + "```\n").encode())
        return {"task_type": "project_definition", "intent": self.intent,
                "path": current["path"], "binding": current["binding"], "answers": answers,
                "open_decisions": missing, "proposed_changes": self.pending.copy(),
                "changes": [], "next": "Review the source and draft with rinitproject. No approval or publication."}


MENUS = {"rinitrepo": Setup, "rconfigrepo": Preferences, "rinitproject": Project}


def launch(name, argv):
    parser = argparse.ArgumentParser(description="Open RFlow settings in an interactive terminal.")
    parser.add_argument("action", nargs="?", choices=["menu"], default="menu")
    parser.add_argument("--json", action="store_true", help="List settings and choices read-only")
    parser.add_argument("--group", help="With --json, return one group by name or * for a compact index")
    args = parser.parse_args(argv)
    if args.group and not args.json:
        parser.error("--group requires --json")
    if not args.json and not (sys.stdin.isatty() and sys.stdout.isatty()):
        parser.error("Open menu in your own terminal, or use menu --json for read-only choices.")
    try:
        menu = MENUS[name](Path.cwd().resolve())
        if args.json:
            groups = menu.fields()
            if args.group == "*":
                groups = {k: {row.title: row.value for row in rows} for k, rows in groups.items()}
            else:
                if args.group:
                    if args.group not in groups:
                        parser.error("Choose a group from " + ", ".join(groups))
                    groups = {args.group: groups[args.group]}
                groups = {k: [asdict(row) for row in rows] for k, rows in groups.items()}
            result = {"title": menu.title, "groups": groups}
            if isinstance(menu, Setup):
                result["profiles"] = {k: v["model_profiles"] for k, v in menu.catalog.items()}
            if isinstance(menu, Project):
                result.update({k: v for k, v in menu.source.items() if k != "policy"})
            print(json.dumps(result))
            return
        try:
            from terminal_menu import run
        except ImportError as exc:
            parser.error(f"{exc}. Install requirements.txt to use the keyboard menu.")
        result = run(menu)
        if isinstance(result, dict):
            print(json.dumps(result, indent=2))
        else:
            print(result or "Closed without saving.")
    except (KeyboardInterrupt, EOFError):
        print("Closed.")
    except (ValueError, OSError, yaml.YAMLError) as exc:
        parser.error(str(exc))
