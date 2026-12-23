# Copyright (C) 2026 Clément RACINET
# SPDX-FileCopyrightText: 2026 Clément RACINET
#
# SPDX-License-Identifier: MIT
"""Configuration loading helpers."""

from __future__ import annotations

import tomllib
from collections.abc import Mapping
from typing import TYPE_CHECKING, Literal, cast

from py_init_tools.constants import (
    DEFAULT_GENERATED_MARKER,
    DEFAULT_PACKAGE_DESCRIPTION,
    DEFAULT_SENTINEL_SEARCH_LINES,
)
from py_init_tools.models import InitToolConfig

if TYPE_CHECKING:
    from pathlib import Path


DiscoveryMode = Literal["explicit_all", "classes_functions", "all_public"]

DEFAULT_DISCOVERY_MODE: DiscoveryMode = "classes_functions"

CONFIG_TABLE_NAME = "py-init-tools"

DEFAULT_IGNORED_DIR_NAMES = frozenset(
    {
        "__pycache__",
        ".git",
        ".mypy_cache",
        ".pytest_cache",
        ".ruff_cache",
        ".venv",
        ".pixi",
        "build",
        "dist",
    }
)


def _as_str(value: object, *, default: str) -> str:
    """Return a string config value."""
    if isinstance(value, str):
        return value

    return default


def _as_optional_str(value: object) -> str | None:
    """Return an optional string config value."""
    if value is None:
        return None

    if isinstance(value, str):
        return value

    return None


def _as_bool(value: object, *, default: bool) -> bool:
    """Return a boolean config value."""
    if isinstance(value, bool):
        return value

    return default


def _as_positive_int(value: object, *, default: int) -> int:
    """Return a positive integer configuration value."""
    if isinstance(value, int) and not isinstance(value, bool) and value > 0:
        return value

    return default


def _as_str_list(value: object, *, default: tuple[str, ...] = ()) -> tuple[str, ...]:
    """Return a tuple of strings from a config value."""
    if not isinstance(value, list):
        return default

    items = cast("list[object]", value)

    return tuple(item for item in items if isinstance(item, str))


def _as_discovery_mode(value: object) -> DiscoveryMode:
    """Return a valid discovery mode."""
    valid_modes = {
        "explicit_all",
        "classes_functions",
        "all_public",
    }

    if isinstance(value, str) and value in valid_modes:
        return cast("DiscoveryMode", value)

    return DEFAULT_DISCOVERY_MODE


def _as_str_set(value: object) -> frozenset[str]:
    """Return a frozenset of strings from a config value."""
    return frozenset(_as_str_list(value))


def _as_str_map(value: object) -> dict[str, frozenset[str]]:
    """Return a dictionary mapping strings to string frozensets."""
    if not isinstance(value, Mapping):
        return {}

    mapping = cast("Mapping[object, object]", value)
    result: dict[str, frozenset[str]] = {}

    for key, raw_items in mapping.items():
        if not isinstance(key, str):
            continue

        result[key] = _as_str_set(raw_items)

    return result


def _load_pyproject_data(pyproject_path: Path) -> dict[str, object]:
    """Load raw pyproject.toml data."""
    if not pyproject_path.exists():
        return {}

    with pyproject_path.open("rb") as file:
        data = tomllib.load(file)

    return cast("dict[str, object]", data)


def _get_tool_table(data: Mapping[str, object]) -> dict[str, object]:
    """Return the [tool.py-init-tools] table from pyproject data."""
    tool_table = data.get("tool")

    if not isinstance(tool_table, Mapping):
        return {}

    tool_mapping = cast("Mapping[object, object]", tool_table)
    raw_config = tool_mapping.get(CONFIG_TABLE_NAME)

    if not isinstance(raw_config, Mapping):
        return {}

    return dict(cast("Mapping[str, object]", raw_config))


def _project_name(data: Mapping[str, object]) -> str | None:
    """Return [project] name from pyproject data."""
    project = data.get("project")

    if not isinstance(project, Mapping):
        return None

    project_mapping = cast("Mapping[object, object]", project)

    return _as_optional_str(project_mapping.get("name"))


def _resolve_paths(cwd: Path, paths: tuple[str, ...]) -> tuple[Path, ...]:
    """Resolve string paths relative to the current working directory."""
    return tuple((cwd / path).resolve() for path in paths)


def _configured_paths(
    *,
    cwd: Path,
    cli_paths: tuple[str, ...],
    config_paths: tuple[str, ...],
    default_paths: tuple[str, ...],
) -> tuple[Path, ...]:
    """Resolve CLI paths, then config paths, then defaults."""
    if cli_paths:
        return _resolve_paths(cwd, cli_paths)

    if config_paths:
        return _resolve_paths(cwd, config_paths)

    return _resolve_paths(cwd, default_paths)


def _ignored_dir_names(raw_config: Mapping[str, object]) -> frozenset[str]:
    """Return configured ignored directory names or defaults."""
    configured_names = _as_str_set(raw_config.get("ignored_dir_names"))

    if configured_names:
        return configured_names

    return DEFAULT_IGNORED_DIR_NAMES


def load_config(
    cwd: Path,
    *,
    package_roots: tuple[str, ...] = (),
    test_roots: tuple[str, ...] = (),
) -> InitToolConfig:
    """Load configuration from pyproject.toml and CLI overrides."""
    project_root = cwd.resolve()
    pyproject_data = _load_pyproject_data(
        project_root / "pyproject.toml",
    )
    raw_config = _get_tool_table(pyproject_data)

    configured_package_roots = _as_str_list(
        raw_config.get("package_roots"),
    )
    configured_test_roots = _as_str_list(
        raw_config.get("test_roots"),
    )

    resolved_package_roots = _configured_paths(
        cwd=project_root,
        cli_paths=package_roots,
        config_paths=configured_package_roots,
        default_paths=("src",),
    )
    resolved_test_roots = _configured_paths(
        cwd=project_root,
        cli_paths=test_roots,
        config_paths=configured_test_roots,
        default_paths=(),
    )

    return InitToolConfig(
        project_root=project_root,
        package_roots=resolved_package_roots,
        test_roots=resolved_test_roots,
        package_version=_as_optional_str(
            raw_config.get("package_version"),
        ),
        version_from_metadata=_as_bool(
            raw_config.get("version_from_metadata"),
            default=False,
        ),
        distribution_name=(
            _as_optional_str(raw_config.get("distribution_name"))
            or _project_name(pyproject_data)
        ),
        package_description=_as_str(
            raw_config.get("package_description"),
            default=DEFAULT_PACKAGE_DESCRIPTION,
        ),
        generated_marker=_as_str(
            raw_config.get("generated_marker"),
            default=DEFAULT_GENERATED_MARKER,
        ),
        sentinel_search_lines=_as_positive_int(
            raw_config.get("sentinel_search_lines"),
            default=DEFAULT_SENTINEL_SEARCH_LINES,
        ),
        generate_root_reexports=_as_bool(
            raw_config.get("generate_root_reexports"),
            default=False,
        ),
        reexport_allowlist=_as_str_set(
            raw_config.get("reexport_allowlist"),
        ),
        discovery_mode=_as_discovery_mode(
            raw_config.get("discovery_mode"),
        ),
        export_constants=_as_bool(
            raw_config.get("export_constants"),
            default=False,
        ),
        export_type_aliases=_as_bool(
            raw_config.get("export_type_aliases"),
            default=False,
        ),
        flat_subdirs=_as_str_set(
            raw_config.get("flat_subdirs"),
        ),
        private_names_by_dir=_as_str_map(
            raw_config.get("private_names_by_dir"),
        ),
        private_names_by_module=_as_str_map(
            raw_config.get("private_names_by_module"),
        ),
        ignored_dir_names=_ignored_dir_names(raw_config),
    )
