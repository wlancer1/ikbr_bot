from __future__ import annotations

import os
from pathlib import Path
from typing import Mapping, MutableMapping, Optional


ROOT = Path(__file__).resolve().parents[1]


def load_env_file(path: Path = ROOT / ".env") -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.exists():
        return values

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if not key:
            continue
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        values[key] = value
    return values


def load_app_env(env: Optional[Mapping[str, str]] = None) -> dict[str, str]:
    if env is not None:
        return dict(env)

    values: MutableMapping[str, str] = load_env_file()
    values.update(os.environ)
    return dict(values)


def env_str(values: Mapping[str, str], key: str, default: str) -> str:
    value = values.get(key)
    if value is None or value == "":
        return default
    return value


def env_int(values: Mapping[str, str], key: str, default: int) -> int:
    value = values.get(key)
    if value is None or value == "":
        return default
    return int(value)


def env_float(values: Mapping[str, str], key: str, default: float) -> float:
    value = values.get(key)
    if value is None or value == "":
        return default
    return float(value)


def env_bool(values: Mapping[str, str], key: str, default: bool) -> bool:
    value = values.get(key)
    if value is None or value == "":
        return default
    return value.lower() in ("1", "true", "yes", "y", "on")


def env_path(values: Mapping[str, str], key: str, default: Path) -> Path:
    value = values.get(key)
    if value is None or value == "":
        return default
    return Path(value)
