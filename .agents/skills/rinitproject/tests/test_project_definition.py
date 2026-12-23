"""Project definitions and readiness are read-only until owner review."""
from pathlib import Path
import sys
import tempfile
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[4]
SHARED = ROOT / ".agents/skills/_rflow_shared"
sys.path.insert(0, str(SHARED / "scripts"))
from library_text import sha
from project_definition import inspect, policy, preview, status
from rflow_config import resolve

EXAMPLE = (SHARED / "project_definition_contract.md").read_bytes().split(b"```rflow-project\n")[1].split(b"```")[0]
DOCUMENT = b"# Project\n\n```rflow-project\n" + EXAMPLE + b"```\n"
MANAGED = {"version": 2, "library": {"mode": "managed", "provider": "speckit"}}


class ProjectTests(unittest.TestCase):
    def setUp(self):
        scratch = ROOT / ".runtime/tmp"
        scratch.mkdir(parents=True, exist_ok=True)
        temp = tempfile.TemporaryDirectory(dir=scratch)
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.config = resolve(self.root)

    def put(self, name, data):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return sha(data)

    def test_project_entrypoints_and_readiness_guide(self):
        skills = SHARED.parent
        init = (skills / "rinitproject/SKILL.md").read_text(encoding="utf-8")
        guide = (skills / "rinitproject/interview.md").read_text(encoding="utf-8")
        state = (skills / "rstate/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("Reject unquoted options", init)
        self.assertIn("Stop without starting a draft", init)
        self.assertIn("Explicit amendment → require an existing source", init)
        self.assertIn("`rfinalize --spec`", init)
        self.assertIn("`rstate project`", state)
        self.assertIn("project_definition.py status", state)
        for trl in range(1, 10):
            self.assertEqual(1, guide.count(f"| {trl} |"))
        self.assertIn("SRS, SDD, STPD, STR and RTM", guide)

    def test_create_review_and_amend_are_read_only(self):
        config = resolve(self.root, project={"version": 2, "paths": {"specs": "rules"}})
        initial = inspect(self.root, config)
        self.assertEqual("rules/project.md", initial["path"])
        self.assertEqual("create", initial["default_action"])
        self.assertEqual("unknown", status(self.root, config, initial)["readiness"])
        candidate = preview(initial, initial["binding"], DOCUMENT)
        self.assertEqual(sha(DOCUMENT), candidate["proposed_sha256"])
        self.assertFalse(list(self.root.iterdir()))
        self.put(initial["path"], DOCUMENT)
        current = inspect(self.root, config)
        self.assertEqual("review", current["default_action"])
        self.assertEqual(candidate["policy"], current["policy"])
        with self.assertRaisesRegex(ValueError, "No project change"):
            preview(current, current["binding"], DOCUMENT)
        amendment = DOCUMENT.replace(b"target_trl: 6", b"target_trl: 7")
        result = preview(current, current["binding"], amendment)
        self.assertEqual(7, result["policy"]["target_trl"])
        self.assertEqual(DOCUMENT, (self.root / current["path"]).read_bytes())
        self.put(current["path"], DOCUMENT + b"Updated prose")
        for stale in [initial, current]:
            with self.assertRaisesRegex(ValueError, "changed"):
                preview(inspect(self.root, config), stale["binding"], amendment)

    def test_managed_authority_and_legacy_prose(self):
        config = resolve(self.root, project=MANAGED)
        source = inspect(self.root, config)
        self.assertEqual(".specify/memory/constitution.md", source["path"])
        self.assertEqual("create", source["default_action"])
        self.put("specs/project.md", DOCUMENT)
        self.assertEqual(source, inspect(self.root, config))
        self.put("rules/policy.md", b"# Approved principles")
        config = resolve(self.root, project={**MANAGED, "specifications": {"constitution": "rules/policy.md"}})
        legacy = inspect(self.root, config)
        self.assertEqual("review", legacy["default_action"])
        self.assertIsNone(legacy["policy"])
        with self.assertRaisesRegex(ValueError, "changed"):
            preview(legacy, source["binding"], DOCUMENT)
        with self.assertRaisesRegex(ValueError, "Missing"):
            preview(legacy, legacy["binding"], b"New prose alone")
        self.assertEqual("unknown", status(self.root, config, legacy)["readiness"])

    def test_targets_and_obligations(self):
        for trl in range(1, 10):
            data = DOCUMENT.replace(b"target_trl: 6", f"target_trl: {trl}".encode())
            self.assertEqual(trl, policy(data)["target_trl"])
        for bad in (b"0", b"10", b"true", b"6.0", b"'4'", b"null"):
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "TRL"):
                policy(DOCUMENT.replace(b"target_trl: 6", b"target_trl: " + bad))
        for old, new in [(b"ultimate_target_trl: 9", b"ultimate_target_trl: 5"),
                         (b"scope:", b"scope: duplicate\nscope:"),
                         (b"operational:", b"field:"), (b"electronics", b"Embedded"),
                         (b"STPD:", b"STR:"), (b"deliverables:", b"approved: 7\ndeliverables:"),
                         (b"Refrigerated cargo alarm", b"")]:
            with self.subTest(new=new), self.assertRaises(ValueError):
                policy(DOCUMENT.replace(old, new))

    def test_only_one_visible_policy_block(self):
        self.assertIsNone(policy(b"<!--\n" + DOCUMENT + b"-->"))
        self.assertIsNone(policy(b"````markdown\n" + DOCUMENT + b"````"))
        for data in (DOCUMENT + DOCUMENT, DOCUMENT[:-4], DOCUMENT.replace(b"```rflow", b"``` rflow")):
            with self.assertRaises(ValueError):
                policy(data)

    def record(self):
        digest = self.put("specs/project.md", DOCUMENT)
        evidence = self.put("results/lab.txt", b"Observed timing")
        approval = self.put("results/decision.txt", b"TRL 4 approval for controller")
        system = {"assessed": None, "approved": None, "evidence": {}, "approval": {}, "gaps": ["Test system"]}
        controller = {"assessed": 5, "approved": 4, "evidence": {"results/lab.txt": evidence},
                      "approval": {"results/decision.txt": approval}, "gaps": []}
        return {"definition_sha256": digest, "scopes": {"system": system, "controller": controller}}

    def read_status(self, record):
        self.put("reports/project-readiness.yml", yaml.safe_dump(record).encode())
        return status(self.root, self.config, inspect(self.root, self.config))

    def test_separate_scope_evidence_and_stale_claims(self):
        record = self.record()
        result = self.read_status(record)
        self.assertEqual("references checked only", result["readiness"])
        self.assertIsNone(result["reported_scopes"]["system"]["approved"])
        self.assertEqual(4, result["reported_scopes"]["controller"]["approved"])
        self.put("results/lab.txt", b"Changed")
        with self.assertRaisesRegex(ValueError, "stale evidence"):
            self.read_status(record)
        self.put("specs/project.md", DOCUMENT + b"Changed")
        with self.assertRaisesRegex(ValueError, "Stale project"):
            self.read_status(record)

    def test_claims_require_separate_approval_and_available_local_evidence(self):
        for delta in ({"assessed": True}, {"approved": 6}, {"approved": 0}, {"approval": {}},
                      {"evidence": {}}, {"evidence": {"../other": "0" * 64}},
                      {"evidence": {"missing": "0" * 64}},
                      {"evidence": {"specs/project.md": sha(DOCUMENT)}},
                      {"approval": {"results/lab.txt": sha(b"Observed timing")}}):
            record = self.record()
            record["scopes"]["controller"].update(delta)
            with self.subTest(delta=delta), self.assertRaises(ValueError):
                self.read_status(record)


if __name__ == "__main__":
    unittest.main()
