"""Common batch limits and repository-relative write ownership."""

from pathlib import Path, PurePosixPath

from rflow_config import concurrency_limit


class BatchError(RuntimeError):
    pass


def effective_concurrency(user_cap: int, independence_safe_cap: int, platform_capacity: int) -> int:
    values = (user_cap, independence_safe_cap, platform_capacity)
    if any(type(value) is not int or value < 1 for value in values):
        raise BatchError("Concurrency caps must be positive integers")
    return concurrency_limit(*values)


def validate_concurrency(requested: int, safe_max: int, config: dict) -> None:
    """Check the static limits. Live capacity is rechecked at dispatch."""
    limit = effective_concurrency(requested, safe_max, config["execution"]["max_concurrency"])
    if requested != limit:
        raise BatchError(f"Requested concurrency exceeds the permitted maximum of {limit}")


def ownership_path(raw: str, root: Path) -> PurePosixPath:
    """Collapse redundant separators and dots without requiring future outputs to exist."""
    path = PurePosixPath(raw.replace("\\", "/"))
    if (path.is_absolute() or not path.parts or ".." in path.parts or ":" in raw
            or any(not part.isprintable() or part.endswith((" ", ".")) for part in path.parts)):
        raise BatchError(f"Expected an unambiguous repository-relative ownership path: {raw!r}")
    current = root
    for part in path.parts:
        current /= part
        if current.is_symlink():
            raise BatchError(f"Ownership path crosses a symlink: {raw!r}")
    return path


def ownership_overlaps(left: PurePosixPath, right: PurePosixPath) -> bool:
    return left.is_relative_to(right) or right.is_relative_to(left)
