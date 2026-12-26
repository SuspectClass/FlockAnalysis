"""The untracked `config/reports.local.toml`, which overrides the tracked `config/reports.toml`.

Any table can be overridden there, key by key (nested tables merge the same way), so personal paths and
per-checkout choices stay out of the repository. A table that must mean the same in every checkout names the
keys it `locked`: setting one in the local file is an error. A worktree without its own copy uses the main
checkout's."""

from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Any

from .project_root import shared_file

LOCAL_OVERRIDES = "reports.local.toml"


def local_overrides(config: Path) -> Path:
    """The untracked overrides beside `config`: a worktree's own, else the main checkout's."""
    return shared_file(config.with_name(LOCAL_OVERRIDES))


def read(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    with path.open("rb") as stream:
        return tomllib.load(stream)


def merged(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    """`base` with `override` laid over it, key by key, descending into tables."""
    result = dict(base)
    for key, value in override.items():
        result[key] = merged(result[key], value) if isinstance(value, dict) and isinstance(result.get(key), dict) else value
    return result


def table(config: Path, name: str, tracked: dict[str, Any], *, locked: tuple[str, ...] = ()) -> dict[str, Any]:
    """The `[name]` table: `tracked` (as read from `config`) with the local file's overrides laid over it.

    `locked` keys cannot be overridden locally; naming one there raises ValueError."""
    local = local_overrides(config)
    override = read(local).get(name, {})
    if refused := sorted(set(override) & set(locked)):
        raise ValueError(f"{local.name} [{name}] cannot set {', '.join(refused)}; set it in {config.name}, "
                         "which every checkout shares")
    return merged(tracked, override)
