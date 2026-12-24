"""Worker model and effort settings, resume compatibility and judge selection."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable

from rflow_config import ALIASES, execution_settings
from rflow_project import CONFIG
from rflow_flags import resolve_flags

from .documents import ExecutionValidationError


_EXECUTOR = CONFIG["roles"]["executor"]
WORKER_MODEL_ALIASES = dict(CONFIG.get("model_ids", ALIASES))
DEFAULT_WORKER_MODEL = next((k for k, v in WORKER_MODEL_ALIASES.items() if v == _EXECUTOR["model"]), _EXECUTOR["model"])
WORKER_MODEL_ALIASES.setdefault(DEFAULT_WORKER_MODEL, _EXECUTOR["model"])
DEFAULT_WORKER_EFFORT = _EXECUTOR["effort"]
WORKER_REASONING_EFFORTS = (
    "low",
    "medium",
    "high",
    "xhigh",
    "max",
    "ultra", "inherit",
)
_WORKER_SETTING_OMITTED = object()


def effective_strict_judge(state: dict[str, Any]) -> bool:
    """Read the one intentional legacy default without mutating durable state."""
    value = state.get("strict_judge", False)
    if not isinstance(value, bool):
        raise ExecutionValidationError("strict_judge must be a boolean")
    return value


def worker_runtime_config(
    worker_model: Any = _WORKER_SETTING_OMITTED,
    worker_effort: Any = _WORKER_SETTING_OMITTED,
) -> dict[str, str]:
    """Validate and resolve worker-only runtime settings before dispatch."""
    model = DEFAULT_WORKER_MODEL if worker_model is _WORKER_SETTING_OMITTED else worker_model
    effort = DEFAULT_WORKER_EFFORT if worker_effort is _WORKER_SETTING_OMITTED else worker_effort
    if CONFIG["capabilities"]["model_selection"] == "disabled" and (model != "inherit" or effort != "inherit"):
        raise ExecutionValidationError("Worker model selection is disabled")
    if not isinstance(model, str) or model not in WORKER_MODEL_ALIASES:
        supported = ", ".join(WORKER_MODEL_ALIASES)
        raise ExecutionValidationError(
            f"Unsupported worker model {model!r}; expected one of: {supported}"
        )
    if (CONFIG.get("configuration") and CONFIG["environment"]["platform"] == "copilot"
            and WORKER_MODEL_ALIASES[model] != _EXECUTOR["model"]):
        raise ExecutionValidationError("Copilot executor is pinned. Change its model with rinitrepo models.")
    if not isinstance(effort, str) or effort not in WORKER_REASONING_EFFORTS:
        supported = ", ".join(WORKER_REASONING_EFFORTS)
        raise ExecutionValidationError(
            f"Unsupported worker effort {effort!r}; expected one of: {supported}"
        )
    return {
        "worker_model": model,
        "worker_runtime_model": WORKER_MODEL_ALIASES[model],
        "worker_effort": effort,
    }


@dataclass(frozen=True)
class WorkerRuntimeInvocation:
    arguments: tuple[str, ...]
    worker_model: str
    worker_runtime_model: str
    worker_effort: str
    model_explicit: bool
    effort_explicit: bool


def parse_worker_runtime_invocation(
    argv: Iterable[str],
    *,
    resume_state: dict[str, Any] | None = None,
    skill: str | None = None,
) -> WorkerRuntimeInvocation:
    """Parse rexecplan worker flags and resolve new-run or resume settings."""
    tokens = list(argv)
    if any(not isinstance(token, str) for token in tokens):
        raise ExecutionValidationError("rexecplan arguments must be strings")
    batch = (resume_state or {}).get("kind") == "batch_run" or any(
        t.endswith("batch-index.md") for t in tokens)
    skill = skill or ("rexecbatch" if batch else "rexecplan")
    if skill not in ("rexecplan", "rexecbatch"):
        raise ExecutionValidationError("Expected rexecplan or rexecbatch")
    try:
        resolved = resolve_flags(CONFIG, skill, tokens, resume=resume_state is not None)
    except ValueError as exc:
        raise ExecutionValidationError(str(exc)) from exc
    values = resolved["values"]
    requested_model, requested_effort = values["model"], values["effort"]
    model_explicit = resolved["sources"]["model"] == "explicit"
    effort_explicit = resolved["sources"]["effort"] == "explicit"
    arguments = resolved["arguments"]
    strict = values["assurance"] == "strict"
    cap = values.get("max_concurrency")
    if resume_state is not None:
        if (resolved["sources"]["assurance"] == "explicit" and values["assurance"] != "auto"
                and strict != effective_strict_judge(resume_state)):
            raise ExecutionValidationError("Assurance conflicts with the persisted run")
        strict = effective_strict_judge(resume_state)
        saved = resume_state.get("concurrency", {}).get("user_cap")
        if cap is not None and cap != saved:
            raise ExecutionValidationError("Concurrency conflicts with the persisted run")
        cap = saved
    if strict:
        arguments.append("--strict-judge")
    if cap is not None:
        arguments.extend(["--max-concurrency", str(cap)])
    effective = (
        worker_runtime_config(
            requested_model if requested_model is not None else DEFAULT_WORKER_MODEL,
            requested_effort if requested_effort is not None else DEFAULT_WORKER_EFFORT,
        )
        if resume_state is None
        else resolve_resume_worker_runtime(
            resume_state,
            requested_model=requested_model,
            requested_effort=requested_effort,
        )
    )
    return WorkerRuntimeInvocation(
        arguments=tuple(arguments),
        worker_model=effective["worker_model"],
        worker_runtime_model=effective["worker_runtime_model"],
        worker_effort=effective["worker_effort"],
        model_explicit=model_explicit,
        effort_explicit=effort_explicit,
    )


def effective_worker_runtime(state: dict[str, Any]) -> dict[str, str]:
    """Read worker runtime settings with the intentional legacy defaults."""
    if "settings" in state and state["settings"] != execution_settings(CONFIG):
        raise ExecutionValidationError("Settings changed since execution began. Restore the original configuration.")
    return worker_runtime_config(
        state.get("worker_model", "sol"),
        state.get("worker_effort", "medium"),
    )


def resolve_resume_worker_runtime(
    state: dict[str, Any],
    *,
    requested_model: Any = None,
    requested_effort: Any = None,
) -> dict[str, str]:
    """Reject explicit resume overrides that differ from durable run settings."""
    effective = effective_worker_runtime(state)
    requested = worker_runtime_config(
        effective["worker_model"] if requested_model is None else requested_model,
        effective["worker_effort"] if requested_effort is None else requested_effort,
    )
    if requested_model is not None and requested["worker_model"] != effective["worker_model"]:
        raise ExecutionValidationError(
            "Requested worker model conflicts with the persisted cohesive run"
        )
    if requested_effort is not None and requested["worker_effort"] != effective["worker_effort"]:
        raise ExecutionValidationError(
            "Requested worker effort conflicts with the persisted cohesive run"
        )
    return effective


def worker_spawn_parameters(state: dict[str, Any]) -> dict[str, str]:
    """Project the zero-history runtime arguments for creation or reconstruction."""
    effective = effective_worker_runtime(state)
    agent = "rflow_executor"
    if CONFIG.get("configuration"):
        agent = {"codex": "rflow_local_executor", "copilot": "rflow-local-executor"}.get(
            CONFIG["environment"]["platform"], agent)
    params = {
        "agent_type": agent,
        "fork_turns": "none",
        "model": effective["worker_runtime_model"],
        "reasoning_effort": effective["worker_effort"],
    }
    return {k: v for k, v in params.items() if v != "inherit"}
