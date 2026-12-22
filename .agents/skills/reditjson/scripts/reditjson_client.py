"""Cross-platform owner client. Keep start output private to the orchestrator."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "_rflow_shared/scripts"))
from rflow_config import python_path, resolve


def endpoint(root, run_id):
    short = hashlib.sha256(run_id.encode()).hexdigest()[:16]
    runtime = root / resolve(root)["paths"]["runtime"]
    path = runtime / "tmp/reditjson/workers" / short / "endpoint.json"
    if path.resolve() != path:
        raise ValueError("Worker endpoint must be repository-local and not symlinked")
    return path


def request(root, run_id, token, payload):
    meta = json.loads(endpoint(root, run_id).read_text(encoding="utf-8"))
    if (meta["version"] != 2 or meta["host"] != "127.0.0.1" or meta["full_run_id"] != run_id
            or Path(meta["repo_root"]) != root or not token):
        raise ValueError("Untrusted worker endpoint or missing owner token")
    message = dict(payload, version=2, owner_token=token)
    with socket.create_connection(("127.0.0.1", int(meta["port"])), timeout=120) as conn:
        conn.sendall(json.dumps(message, separators=(",", ":")).encode() + b"\n")
        with conn.makefile("rb") as stream:
            result = json.loads(stream.readline())
    if result.get("request_id") != payload.get("request_id"):
        raise ValueError("Worker response identity mismatch")
    return result


def launch(root, run_id, kind, folder, namespace, *, start=False, executable=None):
    python = python_path(root, executable)
    command = [python, str(HERE / "reditjson_worker.py"), "serve" if start else "preflight",
               "--repo-root", str(root), "--execution-kind", kind, "--full-run-id", run_id,
               "--run-folder", folder, "--worktree-namespace", namespace, "--python-executable", python]
    if not start:
        result = subprocess.run(command, capture_output=True, timeout=30, text=True)
        if result.returncode:
            raise RuntimeError(result.stderr.strip())
        return json.loads(result.stdout)
    path = endpoint(root, run_id)
    token = secrets.token_urlsafe(32)
    process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL, env=dict(os.environ, REDITJSON_OWNER_TOKEN=token),
                               start_new_session=os.name != "nt")
    try:
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise RuntimeError("Worker startup failed. Check preflight and existing owner locks.")
            if path.is_file() and json.loads(path.read_text(encoding="utf-8"))["pid"] == process.pid:
                if request(root, run_id, token, {"mode": "status", "request_id": "startup"})["ok"]:
                    return {"pid": process.pid, "endpoint_file": str(path), "python_executable": python,
                            "owner_token": token}
            time.sleep(0.05)
        raise TimeoutError("Timed out waiting for worker")
    except BaseException:
        if process.poll() is None:
            process.kill()
        process.wait()
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["start", "request", "preflight"])
    parser.add_argument("--repo-root", type=Path, default=Path.cwd())
    parser.add_argument("--full-run-id", required=True)
    parser.add_argument("--execution-kind")
    parser.add_argument("--run-folder")
    parser.add_argument("--worktree-namespace")
    parser.add_argument("--python-executable")
    parser.add_argument("--request-file", type=Path)
    args = parser.parse_args()
    root = args.repo_root.resolve()
    if args.action == "request":
        payload = json.loads(args.request_file.read_text(encoding="utf-8")) if args.request_file else json.load(sys.stdin)
        result = request(root, args.full_run_id, os.environ.get("REDITJSON_OWNER_TOKEN"), payload)
    else:
        if not all((args.execution_kind, args.run_folder, args.worktree_namespace)):
            parser.error("Specify --execution-kind, --run-folder and --worktree-namespace")
        result = launch(root, args.full_run_id, args.execution_kind, args.run_folder,
                        args.worktree_namespace, start=args.action == "start", executable=args.python_executable)
    print(json.dumps(result))
    return 0 if result.get("ok", True) else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, RuntimeError, KeyError, subprocess.TimeoutExpired) as exc:
        sys.exit(str(exc))
