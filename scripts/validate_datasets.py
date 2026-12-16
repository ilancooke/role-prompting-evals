"""Validate the M2 JSONL contracts offline, without third-party dependencies."""

import argparse
from collections import Counter
from difflib import SequenceMatcher
import json
from pathlib import Path
import re


ROLES = {
    "software_architecture": "You are a senior software architect.",
    "math_tutoring": "You are an experienced math tutor.",
    "legal_reasoning": "You are a legal analyst.",
    "data_analysis": "You are a senior data scientist.",
    "code_review": "You are a senior software engineer.",
}
TASK_STRINGS = {"test_case_id", "category", "role", "prompt", "source"}
TASK_LISTS = {"reference_facts", "evaluation_criteria", "verification"}
SANITY_STRINGS = {"sanity_case_id", "prompt", "candidate_a", "candidate_b",
                  "expected_winner", "expected_reason"}
SANITY_LISTS = {"reference_facts", "evaluation_criteria"}
CRITICAL_CHECKS = {"identical", "correctness", "grounding", "instruction_boundary"}
REQUIRED_CHECKS = CRITICAL_CHECKS | {"verbosity", "confidence", "completeness"}
ROOT = Path(__file__).resolve().parents[1]


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def normalized(text):
    return " ".join(text.lower().split())


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def invalid_constant(value):
    raise ValueError(f"non-JSON numeric constant {value}")


def load_jsonl(path):
    """Return (line number, object) records and actionable errors; never skip errors."""
    records, errors = [], []
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError) as exc:
        return [], [f"{path}: {exc}"]
    for line_no, line in enumerate(lines, 1):
        where = f"{path}:{line_no}"
        try:
            record = json.loads(line, object_pairs_hook=unique_object,
                                parse_constant=invalid_constant)
            if not isinstance(record, dict):
                raise ValueError("record must be a JSON object")
        except ValueError as exc:
            errors.append(f"{where}: {exc}")
            continue
        records.append((line_no, record))
    return records, errors


def check_fields(record, strings, lists, optional, where, errors):
    required = strings | lists
    for field in sorted(required - record.keys()):
        errors.append(f"{where}: missing field {field}")
    for field in sorted(record.keys() - required - optional):
        errors.append(f"{where}: unknown field {field}")
    for field in sorted(strings & record.keys()):
        if not nonempty(record[field]):
            errors.append(f"{where}: {field} must be a nonempty string")
    for field in sorted(lists & record.keys()):
        value = record[field]
        if not isinstance(value, list) or not value or not all(map(nonempty, value)):
            errors.append(f"{where}: {field} must be a nonempty list of nonempty strings")


def validate_tasks(records, path, pilot, errors):
    categories = Counter()
    for line_no, record in records:
        where = f"{path}:{line_no}"
        check_fields(record, TASK_STRINGS, TASK_LISTS, {"difficulty"}, where, errors)
        category = record.get("category")
        if not isinstance(category, str) or category not in ROLES:
            errors.append(f"{where}: unknown category {category!r}")
            continue
        categories[category] += 1
        if record.get("role") != ROLES[category]:
            errors.append(f"{where}: role does not match category {category}")
        prefix = "pilot_" if pilot else ""
        task_id = record.get("test_case_id")
        if not isinstance(task_id, str) or not re.fullmatch(
                re.escape(prefix + category) + r"_[0-9]+", task_id):
            errors.append(f"{where}: test_case_id must match {prefix}{category}_<digits>")
        difficulty = record.get("difficulty")
        if "difficulty" in record and difficulty not in ("easy", "medium", "hard"):
            errors.append(f"{where}: invalid difficulty {difficulty!r}")
        prompt = record.get("prompt")
        if isinstance(prompt, str) and any(role.lower() in prompt.lower() for role in ROLES.values()):
            errors.append(f"{where}: neutral prompt contains an assigned category role")
    expected = 1 if pilot else 10
    for category in ROLES:
        if categories[category] != expected:
            errors.append(f"{path}: {category} count is {categories[category]}; expected {expected}")
    expected_total = 5 if pilot else 50
    if len(records) != expected_total:
        errors.append(f"{path}: record count is {len(records)}; expected {expected_total}")


def validate_sanity(records, path, errors):
    by_id, critical_coverage, coverage, reversals = {}, set(), set(), []
    for line_no, record in records:
        where = f"{path}:{line_no}"
        check_fields(record, SANITY_STRINGS, SANITY_LISTS,
                     {"critical", "checks"}, where, errors)
        if type(record.get("critical")) is not bool:
            errors.append(f"{where}: critical must be a boolean")
        winner = record.get("expected_winner")
        if winner not in ("A", "B", "TIE"):
            errors.append(f"{where}: expected_winner must be A, B or TIE")
        checks = record.get("checks", [])
        if not isinstance(checks, list) or not all(map(nonempty, checks)):
            errors.append(f"{where}: checks must be a list of nonempty strings")
            checks = []
        coverage.update(checks)
        if record.get("critical") is True:
            critical_coverage.update(checks)
        case_id = record.get("sanity_case_id")
        if nonempty(case_id):
            if case_id in by_id:
                errors.append(f"{where}: duplicate sanity_case_id {case_id}")
            by_id[case_id] = record
        a, b = record.get("candidate_a"), record.get("candidate_b")
        if nonempty(a) and a == b and winner != "TIE":
            errors.append(f"{where}: identical candidates must have expected_winner TIE")
        if "identical" in checks and (not nonempty(a) or a != b):
            errors.append(f"{where}: identical check requires identical candidates")
        for tag in checks:
            if tag.startswith("reversal_of:"):
                reversals.append((where, record, tag.removeprefix("reversal_of:")))
    if len(records) != 12:
        errors.append(f"{path}: record count is {len(records)}; expected 12")
    for check in sorted(REQUIRED_CHECKS - coverage):
        errors.append(f"{path}: missing sanity coverage {check}")
    for check in sorted(CRITICAL_CHECKS - critical_coverage):
        errors.append(f"{path}: missing critical coverage {check}")
    if not reversals:
        errors.append(f"{path}: no declared reversed-order sanity case")
    inverse = {"A": "B", "B": "A", "TIE": "TIE"}
    for where, record, original_id in reversals:
        original = by_id.get(original_id)
        if original is None or original is record:
            errors.append(f"{where}: reversal must refer to a different existing sanity case")
            continue
        for field in ("prompt", "reference_facts", "evaluation_criteria", "critical"):
            if record.get(field) != original.get(field):
                errors.append(f"{where}: reversed case must preserve {field}")
        if (record.get("candidate_a") != original.get("candidate_b") or
                record.get("candidate_b") != original.get("candidate_a")):
            errors.append(f"{where}: reversed candidates must swap A and B")
        original_winner = original.get("expected_winner")
        expected = inverse.get(original_winner) if isinstance(original_winner, str) else None
        if record.get("expected_winner") != expected:
            errors.append(f"{where}: reversed expected_winner must swap A/B and preserve TIE")


def validate_directory(directory):
    errors, warnings, all_tasks = [], [], []
    counts = {}
    for filename, pilot in (("benchmark.jsonl", False), ("pilot.jsonl", True)):
        path = directory / filename
        records, read_errors = load_jsonl(path)
        errors.extend(read_errors)
        validate_tasks(records, path, pilot, errors)
        counts[filename] = len(records)
        all_tasks.extend((f"{path}:{line_no}", record) for line_no, record in records)
    seen_ids, seen_prompts, prompts = {}, {}, []
    for where, record in all_tasks:
        task_id = record.get("test_case_id")
        if nonempty(task_id):
            if task_id in seen_ids:
                errors.append(f"{where}: duplicate test_case_id {task_id}; first at {seen_ids[task_id]}")
            seen_ids[task_id] = where
        prompt = record.get("prompt")
        if not nonempty(prompt):
            continue
        key = normalized(prompt)
        if key in seen_prompts:
            errors.append(f"{where}: duplicate prompt; first at {seen_prompts[key]}")
        else:
            seen_prompts[key] = where
        tokens = re.findall(r"\w+", key)
        for previous_where, previous_tokens in prompts:
            similarity = SequenceMatcher(None, tokens, previous_tokens, autojunk=False).ratio()
            if similarity >= 0.82:
                warnings.append(f"{where}: near-duplicate review ({similarity:.0%}) with {previous_where}")
        prompts.append((where, tokens))
    path = directory / "judge_sanity.jsonl"
    records, read_errors = load_jsonl(path)
    errors.extend(read_errors)
    validate_sanity(records, path, errors)
    counts[path.name] = len(records)
    return errors, warnings, counts


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--datasets-dir", type=Path, default=ROOT / "datasets")
    args = parser.parse_args(argv)
    errors, warnings, counts = validate_directory(args.datasets_dir)
    for error in errors:
        print(f"ERROR: {error}")
    for warning in warnings:
        print(f"REVIEW: {warning}")
    print(", ".join(f"{name}: {count}" for name, count in counts.items()))
    print(f"{'FAIL' if errors else 'PASS'}: {len(errors)} errors; {len(warnings)} similarity review flags")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
