from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any, Sequence


REQUIRED_MODULES = ("jsonschema", "referencing", "filelock")
MINIMUM_PYTHON = (3, 9)


def _digest(value: dict[str, Any]) -> str:
    raw = json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def resolve_configured_python(repo_root: Path) -> tuple[str, str]:
    # Bootstrap may be running without the project interpreter's dependencies.
    if os.getenv("RFLOW_PYTHON"):
        return str(repo_root / os.environ["RFLOW_PYTHON"]), "RFLOW_PYTHON"
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_rflow_shared/scripts"))
    try:
        from rflow_config import interpreter
        return interpreter(repo_root)
    except ImportError:
        if os.getenv("CODEX_WORKSPACE_PYTHON"):
            return os.environ["CODEX_WORKSPACE_PYTHON"], "CODEX_WORKSPACE_PYTHON"
        raise RuntimeError("Run with the project interpreter or set RFLOW_PYTHON")
    except (OSError, ValueError) as exc:
        raise RuntimeError(str(exc)) from exc


def probe_runtime(
    executable: str,
    *,
    source: str,
    required_modules: Sequence[str] = REQUIRED_MODULES,
) -> dict[str, Any]:
    resolved = Path(executable).absolute()
    required = list(required_modules)
    if not resolved.is_file():
        payload: dict[str, Any] = {
            "kind": "rbench_controller_runtime_preflight",
            "ok": False,
            "source": source,
            "executable": str(resolved),
            "version": None,
            "minimum_version": ".".join(map(str, MINIMUM_PYTHON)),
            "version_supported": False,
            "required_modules": required,
            "missing_modules": required,
            "import_errors": {},
            "reason": "configured Python executable does not exist",
        }
        payload["identity_sha256"] = _digest(payload)
        return payload
    probe = "\n".join(
        [
            "import importlib,json,sys",
            f"modules={required!r}",
            "errors={}",
            "for name in modules:",
            "    try:",
            "        importlib.import_module(name)",
            "    except Exception as exc:",
            "        errors[name]=f'{type(exc).__name__}: {exc}'",
            "print(json.dumps({'executable':sys.executable,'version':sys.version.split()[0],",
            "'version_info':list(sys.version_info[:3]),'missing_modules':list(errors),",
            "'import_errors':errors},sort_keys=True))",
        ]
    )
    try:
        completed = subprocess.run(
            [str(resolved), "-c", probe],
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        completed = None
        observed: dict[str, Any] = {}
        diagnostic = str(exc)
    else:
        diagnostic = completed.stderr.strip()
        try:
            decoded = json.loads(completed.stdout) if completed.returncode == 0 else {}
            observed = decoded if isinstance(decoded, dict) else {}
        except json.JSONDecodeError:
            observed = {}
    missing = observed.get("missing_modules")
    if not isinstance(missing, list):
        missing = required
    version_info = observed.get("version_info")
    version_supported = (
        isinstance(version_info, list)
        and len(version_info) >= 2
        and tuple(version_info[:2]) >= MINIMUM_PYTHON
    )
    ok = completed is not None and completed.returncode == 0 and not missing and version_supported
    reason = "ok"
    if not ok:
        reason = diagnostic or (
            "configured Python version is unsupported"
            if not version_supported
            else "configured Python runtime lacks required modules"
        )
    payload = {
        "kind": "rbench_controller_runtime_preflight",
        "ok": ok,
        "source": source,
        "executable": str(resolved),
        "version": observed.get("version"),
        "minimum_version": ".".join(map(str, MINIMUM_PYTHON)),
        "version_supported": version_supported,
        "required_modules": required,
        "missing_modules": missing,
        "import_errors": observed.get("import_errors", {}),
        "reason": reason,
    }
    payload["identity_sha256"] = _digest(payload)
    return payload


def ensure_controller_runtime(repo_root: Path, script_path: Path, argv: Sequence[str]) -> None:
    try:
        configured, source = resolve_configured_python(repo_root)
        result = probe_runtime(configured, source=source)
    except RuntimeError as exc:
        result = {
            "kind": "rbench_controller_runtime_preflight",
            "ok": False,
            "source": ".codex/python-runtime.json",
            "executable": None,
            "version": None,
            "minimum_version": ".".join(map(str, MINIMUM_PYTHON)),
            "version_supported": False,
            "required_modules": list(REQUIRED_MODULES),
            "missing_modules": list(REQUIRED_MODULES),
            "import_errors": {},
            "reason": str(exc),
        }
        result["identity_sha256"] = _digest(result)
    if not result["ok"]:
        print(json.dumps(result, sort_keys=True), file=sys.stderr)
        raise SystemExit(2)
    configured_path = Path(result["executable"]).absolute()
    current_path = Path(sys.executable).absolute()
    if os.path.normcase(str(configured_path)) != os.path.normcase(str(current_path)):
        os.execve(
            str(configured_path),
            [str(configured_path), str(script_path.resolve()), *argv],
            os.environ.copy(),
        )
