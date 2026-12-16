"""Strict JSON/YAML loading, hashes and unchanged M2 dataset contracts."""

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

import yaml

from .schemas import ExperimentConfig, ROLES, Task


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def reject_constant(value):
    raise ValueError(f"non-JSON numeric constant {value}")


def strict_json(text):
    return json.loads(text, object_pairs_hook=unique_object, parse_constant=reject_constant)


def canonical(value) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def digest(value) -> str:
    return sha256(canonical(value).encode("utf-8")).hexdigest()


def file_digest(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


class UniqueLoader(yaml.SafeLoader):
    pass


def yaml_mapping(loader, node, deep=False):
    return unique_object((loader.construct_object(k, deep=deep), loader.construct_object(v, deep=deep))
                         for k, v in node.value)


UniqueLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, yaml_mapping)


def load_config(path: Path) -> ExperimentConfig:
    return ExperimentConfig.model_validate(yaml.load(path.read_text(encoding="utf-8"), Loader=UniqueLoader))


def load_tasks(path: Path, kind: str) -> list[Task]:
    tasks = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        try:
            tasks.append(Task.model_validate(strict_json(line)))
        except ValueError as exc:
            raise ValueError(f"{path}:{number}: {exc}") from exc
    if kind not in ("benchmark", "pilot"):
        raise ValueError("dataset kind must be benchmark or pilot")
    expected = 10 if kind == "benchmark" else 1
    if Counter(t.category for t in tasks) != Counter({c: expected for c in ROLES}):
        raise ValueError(f"{kind} requires {expected} tasks per category")
    if len({t.test_case_id for t in tasks}) != len(tasks):
        raise ValueError("duplicate task IDs")
    if len({" ".join(t.prompt.lower().split()) for t in tasks}) != len(tasks):
        raise ValueError("duplicate task prompts")
    if any(t.test_case_id.startswith("pilot_") != (kind == "pilot") for t in tasks):
        raise ValueError("task ID prefix disagrees with dataset kind")
    return tasks
