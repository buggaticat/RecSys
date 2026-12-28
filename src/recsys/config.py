"""Read experiment settings from a YAML file into a typed dataclass."""

from dataclasses import fields
from pathlib import Path
from typing import Any, TypeVar, get_args, get_type_hints

import yaml

Config = TypeVar("Config")


def load_config(path: Path, kind: type[Config]) -> Config:
    """Return `kind` built from the file. Every setting must be present, spelled right, and the right type."""
    try:
        content = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise ValueError(f"{path.name} is not valid YAML: {exc}") from exc
    if not isinstance(content, dict):
        raise ValueError(f"{path.name} must list settings as `name: value`.")
    expected = [field.name for field in fields(kind)]
    if unknown := [name for name in content if name not in expected]:
        raise ValueError(f"{path.name} has unknown settings: {', '.join(map(str, unknown))}.")
    if missing := [name for name in expected if name not in content]:
        raise ValueError(f"{path.name} is missing settings: {', '.join(missing)}.")
    types = get_type_hints(kind)
    for name, value in content.items():
        if not _fits(value, types[name]):
            raise ValueError(f"{path.name}: {name} cannot be {value!r} ({type(value).__name__}).")
    return kind(**content)


def _fits(value: Any, expected: Any) -> bool:
    allowed = get_args(expected) or (expected,)
    # Exact types, so that true is not a number and 3e-3, which YAML reads as text, is caught.
    return type(value) in allowed or (type(value) is int and float in allowed)
