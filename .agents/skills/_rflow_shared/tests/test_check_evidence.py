from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import unittest
import uuid


REPO_ROOT = Path(__file__).resolve().parents[4]
SHARED_SCRIPTS = REPO_ROOT / ".agents/skills/_rflow_shared/scripts"
SHARED_TESTS = REPO_ROOT / ".agents/skills/_rflow_shared/tests"
for path in (SHARED_SCRIPTS, SHARED_TESTS):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from execution_runtime import (  # noqa: E402
    ExecutionValidationError,
    check_evidence_reuse_reason,
    reuse_expectations,
    document_digest,
    file_digest,
    procedure_digest,
    read_json,
    validate_judge_assignment,
    validate_judge_exchange,
    validate_schema,
)
from execution_test_helpers import (  # noqa: E402
    git,
    initialize_git_repo,
    judge_assignment,
    judge_result,
    remove_test_path,
)


RUNNER = SHARED_SCRIPTS / "run_check_evidence.py"
TEST_ROOT = REPO_ROOT / ".runtime/tmp/check-evidence-tests"


class CheckEvidenceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.root = TEST_ROOT / uuid.uuid4().hex
        self.base, self.candidate_commit = initialize_git_repo(self.root)
        self.run_id = "evidence-run"
        self.short_id = hashlib.sha256(self.run_id.encode()).hexdigest()[:16]
        self.run_folder = f"prompts/group/runs/{self.run_id}"
        self.output = f"{self.run_folder}/evidence/check-1.json"

    def tearDown(self) -> None:
        remove_test_path(self.root)

    def run_evidence(self, *extra: str, code: str = "print('candidate verified')") -> subprocess.CompletedProcess[str]:
        command = [
            sys.executable,
            str(RUNNER),
            "--repo-root",
            str(self.root),
            "--run-folder",
            self.run_folder,
            "--run-id",
            self.run_id,
            "--check-id",
            "check-1",
            "--base-commit",
            self.base,
            "--candidate-commit",
            self.candidate_commit,
            "--procedure",
            "verify exact candidate",
            "--stage",
            "candidate",
            "--lifecycle",
            "retained",
            "--environment",
            "fixture-runtime-v1",
            "--output",
            self.output,
            *extra,
            "--",
            sys.executable,
            "-c",
            code,
        ]
        return subprocess.run(
            command,
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_failed_receipt_cannot_support_a_reused_pass(self) -> None:
        failed = self.run_evidence(code="raise SystemExit(1)")
        self.assertEqual(1, failed.returncode, failed.stderr)
        path = self.root / self.output
        receipt = read_json(path)
        self.assertEqual("failed", receipt["status"])
        assignment = judge_assignment(
            receipt["candidate_identity"], self.run_id, self.short_id,
            base_tree=git(self.root, "rev-parse", f"{self.base}^{{tree}}"),
        )
        assignment["check_evidence_refs"] = [
            {"check_id": "check-1", "artifact_ref": self.output, "sha256": file_digest(path)}
        ]
        assignment["assignment_digest"] = document_digest(assignment, omit=("assignment_digest",))
        verdict = judge_result(assignment)
        check = verdict["verdict_payload"]["check_results"][0]
        check.update(execution="rerun", rerun_reason="insufficient", evidence_ref=self.output)
        validate_judge_exchange(assignment, verdict, repo_root=self.root)
        check.update(execution="reused", rerun_reason=None)
        with self.assertRaises(ExecutionValidationError):
            validate_judge_exchange(assignment, verdict, repo_root=self.root)

    def test_reuse_requires_matching_request_and_intact_logs(self) -> None:
        self.assertEqual(0, self.run_evidence().returncode)
        path = self.root / self.output
        original = path.read_bytes()
        log = self.root / read_json(path)["stdout"]["path"]
        for extra in (("--nondeterministic",), ("--stage", "ci"), ("--check-id", "other"),
                      ("--lifecycle", "none"), ("--produced-artifact", self.run_folder + "/report")):
            with self.subTest(extra=extra):
                result = self.run_evidence("--reuse-from", self.output, *extra)
                self.assertEqual(2, result.returncode, result.stdout)
                self.assertIn("fresh", result.stderr)
                self.assertEqual(original, path.read_bytes())
        log.write_bytes(b"x" * log.stat().st_size)
        self.assertEqual(2, self.run_evidence("--reuse-from", self.output).returncode)
        log.unlink()
        fresh = self.run_folder + "/evidence/retry.json"
        result = self.run_evidence("--reuse-from", self.output, "--output", fresh)
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIn("WROTE", result.stdout)
        self.assertEqual(original, path.read_bytes())

    def test_reuse_verifies_produced_artifact_bytes(self) -> None:
        report = self.run_folder + "/report.txt"
        code = f"from pathlib import Path; Path({report!r}).write_text('OK')"
        args = ("--produced-artifact", report)
        first = self.run_evidence(*args, code=code)
        self.assertEqual(0, first.returncode, first.stderr)
        reuse = (*args, "--reuse-from", self.output)
        self.assertIn("REUSED", self.run_evidence(*reuse, code=code).stdout)
        (self.root / report).write_text("NO", encoding="utf-8")
        result = self.run_evidence(*reuse, code=code)
        self.assertEqual(2, result.returncode)
        self.assertIn("RERUN_REQUIRED", result.stdout)
        self.assertEqual(b"NO", (self.root / report).read_bytes())

    def test_existing_receipt_or_log_blocks_execution(self) -> None:
        path = self.root / self.output
        path.parent.mkdir(parents=True)
        for existing in (path, path.with_suffix(".stdout.txt"), path.with_suffix(".stderr.txt")):
            with self.subTest(existing=existing):
                existing.write_bytes(b"previous attempt")
                result = self.run_evidence(code="open('ran', 'w').close()")
                self.assertEqual(2, result.returncode)
                self.assertFalse((self.root / "ran").exists())
                self.assertEqual(b"previous attempt", existing.read_bytes())
                existing.unlink()

    def test_clean_checkout_switch_cannot_publish_evidence(self) -> None:
        result = self.run_evidence(code=(
            f"import subprocess; subprocess.run(['git', 'checkout', '--detach', '{self.base}'], check=True)"
        ))
        self.assertEqual(self.base, git(self.root, "rev-parse", "HEAD"))
        self.assertEqual(2, result.returncode)
        self.assertIn("HEAD", result.stderr)
        self.assertFalse((self.root / self.output).exists())

    def test_runner_binds_outputs_to_exact_candidate_and_reuses_once(self) -> None:
        first = self.run_evidence()
        self.assertEqual(0, first.returncode, first.stderr)
        evidence_path = self.root / self.output
        evidence = read_json(evidence_path)
        validate_schema(evidence, "check_evidence")
        self.assertEqual(self.candidate_commit, evidence["candidate_identity"]["candidate_commit"])
        self.assertEqual(procedure_digest("verify exact candidate"), evidence["procedure_digest"])
        self.assertRegex(evidence["executed_command_digest"], r"^[0-9a-f]{64}$")
        self.assertEqual(sys.executable, evidence["executed_argv"][0])
        self.assertTrue(evidence["reuse_eligible"])
        self.assertTrue((self.root / evidence["stdout"]["path"]).is_file())

        second = self.run_evidence("--reuse-from", self.output)
        self.assertEqual(0, second.returncode, second.stderr)
        self.assertIn("REUSED", second.stdout)

    def test_reuse_rejects_changed_candidate_procedure_environment_and_quality(self) -> None:
        result = self.run_evidence()
        self.assertEqual(0, result.returncode, result.stderr)
        evidence = read_json(self.root / self.output)
        candidate = evidence["candidate_identity"]
        fingerprint = evidence["environment_fingerprint"]
        digest = evidence["procedure_digest"]
        command_digest = evidence["executed_command_digest"]

        self.assertIsNone(check_evidence_reuse_reason(
            evidence,
            candidate=candidate,
            expected_procedure_digest=digest,
            expected_command_digest=command_digest,
            environment_fingerprint=fingerprint,
        ))
        altered_candidate = copy.deepcopy(candidate)
        altered_candidate["candidate_tree"] = "f" * 40
        self.assertEqual("stale_candidate", check_evidence_reuse_reason(
            evidence,
            candidate=altered_candidate,
            expected_procedure_digest=digest,
            expected_command_digest=command_digest,
            environment_fingerprint=fingerprint,
        ))
        self.assertEqual("stale_procedure", check_evidence_reuse_reason(
            evidence,
            candidate=candidate,
            expected_procedure_digest="0" * 64,
            expected_command_digest=command_digest,
            environment_fingerprint=fingerprint,
        ))
        self.assertEqual("stale_procedure", check_evidence_reuse_reason(
            evidence,
            candidate=candidate,
            expected_procedure_digest=digest,
            expected_command_digest="0" * 64,
            environment_fingerprint=fingerprint,
        ))
        self.assertEqual("stale_environment", check_evidence_reuse_reason(
            evidence,
            candidate=candidate,
            expected_procedure_digest=digest,
            expected_command_digest=command_digest,
            environment_fingerprint="0" * 64,
        ))
        nondeterministic = copy.deepcopy(evidence)
        nondeterministic["deterministic"] = False
        nondeterministic["reuse_eligible"] = False
        self.assertEqual("nondeterministic", check_evidence_reuse_reason(
            nondeterministic,
            candidate=candidate,
            expected_procedure_digest=digest,
            expected_command_digest=command_digest,
            environment_fingerprint=fingerprint,
        ))
        insufficient = copy.deepcopy(evidence)
        insufficient["status"] = "failed"
        insufficient["exit_status"] = 1
        insufficient["reuse_eligible"] = False
        self.assertEqual("insufficient", check_evidence_reuse_reason(
            insufficient,
            candidate=candidate,
            expected_procedure_digest=digest,
            expected_command_digest=command_digest,
            environment_fingerprint=fingerprint,
        ))
        corrupt = copy.deepcopy(evidence)
        del corrupt["procedure_digest"]
        self.assertEqual("corrupt", check_evidence_reuse_reason(
            corrupt,
            candidate=candidate,
            expected_procedure_digest=digest,
            expected_command_digest=command_digest,
            environment_fingerprint=fingerprint,
        ))

    def test_judge_reuses_valid_receipt_but_remains_verdict_authority(self) -> None:
        result = self.run_evidence()
        self.assertEqual(0, result.returncode, result.stderr)
        evidence_path = self.root / self.output
        candidate = read_json(evidence_path)["candidate_identity"]
        base_tree = git(self.root, "rev-parse", f"{self.base}^{{tree}}")
        assignment = judge_assignment(
            candidate,
            self.run_id,
            self.short_id,
            base_tree=base_tree,
        )
        assignment["check_evidence_refs"] = [{
            "check_id": "check-1",
            "artifact_ref": self.output,
            "sha256": file_digest(evidence_path),
            "expected": reuse_expectations([sys.executable, "-c", "print('candidate verified')"],
                                           ["fixture-runtime-v1"], []),
        }]
        assignment["assignment_digest"] = document_digest(
            assignment,
            omit=("assignment_digest",),
        )
        validate_judge_assignment(assignment, repo_root=self.root)

        verdict = judge_result(assignment)
        check_result = verdict["verdict_payload"]["check_results"][0]
        check_result["evidence_ref"] = self.output
        check_result["execution"] = "reused"
        with self.assertRaisesRegex(ExecutionValidationError, "repository verification"):
            validate_judge_exchange(assignment, verdict)
        validate_judge_exchange(assignment, verdict, repo_root=self.root)
        self.assertEqual("ACCEPT", verdict["verdict_payload"]["decision"])

        rerun = judge_result(assignment)
        rerun["verdict_payload"]["check_results"][0].update({
            "evidence_ref": self.output,
            "execution": "rerun",
            "rerun_reason": "disputed",
        })
        validate_judge_exchange(assignment, rerun, repo_root=self.root)
        missing_reason = copy.deepcopy(rerun)
        missing_reason["verdict_payload"]["check_results"][0]["rerun_reason"] = None
        with self.assertRaises(ExecutionValidationError):
            validate_judge_exchange(assignment, missing_reason, repo_root=self.root)

        corrupt_ref = copy.deepcopy(assignment)
        corrupt_ref["check_evidence_refs"][0]["sha256"] = "0" * 64
        corrupt_ref["assignment_digest"] = document_digest(
            corrupt_ref,
            omit=("assignment_digest",),
        )
        with self.assertRaisesRegex(ExecutionValidationError, "digest mismatch"):
            validate_judge_assignment(corrupt_ref, repo_root=self.root)

        stale = copy.deepcopy(assignment)
        stale["required_checks"][0]["procedure"] = "different procedure"
        stale["assignment_digest"] = document_digest(stale, omit=("assignment_digest",))
        with self.assertRaisesRegex(ExecutionValidationError, "procedure is stale"):
            validate_judge_assignment(stale, repo_root=self.root)

        # Even a correctly referenced receipt may contradict its own command.
        receipt = read_json(evidence_path)
        receipt["executed_argv"] = ["different-command"]
        evidence_path.write_text(json.dumps(receipt), encoding="utf-8")
        assignment["check_evidence_refs"][0]["sha256"] = file_digest(evidence_path)
        assignment["assignment_digest"] = document_digest(assignment, omit=("assignment_digest",))
        verdict = judge_result(assignment)
        verdict["verdict_payload"]["check_results"][0].update(execution="reused", evidence_ref=self.output)
        with self.assertRaisesRegex(ExecutionValidationError, "command digest mismatch"):
            validate_judge_exchange(assignment, verdict, repo_root=self.root)
        self.assertIn("reason=corrupt", self.run_evidence("--reuse-from", self.output).stdout)

    def test_self_consistent_receipt_cannot_override_the_judge_request(self):
        from rflow_runtime.evidence import canonical_digest
        self.assertEqual(0, self.run_evidence().returncode)
        path = self.root / self.output
        original = read_json(path)
        argv = [sys.executable, "-c", "print('candidate verified')"]
        for case, reason in (("argv", "stale_procedure"), ("environment", "stale_environment"),
                             ("output", "stale_procedure"), ("unbound", "Missing reuse expectations")):
            with self.subTest(case=case):
                receipt = copy.deepcopy(original)
                expected = reuse_expectations(argv, ["fixture-runtime-v1"], [])
                if case == "argv":
                    receipt["executed_argv"] = ["different-command"]
                    receipt["executed_command_digest"] = canonical_digest(receipt["executed_argv"])
                elif case == "environment":
                    receipt["environment_fingerprint"] = "e" * 64
                elif case == "output":
                    expected["expected_artifacts"] = [self.run_folder + "/report"]
                path.write_text(json.dumps(receipt))
                assignment = judge_assignment(receipt["candidate_identity"], self.run_id, self.short_id,
                                              base_tree=git(self.root, "rev-parse", f"{self.base}^{{tree}}"))
                ref = {"check_id": "check-1", "artifact_ref": self.output, "sha256": file_digest(path)}
                if case != "unbound":
                    ref["expected"] = expected
                    self.assertEqual(reason, check_evidence_reuse_reason(
                        receipt, candidate=receipt["candidate_identity"],
                        expected_procedure_digest=receipt["procedure_digest"], **expected))
                assignment["check_evidence_refs"] = [ref]
                assignment["assignment_digest"] = document_digest(assignment, omit=("assignment_digest",))
                verdict = judge_result(assignment)
                verdict["verdict_payload"]["check_results"][0].update(execution="reused", evidence_ref=self.output)
                with self.assertRaisesRegex(ExecutionValidationError, reason):
                    validate_judge_exchange(assignment, verdict, repo_root=self.root)

    def test_run_scoped_inventory_and_ci_deferral_are_explicit(self) -> None:
        result = self.run_evidence("--lifecycle", "run_scoped")
        self.assertEqual(0, result.returncode, result.stderr)
        evidence_path = self.root / self.output
        candidate = read_json(evidence_path)["candidate_identity"]
        base_tree = git(self.root, "rev-parse", f"{self.base}^{{tree}}")
        assignment = judge_assignment(candidate, self.run_id, self.short_id, base_tree=base_tree)
        assignment["required_checks"][0]["lifecycle"] = "run_scoped"
        assignment["acceptance_criteria"][0]["verification_horizon"] = "task_only"
        assignment["run_scoped_check_ids"] = ["check-1"]
        assignment["check_evidence_refs"] = [{
            "check_id": "check-1",
            "artifact_ref": self.output,
            "sha256": file_digest(evidence_path),
            "expected": reuse_expectations([sys.executable, "-c", "print('candidate verified')"],
                                           ["fixture-runtime-v1"], []),
        }]
        assignment["assignment_digest"] = document_digest(assignment, omit=("assignment_digest",))
        validate_judge_assignment(assignment, repo_root=self.root)
        verdict = judge_result(assignment)
        verdict["verdict_payload"]["check_results"][0].update({
            "evidence_ref": self.output,
            "execution": "reused",
        })
        validate_judge_exchange(assignment, verdict, repo_root=self.root)

        run_scoped_source = self.root / self.run_folder / "run-scoped/check-1-test.py"
        run_scoped_source.parent.mkdir(parents=True, exist_ok=True)
        run_scoped_source.write_text("assert True\n", encoding="utf-8")
        run_scoped_source.unlink()
        self.assertFalse(run_scoped_source.exists())
        self.assertTrue(evidence_path.is_file())
        self.assertEqual(self.candidate_commit, git(self.root, "rev-parse", "HEAD"))
        self.assertEqual("", git(self.root, "status", "--porcelain", "--untracked-files=no"))

        broken_inventory = copy.deepcopy(assignment)
        broken_inventory["run_scoped_check_ids"] = []
        broken_inventory["assignment_digest"] = document_digest(
            broken_inventory,
            omit=("assignment_digest",),
        )
        with self.assertRaisesRegex(ExecutionValidationError, "run-scoped inventory"):
            validate_judge_assignment(broken_inventory)

        ci_assignment = judge_assignment(candidate, self.run_id, self.short_id, base_tree=base_tree)
        ci_assignment["required_checks"][0]["stage"] = "ci"
        ci_assignment["assignment_digest"] = document_digest(
            ci_assignment,
            omit=("assignment_digest",),
        )
        ci_verdict = judge_result(ci_assignment)
        check_result = ci_verdict["verdict_payload"]["check_results"][0]
        check_result.update({
            "status": "not_run",
            "direct_evidence": "Deferred to the named CI reporting gate.",
            "execution": "deferred",
        })
        with self.assertRaisesRegex(ExecutionValidationError, "deferred CI"):
            validate_judge_exchange(ci_assignment, ci_verdict)
        ci_assignment["required_checks"].append(dict(ci_assignment["required_checks"][0], id="local", stage="candidate"))
        ci_assignment["acceptance_criteria"][0]["check_ids"].append("local")
        ci_assignment["assignment_digest"] = document_digest(ci_assignment, omit=("assignment_digest",))
        ci_verdict = judge_result(ci_assignment)
        results = ci_verdict["verdict_payload"]["check_results"]
        results.append(dict(results[0], check_id="local"))
        results[0] = check_result
        validate_judge_exchange(ci_assignment, ci_verdict)

        local_assignment = judge_assignment(candidate, self.run_id, self.short_id, base_tree=base_tree)
        local_verdict = judge_result(local_assignment)
        local_verdict["verdict_payload"]["check_results"][0].update({
            "status": "not_run",
            "direct_evidence": "Improperly deferred.",
            "execution": "deferred",
        })
        with self.assertRaisesRegex(ExecutionValidationError, "Only CI-stage"):
            validate_judge_exchange(local_assignment, local_verdict)


if __name__ == "__main__":
    unittest.main()
