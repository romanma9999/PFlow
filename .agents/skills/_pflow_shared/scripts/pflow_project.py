"""Bind one validated project layout per execution process."""

import re

from pflow_config import DEFAULTS, resolve

CONFIG = resolve()
PATHS = CONFIG["paths"]
WORKTREES = PATHS["prompts"] + "/.pflow/wt"


def bind_schema(document):
    """Keep strict root-anchored schema constraints when a deployment moves its roots."""
    if PATHS == DEFAULTS["paths"]:
        return document
    def visit(item):
        if isinstance(item, dict):
            pattern = item.get("pattern", "")
            for old, new in (("prompts", PATHS["prompts"]),
                             (r"\.agents/skills/_pflow_env", PATHS["lessons"])):
                if pattern.startswith("^" + old + "/"):
                    item["pattern"] = "^" + re.escape(new) + pattern[len(old)+1:]
            for value in item.values():
                visit(value)
        elif isinstance(item, list):
            for value in item:
                visit(value)
    visit(document)
    return document
