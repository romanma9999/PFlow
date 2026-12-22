from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[4]
SCRIPT = REPO_ROOT / ".agents/skills/_rflow_shared/scripts/validate_flowspec_workflow.py"
spec = importlib.util.spec_from_file_location("flowspec_validator", SCRIPT)
assert spec is not None and spec.loader is not None
module = importlib.util.module_from_spec(spec)
sys.modules["flowspec_validator"] = module
spec.loader.exec_module(module)


def wave(
    wave_id: str,
    order: int,
    chunk_ids: list[str],
    *,
    dependencies: list[str] | None = None,
    batch_source_order_path: str | None = None,
    independence_assessment_path: str | None = None,
    batch_index_path: str | None = None,
    safe_max_concurrency: int = 1,
    plan_copy_metadata_paths: list[str] | None = None,
) -> dict[str, object]:
    return {
        "wave_id": wave_id,
        "order": order,
        "chunk_ids": chunk_ids,
        "plan_copy_metadata_paths": (
            plan_copy_metadata_paths
            if plan_copy_metadata_paths is not None
            else [f"plans/{chunk_id}.yml" for chunk_id in chunk_ids]
        ),
        "dependencies": dependencies or [],
        "batch_source_order_path": batch_source_order_path,
        "independence_assessment_path": independence_assessment_path,
        "batch_index_path": batch_index_path,
        "wave_safe_max_concurrency": safe_max_concurrency,
    }


class FlowSpecWaveArchitectureTests(unittest.TestCase):
    def test_dependencies_are_between_sequential_waves(self) -> None:
        document = {
            "waves": [
                wave("wave-001", 1, ["alpha"]),
                wave("wave-002", 2, ["beta"], dependencies=["wave-001"]),
            ]
        }
        module.validate_wave_architecture(document, REPO_ROOT)

    def test_forward_dependency_is_rejected(self) -> None:
        document = {
            "waves": [
                wave("wave-001", 1, ["alpha"], dependencies=["wave-002"]),
                wave("wave-002", 2, ["beta"]),
            ]
        }
        with self.assertRaisesRegex(module.CheckFailure, "earlier sequential waves"):
            module.validate_wave_architecture(document, REPO_ROOT)

    def test_single_child_wave_rejects_batch_metadata(self) -> None:
        document = {
            "waves": [
                wave(
                    "wave-001",
                    1,
                    ["alpha"],
                    batch_source_order_path="batch-source-order.yml",
                )
            ]
        }
        with self.assertRaisesRegex(module.CheckFailure, "must not carry batch metadata"):
            module.validate_wave_architecture(document, REPO_ROOT)

    def test_multi_child_wave_requires_valid_independence_evidence(self) -> None:
        document = {
            "waves": [
                wave(
                    "wave-001",
                    1,
                    ["alpha", "beta"],
                    batch_source_order_path=(
                        ".agents/skills/rexecbatch/tests/fixtures/valid-basic/"
                        "batch-source-order.yml"
                    ),
                    independence_assessment_path=(
                        ".agents/skills/rexecbatch/tests/fixtures/valid-basic/"
                        "independence-assessment.yml"
                    ),
                    safe_max_concurrency=2,
                )
            ]
        }
        module.validate_wave_architecture(document, REPO_ROOT)

    def test_chunk_cannot_appear_in_multiple_waves(self) -> None:
        document = {
            "waves": [
                wave(
                    f"wave-{index:03d}",
                    index,
                    ["alpha"],
                    dependencies=[] if index == 1 else ["wave-001"],
                    plan_copy_metadata_paths=[f"plans/{index}.yml"],
                )
                for index in (1, 2)
            ]
        }
        with self.assertRaisesRegex(module.CheckFailure, "more than one wave"):
            module.validate_wave_architecture(document, REPO_ROOT)


if __name__ == "__main__":
    unittest.main()
