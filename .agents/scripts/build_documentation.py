"""Build or check the self-contained RFlow manual from reviewed Markdown."""
import argparse
from collections import deque
from hashlib import sha256
from html import escape
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import unquote

from markdown_it import MarkdownIt
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import BashLexer, JsonLexer, MarkdownLexer, PythonLexer, YamlLexer

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / "tools/manual"
TARGET = ROOT / "RFlow-Documentation.html"
# Stable fragment names double as the intended reading order. Legacy bookmarks
# and linked operational documents remain accessible outside the main sidebar.
NAV = {
    "Getting started": {
        "home": "Overview", "getting-started/installation": "Installation",
        "getting-started/quickstart": "Quickstart", "getting-started/first-project": "First project",
    },
    "Guides": {
        "guides/task-definition": "Task definition", "guides/planning": "Planning",
        "guides/execution": "Execution", "guides/verification": "Verification",
        "guides/recovery": "Recovery", "guides/project-initialization": "Project initialization",
        "guides/specification-management": "Specifications", "library": "Engineering library",
    },
    "Reference": {
        "reference/skills": "Skills", "reference/flags": "Flags", "reference/settings": "Settings",
        "reference/models": "Models", "reference/artifacts": "Artifacts", "reference/terminology": "Terminology",
    },
    "Configuration": {
        "configuration/overview": "Overview", "configuration/interactive-menus": "Keyboard menus",
        "configuration/environments": "Environments", "configuration/preferences": "Preferences",
        "configuration/catalog": "Profiles & automation", "configuration/examples/README": "Example files",
        "configuration/runtime": "Host capabilities", "configuration/compatibility": "Compatibility",
    },
    "Integrations": {"integrations/codex": "Codex", "integrations/copilot": "GitHub Copilot",
                     "integrations/speckit": "Spec Kit"},
    "Architecture": {
        "architecture/overview": "Overview", "architecture/workflows": "Workflows",
        "architecture/agents": "Agent roles", "architecture/execution": "Execution routing",
        "architecture/state-and-recovery": "State & recovery", "architecture/maintenance": "Maintenance",
        "architecture/decisions/0001-documentation": "Design decisions",
    },
    "Resources": {"troubleshooting": "Troubleshooting", "verification": "Test history",
                  "changelog": "Changelog", "README": "Documentation index", "repository": "Repository overview",
                  "contracts": "Contract directory"},
}
EXTRAS = {
    "repository": "README.md", "changelog": "CHANGELOG.md",
    "contracts": ".agents/skills/_rflow_shared/README.md",
    "configuration": "docs/configuration.md", "project-initialization": "docs/project-initialization.md",
    "speckit": "docs/speckit.md",
}
LEXERS = {"sh": BashLexer, "bash": BashLexer, "python": PythonLexer, "json": JsonLexer,
          "yaml": YamlLexer, "markdown": MarkdownLexer}
MD = MarkdownIt("commonmark", {"html": False}).enable("table")


def read(path):
    if path.resolve() != path or not path.is_file():
        raise ValueError(f"Expected a regular source file: {path}")
    return path.read_text(encoding="utf-8").replace("\r\n", "\n")


def safe_path(value):
    if not re.fullmatch(r"[\w./-]+", value) or ".." in Path(value).parts:
        raise ValueError(f"Unsafe document path {value}")
    return value


def navigation():
    groups = []
    for group, items in NAV.items():
        links = "".join(f'<a href="#{key}">{escape(title)}</a>' for key, title in items.items())
        groups.append(f'<details open><summary>{group}</summary>{links}</details>')
    return "".join(groups)


def code_block(source, lang):
    label = {"sh": "Terminal", "text": "Prompt", "plaintext": "Syntax"}.get(lang, lang.upper() or "Example")
    if lang in LEXERS:
        body = highlight(source, LEXERS[lang](), HtmlFormatter(nowrap=True, classprefix="hl-")).rstrip("\n")
    else:
        body = escape(source.rstrip("\n"))
        if lang == "text":
            body = re.sub(r"^(r[a-z]+)\b|(?<!\S)(--[a-z-]+)", r'<b>\g<0></b>', body, flags=re.M)
    return (f'<div class="sample"><div class="bar">{escape(label)}'
            '<button data-copy>Copy</button></div>'
            f'<pre tabindex="0"><code>{body}</code></pre></div>')


class Manual:
    def __init__(self):
        self.paths = {ROOT / EXTRAS.get(key, f"docs/{key}.md"): key for group in NAV.values()
                      for key in group if key != "home"}
        self.paths.update({ROOT / name: key for key, name in EXTRAS.items()})
        self.pending = deque(self.paths)
        self.charts = []

    def link(self, path, url):
        if url.startswith(("https://", "http://", "mailto:")):
            return url
        name, _, anchor = unquote(url).partition("#")
        dest = (path.parent / name).resolve() if name else path
        if not dest.is_relative_to(ROOT) or not dest.exists():
            raise ValueError(f"{path}: unknown link {url}")
        relative = safe_path(dest.relative_to(ROOT).as_posix())
        if dest not in self.paths:
            # Only public Markdown and example files enter the manual. Never
            # glob a checkout for YAML, local profiles, state or user artifacts.
            if relative == "docs/examples":
                return "#configuration/examples/README"
            if (relative.startswith("docs/examples/") and dest.suffix == ".yml"
                    or relative in ("AGENTS.md", ".codex/agents/README.md")
                    or re.fullmatch(r"\.agents/skills/[\w-]+/(?:SKILL|[\w-]+)\.md", relative)):
                self.paths[dest] = "appendix/" + relative
                self.pending.append(dest)
            elif dest.suffix == ".md":
                raise ValueError(f"Unregistered Markdown source {relative}")
            else:
                # A source path remains useful even when the manual is detached.
                return "#source/" + relative
        return "#" + self.paths[dest] + ("~" + anchor if anchor else "")

    def render(self, path):
        key = self.paths[path]
        source = read(path)
        if path.suffix == ".yml":
            source = f"# {path.name}\n\n```yaml\n{source.rstrip()}\n```\n"
        source = re.sub(r"\A---\n.*?\n---\n", "", source, flags=re.S)
        source = re.sub(r"<!-- Generated by .*? -->\n", "", source)
        tokens = MD.parse(source)
        ids = set()
        for i, token in enumerate(tokens):
            if token.type == "heading_open":
                title = tokens[i + 1].content
                base = re.sub(r"[^\w -]", "", title.lower().strip()).replace(" ", "-")
                slug = base
                j = 0
                while slug in ids:
                    j += 1
                    slug = f"{base}-{j}"
                ids.add(slug)
                token.attrSet("id", f"{key}~{slug}")
            for child in token.children or ():
                if child.type == "image":
                    raise ValueError(f"Embed approved illustrations before adding images in {path}")
                if child.type == "link_open":
                    url = self.link(path, child.attrGet("href"))
                    child.attrSet("href", url)
                    if url.startswith("#source/"):
                        child.attrSet("class", "source")
                        child.attrSet("title", "Show repository path")
                    elif not url.startswith("#"):
                        child.attrSet("target", "_blank")
                        child.attrSet("rel", "noopener noreferrer")
                        child.attrSet("class", "external")
            if token.type in ("fence", "code_block"):
                lang = token.info.strip()
                token.type = "html_block"
                if lang == "mermaid":
                    self.charts.append(token.content)
                    token.content = (f'<figure><div class="bar">Flowchart<button data-zoom>Expand</button></div>'
                                     f'<div class="drawing">@@CHART{len(self.charts)}@@</div>'
                                     f'<details><summary>Text version</summary><pre>{escape(token.content)}</pre></details></figure>')
                else:
                    token.content = code_block(token.content, lang)
        html = MD.renderer.render(tokens, MD.options, {})
        if "<h1" not in html:
            html = f"<h1>{escape(path.parent.name)} · {escape(path.name)}</h1>" + html
        return f'<article id="{key}" hidden>{html}</article>'

    def build(self):
        content = []
        while self.pending:
            content.append(self.render(self.pending.popleft()))
        missing = set((ROOT / "docs").rglob("*.md")) - self.paths.keys()
        if missing:
            raise ValueError(f"Update the navigation for {missing}")
        html = "\n".join(content)
        result = subprocess.run(["node", "diagrams.mjs"], cwd=TOOLS, input=json.dumps(self.charts),
                                text=True, encoding="utf-8", check=True, stdout=subprocess.PIPE)
        for i, svg in enumerate(json.loads(result.stdout), 1):
            html = html.replace(f"@@CHART{i}@@", svg)
        assets = {"NAV": navigation(), "PAGES": html, "CSS": read(TOOLS / "manual.css"),
                  "JS": read(TOOLS / "manual.js")}
        template = read(TOOLS / "manual.html")
        result = re.sub(r"@@([A-Z]+)@@", lambda m: assets[m[1]], template)
        validate(result)
        return result.encode("utf-8")


class Audit(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.links = set()

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if "id" in values:
            if values["id"] in self.ids:
                raise ValueError(f"Duplicate ID {values['id']}")
            self.ids.add(values["id"])
        if tag in ("img", "object", "embed", "iframe", "link", "base") or "src" in values:
            raise ValueError(f"External resource element {tag}")
        href = values.get("href", "")
        if href.startswith("#"):
            self.links.add(href[1:])
        elif href and (tag != "a" or not href.startswith(("https://", "http://", "mailto:"))):
            raise ValueError(f"Unexpected URL {href}")


def validate(document):
    audit = Audit()
    audit.feed(document)
    missing = [key for key in audit.links - audit.ids if not key.startswith("source/")]
    if missing:
        raise ValueError(f"Missing destinations {missing}")
    if re.search(r"@import\s|url\(['\"]?(?:https?:|//)|@@CHART\d+@@", document, re.I):
        raise ValueError("Unresolved diagram or remote asset in manual")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("build", "check"))
    args = parser.parse_args()
    try:
        subprocess.run([sys.executable, "-B", str(Path(__file__).with_name("refresh_documentation.py")), "check"],
                       cwd=ROOT, check=True)
        content = Manual().build()
        if TARGET.is_symlink():
            raise ValueError("Expected a regular output file")
        if args.action == "check":
            if not TARGET.exists() or TARGET.read_bytes() != content:
                raise ValueError(f"Stale {TARGET.name}. Run build_documentation.py build")
        else:
            TARGET.write_bytes(content)
        print(f"OK: {TARGET.name} ({len(content):,} bytes) SHA-256 {sha256(content).hexdigest()}")
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        sys.exit(f"Manual {args.action} failed: {exc}")


if __name__ == "__main__":
    main()
