"""Repository-wide discovery, review receipts and model-sized work packets."""
import argparse
from collections import defaultdict
import heapq
import json
import os
from pathlib import Path
import re
import subprocess
import sys

from library_text import closure, fingerprint, markdown, sha
from rflow_config import ROOT, contained, provider_for, read_mapping, resolve, specification_settings


def document_paths(root, folder):
    base = contained(root, folder)
    if not base.exists():
        return

    def fail(error):
        raise error

    for directory, folders, files in os.walk(base, onerror=fail):
        for entry in folders + files:
            path = Path(directory) / entry
            if path.is_symlink() or entry.lower() == ".git":
                raise ValueError(f"Unsafe path or symlink: {path}")
        for entry in files:
            path = Path(directory) / entry
            if path.suffix.lower() in (".md", ".markdown"):
                if not path.is_file():
                    raise ValueError(f"Expected regular document: {path}")
                yield path.relative_to(root).as_posix()


def inventory(root, folder):
    return {name: (root / name).read_bytes() for name in sorted(document_paths(root, folder))}


def search_terms(terms):
    tokens = {word.casefold() for word in re.findall(r"[\w-]+", terms)}
    if not tokens:
        raise ValueError("Expected search terms")
    return tokens


def progressive_search(root, config, terms, offset, index):
    """Rank one passage per document without building a library or a receipt."""
    if config["library"]["mode"] != "pure":
        raise ValueError("Progressive search is pure only. Use managed search without --progressive")
    tokens = search_terms(terms)
    folder = config["paths"]["specs"]
    candidates, blockers = set(), []
    if index is not None:
        path = contained(root, index)
        if not path.is_file():
            blockers.append(f"Missing declared spec index: {index}")
        else:
            # Literal paths on relevant rows are hints. The skill resolves richer maps.
            with path.open(encoding="utf-8-sig") as rows:
                reference = re.compile(re.escape(folder) + r"/[\w./-]+\.(?:markdown|md)\b", re.I)
                for row in rows:
                    folded = row.casefold()
                    if any(word in folded for word in tokens):
                        candidates.update(reference.findall(row))
    names = set(document_paths(root, folder))
    if index is not None:
        names.discard(index)
    for missing in sorted(candidates - names):
        blockers.append(f"Check stale index reference: {missing}")
    candidates &= names
    end = offset + (6 if config.get("context_mode") == "compact" else 20)
    total = 0

    def passages():
        nonlocal total
        for name in sorted(candidates) + sorted(names - candidates):
            # Scan outside the map even on a hit. Keep only the best line per file.
            mapped = name in candidates
            score = sum(word in name.casefold() for word in tokens)
            best = (0, 1, "")
            with (root / name).open(encoding="utf-8-sig") as lines:
                for number, line in enumerate(lines, 1):
                    folded = line.casefold()
                    positions = [pos for word in tokens if (pos := folded.find(word)) >= 0]
                    if number == 1 or len(positions) > best[0]:
                        start = max(0, min(positions, default=0) - 60)
                        best = (len(positions), number, line.rstrip()[start:start + 200])
            if mapped or score or best[0]:
                total += 1
                yield not mapped, -score - best[0], name, best[1], best[2]

    hits = heapq.nsmallest(end, passages())
    return {"index": index, "files_searched": len(names), "blockers": blockers, "total": total,
            "matches": [{"path": p, "line": n, "excerpt": line, "index_hint": not fallback}
                        for fallback, _, p, n, line in hits[offset:end]],
            "next": end if end < total else None}


def changes(before, after):
    reverse = defaultdict(set)
    for receipt in (before, after):
        for consumer, sources in receipt["uses"].items():
            for source in sources:
                reverse[source].add(consumer)
    changed, progress = [], []
    for name in sorted(before["files"].keys() | after["files"].keys()):
        old, new = before["files"].get(name), after["files"].get(name)
        if old != new:
            (progress if old and new and old["content"] == new["content"] else changed).append(name)
    if before["policy"] != after["policy"]:
        changed = sorted(before["files"].keys() | after["files"].keys())
    return {"changed": changed, "progress": progress, "review": closure(reverse, changed)}


class Library:
    def __init__(self, root, config=None):
        self.root = Path(root).resolve(strict=True)
        self.config = config or resolve(self.root)
        self.folder = self.config["paths"]["specs"]
        self.provider = provider_for(self.config)
        self.compact = self.config.get("context_mode") == "compact"
        self.docs = inventory(self.root, self.folder)
        self.policy = {"library": self.config["library"], "root": self.folder,
                       "settings": specification_settings(self.config)}
        if self.provider:
            self.provider.read(self.root, self.policy["settings"], self.docs)
        self.receipt = self.describe(self.docs)
        self.chunk_sources = None

    def describe(self, docs):
        files, uses, blockers, tables, nodes = {}, {}, [], {}, {}
        for name, data in docs.items():
            text = data.decode("utf-8-sig")
            lines = list(markdown(text)) if self.provider else []
            content = self.provider.progress(name, data, lines) if self.provider else data
            raw = sha(data)
            files[name] = {"raw": raw, "content": raw if content is data else sha(content)}
            # Project governance precedes the first feature and isn't a product table.
            if self.config["library"].get("engineering") and name != self.policy["settings"]["constitution"]:
                tables[name] = lines
            refs = set()
            for number, line in lines:
                if line.startswith("Consumes: "):
                    refs.add(line[10:].strip())
                if line.startswith("Test: "):
                    from library_identity import test_link
                    key, node = test_link(name, number, line)
                    if key in nodes:
                        raise ValueError(f"Duplicate ID {key}")
                    nodes[key] = node
                if line.startswith("Unresolved:"):
                    blockers.append(f"{name}:{number} {line}")
            if self.provider:
                self.provider.inspect(name, lines, refs, blockers)
                for key, node in self.provider.identities(self.folder, name, lines):
                    if key in nodes:
                        raise ValueError(f"Duplicate ID {key}")
                    nodes[key] = node
            for ref in sorted(refs - docs.keys()):
                blockers.append(f"{name} missing source {ref}")
            uses[name] = refs

        if tables:
            from engineering import validate
            engineering = validate(tables)
            if engineering.keys() & nodes.keys():
                raise ValueError("Duplicate engineering and test ID")
            nodes.update(engineering)
        for key, node in nodes.items():
            for field in ("parents", "contracts", "verifies", "models", "satisfies"):
                for ref in node.get(field, ()):
                    if ref not in nodes or (node["kind"] == "test" and nodes[ref]["kind"] not in
                                            ("FR", "SC", "NFR", "detail", "case", "system", "linked")):
                        raise ValueError(f"{key} invalid {field} reference {ref}")
                    uses[node["path"]].add(nodes[ref]["path"])
        retired = read_mapping(contained(self.root, ".rflow-retired.json")) if self.provider else {}
        if retired.keys() & nodes.keys():
            raise ValueError("Retired ID reuse")
        result = {"policy": self.policy, "retired": retired, "files": files, "nodes": nodes, "blockers": blockers,
                  "uses": {k: sorted(v - {k}) for k, v in uses.items()}}
        return {**result, "revision": fingerprint(result)}

    def search(self, terms, offset=0):
        tokens = search_terms(terms)
        end = offset + (6 if self.compact else 20)
        total = 0

        def matches():
            nonlocal total
            for name, data in self.docs.items():
                path = name.casefold()
                for number, line in enumerate(data.decode("utf-8-sig").splitlines(), 1):
                    content = line.casefold()
                    score = sum(word in content for word in tokens)
                    if number == 1:
                        score += sum(word in path for word in tokens)
                    if score:
                        total += 1
                        yield -score, name, number, line[:200]

        hits = heapq.nsmallest(end, matches())
        return {"revision": self.receipt["revision"], "files_searched": len(self.docs),
                "blockers": self.receipt["blockers"], "total": total,
                "matches": [{"path": p, "line": n, "excerpt": line} for _, p, n, line in hits[offset:end]],
                "next": end if end < total else None}

    def packets(self, items, feature=None):
        # Suggestions only. Keep a story and its scenarios together even above target.
        groups = defaultdict(list)
        for key, item in items.items():
            groups[item.get("story") or key].append(key)
        limit = 4 if self.compact else 12
        packets = []
        for group in groups.values():
            if not packets or len(packets[-1]) + len(group) > limit:
                packets.append([])
            packets[-1].extend(group)
        chunks = {}
        if feature:
            previous = []
            for number, ids in enumerate(packets, 1):
                name = f"{feature}-{number:03d}" if len(packets) > 1 else feature
                chunks[name] = {"covers": ids, "depends_on": previous}
                previous = [name]
        return {"draft_chunks": chunks, "context": "compact" if self.compact else "standard", "target_items": limit,
                "proposed": packets, "review_oversize": [p for p in packets if len(p) > limit]}


def compare(base, current):
    base = dict(base)
    digest = base.pop("revision", None)
    if fingerprint(base) != digest:
        raise ValueError("Invalid baseline receipt")
    from library_identity import validate_transition
    if any(current["retired"].get(k) != v for k, v in base["retired"].items()):
        raise ValueError("Historical retirement changed")
    decisions = {k: v for k, v in current["retired"].items() if k not in base["retired"]}
    return {"before": digest, "after": current["revision"], **changes(base, current),
            "identities": validate_transition(base, current, decisions)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("inspect")
    actions.add_parser("template")
    actions.add_parser("trace").add_argument("identity")
    actions.add_parser("verify-links")
    actions.add_parser("next-id").add_argument("prefix")
    actions.add_parser("audit").add_argument("baseline", type=Path)
    search = actions.add_parser("search")
    search.add_argument("terms")
    search.add_argument("--offset", type=int, default=0)
    search.add_argument("--progressive", action="store_true", help="Stream pure Markdown, one passage per document")
    search.add_argument("--index", help="Declared repository-relative discovery map for --progressive")
    actions.add_parser("compare").add_argument("baseline", type=Path)
    actions.add_parser("check").add_argument("revision")
    packets = actions.add_parser("packets")
    packets.add_argument("--feature")
    native = actions.add_parser("native-stage", help="Prepare a private workspace for upstream skills")
    native.add_argument("feature")
    native.add_argument("--legacy-approved-constitution", metavar="SHA256",
                        help="Exact bytes verified against an existing project approval record")
    governance = actions.add_parser("native-constitution", help="Stage an finalized project draft for native review")
    for command in (native, governance):
        command.add_argument("--kit", type=Path, help="Pinned Spec Kit installation, default project root")
    for action in ("propose", "migrate", "native-review"):
        command = actions.add_parser(action)
        if action == "native-review":
            command.add_argument("stage")
        command.add_argument("request", type=Path)
        command.add_argument("--approve")
        if action == "propose":
            command.add_argument("--pure", action="store_true", help="Optional Git review of ordinary pure Markdown")
    args = parser.parse_args()
    try:
        if args.action == "search":
            if args.offset < 0:
                raise ValueError("Offset cannot be negative")
            if args.progressive:
                root = args.root.resolve(strict=True)
                result = progressive_search(root, resolve(root), args.terms, args.offset, args.index)
                print(json.dumps(result, indent=2, ensure_ascii=False))
                return int(bool(result["blockers"]))
            if args.index is not None:
                raise ValueError("Use --index with --progressive")
        library = Library(args.root)
        result = library.receipt
        if not library.provider and args.action not in ("inspect", "search", "migrate", "propose"):
            raise ValueError("This operation requires managed mode")
        if args.action == "search":
            result = library.search(args.terms, args.offset)
        elif args.action == "next-id":
            from library_identity import next_id
            result = {"revision": result["revision"], "id": next_id(result, args.prefix)}
        elif args.action == "audit":
            from library_identity import verify_links
            before = read_mapping(args.baseline)
            delta = compare(before, result)
            if before["policy"] != result["policy"]:
                raise ValueError("Library policy changed. Review a repository-wide transition first")
            result = {**delta, **verify_links(library.root, result)}
        elif args.action == "verify-links":
            from library_identity import verify_links
            result = verify_links(library.root, result)
        elif args.action == "trace":
            from library_identity import trace
            result = {**trace(result["nodes"], args.identity), "revision": result["revision"]}
        elif args.action == "check":
            if args.revision != result["revision"]:
                raise ValueError("Stale library receipt. Review changed sources before continuing.")
            result = {"revision": args.revision, "blockers": result["blockers"]}
        elif args.action == "compare":
            result = {**compare(read_mapping(args.baseline), result), "blockers": result["blockers"]}
        elif args.action == "template":
            result = {"template": library.provider.template(library.root)}
        elif args.action == "packets":
            items = result["nodes"] or result["files"]
            if args.feature:
                from speckit import Project
                items = Project(library.root).snapshot(args.feature, library)["items"]
            result = {**library.packets(items, args.feature), "revision": result["revision"], "blockers": result["blockers"]}
        elif args.action in ("native-stage", "native-constitution"):
            from native_spec import stage
            result = stage(library, getattr(args, "feature", None), args.kit,
                           getattr(args, "legacy_approved_constitution", None))
        elif args.action in ("propose", "migrate", "native-review"):
            from library_change import prepare
            result = prepare(library, read_mapping(args.request), args.action, args.approve,
                             pure=getattr(args, "pure", False), stage_name=getattr(args, "stage", None))
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return int(bool(result.get("blockers")))
    except (ValueError, OSError, KeyError, TypeError, ImportError, subprocess.SubprocessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    sys.exit(main())
