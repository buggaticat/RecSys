"""Read experiment settings from a YAML file into typed dataclasses."""

from dataclasses import fields, is_dataclass
from pathlib import Path
from typing import Any, TypeVar, get_args, get_origin, get_type_hints

import yaml

Config = TypeVar("Config")


def load_config(path: Path, kind: type[Config]) -> Config:
    """Return `kind` built from the file. Every setting must be present, spelled right, and the right type."""
    try:
        content = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise ValueError(f"{path.name} is not valid YAML: {exc}") from exc
    return _build(content, kind, path.name)


def _build(content: Any, kind: type[Config], where: str) -> Config:
    if not isinstance(content, dict):
        raise ValueError(f"{where} must list settings as `name: value`.")
    expected = [field.name for field in fields(kind)]
    if unknown := [name for name in content if name not in expected]:
        raise ValueError(f"{where} has unknown settings: {', '.join(map(str, unknown))}.")
    if missing := [name for name in expected if name not in content]:
        raise ValueError(f"{where} is missing settings: {', '.join(missing)}.")
    types, settings = get_type_hints(kind), {}
    for name, value in content.items():
        if is_dataclass(types[name]):  # A section with settings of its own.
            settings[name] = _build(value, types[name], f"{where}: {name}")
        elif _fits(value, types[name]):
            settings[name] = value
        else:
            raise ValueError(f"{where}: {name} cannot be {value!r} ({type(value).__name__}).")
    return kind(**settings)


def _fits(value: Any, expected: Any) -> bool:
    if get_origin(expected) is list:
        return type(value) is list and value != [] and all(_fits(item, get_args(expected)[0]) for item in value)
    allowed = get_args(expected) or (expected,)
    # Exact types, so that true is not a number and 3e-3, which YAML reads as text, is caught.
    return type(value) in allowed or (type(value) is int and float in allowed)
