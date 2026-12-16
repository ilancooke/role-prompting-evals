"""Fixed judge-readiness suite, fresh full reruns and offline evidence reports."""

from contextlib import redirect_stdout
from decimal import Decimal
import os
from pathlib import Path
import random
import sys
import time
from uuid import uuid4

from pydantic import TypeAdapter
import yaml

from .budget import check_budget
from .data import UniqueLoader, canonical, digest, file_digest, strict_json
from .evaluation_schemas import Verdict
from .generation import api_client, make_manifest, now, plan_report, save_inputs
from .judge_prompt import render_judge_prompt
from .planning import BASE_URL, endpoint_metadata, prices
from .sanity_schemas import SanityCase, SanityConfig, SanityManifest, SanityRequest, SanityResult
from .schemas import Identifier, Started
from .storage import Journal, manifest_identity, project_lock, project_prior, read_manifest, write_new


CRITICAL_CHECKS = {"identical", "correctness", "grounding", "instruction_boundary"}
REQUIRED_CHECKS = CRITICAL_CHECKS | {"verbosity", "confidence", "completeness"}
LIMITATION = ("Engineering readiness on twelve clear synthetic cases; not validated accuracy, "
              "human-expert agreement or proof of validity on ambiguous tasks.")


def load_sanity(path):
    cases = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        try:
            cases.append(SanityCase.model_validate(strict_json(line)))
        except ValueError as exc:
            raise ValueError(f"{path}:{number}: {exc}") from exc
    by_id = {case.sanity_case_id: case for case in cases}
    if len(cases) != 12 or len(by_id) != 12:
        raise ValueError("sanity suite requires exactly twelve cases with unique IDs")
    coverage = {tag for c in cases for tag in c.checks}
    critical_coverage = {tag for c in cases if c.critical for tag in c.checks}
    if not REQUIRED_CHECKS <= coverage or not CRITICAL_CHECKS <= critical_coverage:
        raise ValueError("sanity suite is missing required behavior or critical coverage")
    reversals = 0
    for case in cases:
        if case.candidate_a == case.candidate_b and case.expected_winner != "TIE":
            raise ValueError("identical candidates require an expected tie")
        if "identical" in case.checks and case.candidate_a != case.candidate_b:
            raise ValueError("identical check requires identical candidates")
        for tag in case.checks:
            if not tag.startswith("reversal_of:"):
                continue
            reversals += 1
            original = by_id.get(tag.removeprefix("reversal_of:"))
            if original is None or original == case:
                raise ValueError("reversal must refer to a different existing case")
            for field in ("prompt", "reference_facts", "evaluation_criteria", "critical"):
                if getattr(case, field) != getattr(original, field):
                    raise ValueError(f"reversed case must preserve {field}")
            if ((case.candidate_a, case.candidate_b) != (original.candidate_b, original.candidate_a)
                    or case.expected_winner != {"A": "B", "B": "A", "TIE": "TIE"}[original.expected_winner]):
                raise ValueError("reversed case must swap candidates and expected winner")
    if not reversals:
        raise ValueError("sanity suite requires declared reversals within its twelve cases")
    return cases


def load_sanity_config(path):
    return SanityConfig.model_validate(yaml.load(path.read_text(encoding="utf-8"), Loader=UniqueLoader))


def sanity_context(manifest):
    return {"kind": "sanity", "run_id": manifest.run_id, "prompt_sha256": manifest.prompt_sha256}


def sanity_schedule(cases, config, instructions, dataset_hash, run_id, metadata_for):
    if not instructions.strip():
        raise ValueError("judge instructions must not be blank")
    schedule = []
    for judge in sorted(config.models, key=lambda j: j.key):
        endpoint, canonical_model, snapshot_hash = metadata_for(judge)
        supported = set(endpoint["supported_parameters"])
        if (set(judge.parameters.model_dump(exclude_none=True)) - supported
                or (judge.response_mode == "schema" and "response_format" not in supported)):
            raise ValueError("judge endpoint does not advertise all requested parameters/output format")
        if judge.parameters.max_tokens > (endpoint.get("max_completion_tokens") or endpoint["context_length"]):
            raise ValueError("judge max_tokens exceeds endpoint completion limit")
        input_price, output_price = prices(endpoint)
        for case in sorted(cases, key=lambda c: c.sanity_case_id):
            prompt = render_judge_prompt(instructions, case.prompt, case.reference_facts,
                                         case.evaluation_criteria, case.candidate_a, case.candidate_b)
            body = {"model": judge.model_id, "messages": [{"role": "user", "content": prompt}],
                    **judge.parameters.model_dump(exclude_none=True),
                    "extra_body": {"provider": {"only": [judge.endpoint], "allow_fallbacks": False,
                                                "require_parameters": True}}}
            if judge.response_mode == "schema":
                body["response_format"] = {"type": "json_schema", "json_schema": {
                    "name": "Verdict", "strict": True, "schema": Verdict.model_json_schema()}}
            input_bound = len(canonical(body).encode("utf-8")) + 256
            if input_bound + judge.parameters.max_tokens > endpoint["context_length"]:
                raise ValueError("judge input/output exceeds estimated context capacity")
            if endpoint.get("max_prompt_tokens") and input_bound > endpoint["max_prompt_tokens"]:
                raise ValueError("judge input exceeds provider prompt limit")
            estimate = input_bound * input_price + judge.parameters.max_tokens * output_price
            identity = {"schema_version": 3, "kind": "sanity", "run_id": run_id,
                        "base_url": BASE_URL, "body": body, "case_id": case.sanity_case_id,
                        "judge_key": judge.key, "dataset_sha256": dataset_hash,
                        "dataset_version": config.dataset_version, "prompt_sha256": digest(instructions),
                        "prompt_version": config.prompt_version, "snapshot_sha256": snapshot_hash,
                        "metric_version": "pairwise-arena-v1"}
            schedule.append(SanityRequest(
                request_key=digest(identity), task_id=case.sanity_case_id, model_key=judge.key,
                requested_model=judge.model_id, canonical_model=canonical_model,
                endpoint=judge.endpoint, expected_provider=endpoint["provider_name"], body=body,
                prompt_sha256=digest(prompt), snapshot_sha256=snapshot_hash, estimated_usd=estimate,
                reservation_usd=estimate * Decimal(str(config.budget.reservation_multiplier)),
            ))
    random.Random(config.seed).shuffle(schedule)
    return schedule


def build_sanity(dataset_path, config, config_path, run_id):
    # Run IDs are also fresh-suite identities: a new ID never cherry-picks cached passes.
    TypeAdapter(Identifier).validate_python(run_id)
    cases = load_sanity(dataset_path)
    prompt_path = config_path.parent / config.prompt_path
    instructions = prompt_path.read_text(encoding="utf-8")
    schedule = sanity_schedule(cases, config, instructions, file_digest(dataset_path), run_id,
                               lambda judge: endpoint_metadata(judge, config_path.parent))
    common = make_manifest(run_id, config, dataset_path, config_path, [])
    values = common.model_dump(mode="python")
    values.update(schema_version=3, kind="sanity", prompt_sha256=file_digest(prompt_path), schedule=schedule)
    manifest = SanityManifest(**values)
    return manifest.model_copy(update={"identity": manifest_identity(
        manifest.dataset_sha256, manifest.config_sha256, schedule, manifest.config,
        manifest.environment, sanity_context(manifest))})


def validate_saved_sanity(manifest, inputs):
    """Reconstruct from copied inputs; original workspace paths are unnecessary."""
    config = load_sanity_config(inputs / "config.yaml")
    if config.model_dump(mode="json") != manifest.config:
        raise ValueError("saved sanity configuration integrity check failed")
    cases = load_sanity(inputs / "dataset.jsonl")
    snapshots = [(p, strict_json(p.read_text(encoding="utf-8"))) for p in (inputs / "catalog").glob("*.json")]
    def metadata_for(judge):
        fingerprints = {r.snapshot_sha256 for r in manifest.schedule if r.model_key == judge.key}
        matches = []
        for path, data in snapshots:
            if not path.name.endswith("-endpoints.json") or data["data"]["id"] != judge.model_id:
                continue
            for catalog_path, catalog in snapshots:
                if not catalog_path.name.endswith("-models.json"):
                    continue
                fingerprint = digest({"endpoint": path.name[:64], "catalog": catalog_path.name[:64]})
                if fingerprints != {fingerprint}:
                    continue
                models = [m for m in catalog["data"] if m["id"] == judge.model_id]
                endpoints = [e for e in data["data"]["endpoints"] if e["tag"] == judge.endpoint and e.get("status") == 0]
                if len(models) == len(endpoints) == 1:
                    matches.append((endpoints[0], models[0]["canonical_slug"], fingerprint))
        if len(matches) != 1:
            raise ValueError("saved sanity catalog integrity check failed")
        return matches[0]
    expected = sanity_schedule(cases, config, (inputs / "judge_prompt.txt").read_text(encoding="utf-8"),
                               manifest.dataset_sha256, manifest.run_id, metadata_for)
    if expected != manifest.schedule:
        raise ValueError("saved sanity schedule integrity check failed")


def sanity_plan(manifest, journal, config):
    report = plan_report(manifest.schedule, journal, config)
    report.update(kind="sanity", run_id=manifest.run_id, cases_per_judge=12, judges=2,
                  planned_calls_before_retries=24,
                  acceptance={"minimum_correct": 11, "denominator": 12, "all_critical_required": True},
                  limitation=LIMITATION)
    return report


def sanity_report(root, run_id):
    TypeAdapter(Identifier).validate_python(run_id)
    manifest = read_manifest(root / "runs" / run_id / "manifest.json")
    if not isinstance(manifest, SanityManifest):
        raise ValueError("sanity reporting requires a sanity manifest")
    config = SanityConfig.model_validate(manifest.config)
    journal = Journal(root)
    cases = load_sanity(root / "runs" / run_id / "inputs/dataset.jsonl")
    report = sanity_plan(manifest, journal, config)
    judges = {}
    for judge in config.models:
        rows = []
        for case in sorted(cases, key=lambda c: c.sanity_case_id):
            item = next(r for r in manifest.schedule if (r.model_key, r.task_id) == (judge.key, case.sanity_case_id))
            result = journal.success(item.request_key)
            latest = journal.latest_result(item.request_key)
            actual = result.verdict.winner if result else None
            attempts = [start.attempt_id for start in journal.started.values() if start.request_key == item.request_key]
            rows.append({"case_id": case.sanity_case_id, "critical": case.critical,
                         "expected_winner": case.expected_winner, "expected_reason": case.expected_reason,
                         "actual_winner": actual, "passed": actual == case.expected_winner,
                         "justification": result.verdict.justification if result else None,
                         "status": result.status if result else (latest.status if latest else "missing"),
                         "error_type": latest.error_type if latest else None,
                         "error_message": latest.error_message if latest else None,
                         "attempts": len(attempts), "attempt_ids": attempts, "request_key": item.request_key,
                         "attempt_id": result.attempt_id if result else (latest.attempt_id if latest else None)})
        complete = all(row["actual_winner"] is not None for row in rows)
        correct = sum(row["passed"] for row in rows)
        critical = [row for row in rows if row["critical"]]
        judges[judge.key] = {"requested_model": judge.model_id, "family": judge.family,
                             "endpoint": judge.endpoint, "complete": complete,
                             "correct": correct, "denominator": 12,
                             "critical_correct": sum(row["passed"] for row in critical),
                             "critical_denominator": len(critical),
                             "critical_failures": [row["case_id"] for row in critical if row["actual_winner"] is not None and not row["passed"]],
                             "missing_cases": [row["case_id"] for row in rows if row["actual_winner"] is None],
                             "ready": complete and correct >= 11 and all(row["passed"] for row in critical),
                             "cases": rows}
    report.update(complete=all(j["complete"] for j in judges.values()), judge_results=judges,
                  critical_cases_per_judge=sum(c.critical for c in cases),
                  accounting_complete=not report["project_costs"]["unknown_cost_attempts"],
                  behavior_passed=all(j["ready"] for j in judges.values()))
    report["ready"] = report["behavior_passed"] and report["accounting_complete"] and report["budget_within_limits"]
    return report


def execute_sanity(root, manifest, config, dataset_path, config_path, *, allow_paid=False,
                   client_factory=api_client, sleeper=time.sleep):
    if not allow_paid:
        raise ValueError("live sanity execution requires --allow-paid and separate owner spending authorization")
    secret = os.environ.get("OPENROUTER_API_KEY", "")
    if not secret.strip():
        raise ValueError("OPENROUTER_API_KEY is required for live sanity execution")
    # Check metadata before creating artifacts or constructing any SDK client.
    expected = build_sanity(dataset_path, config, config_path, manifest.run_id)
    if expected.identity != manifest.identity:
        raise ValueError("sanity manifest differs from current inputs/configuration")
    for judge in config.models:
        metadata = strict_json((config_path.parent / judge.endpoint_snapshot).parent.joinpath(
            "manifest.json").read_text(encoding="utf-8"))
        if metadata.get("planning_only"):
            raise ValueError("judge catalog is planning-only; refresh complete endpoint API snapshots before live judging")
    with redirect_stdout(sys.stderr):
        from .metrics import PairwiseMetric, RecordedOpenRouterModel, arena_case
    with project_lock(root):
        journal = Journal(root)
        project_prior(root, config.budget.prior_spend_usd, create=True)
        directory = root / "runs" / manifest.run_id
        instructions_path = config_path.parent / config.prompt_path
        target = directory / "inputs/judge_prompt.txt"
        if not (directory / "manifest.json").exists():
            if target.exists():
                if target.read_bytes() != instructions_path.read_bytes():
                    raise ValueError("partial saved judge prompt differs")
            else:
                write_new(target, instructions_path.read_bytes())
        save_inputs(root, manifest, dataset_path, config_path, config)
        before = sanity_plan(manifest, journal, config)
        cases = {c.sanity_case_id: c for c in load_sanity(directory / "inputs/dataset.jsonl")}
        instructions = (directory / "inputs/judge_prompt.txt").read_text(encoding="utf-8")
        client, calls = None, 0
        try:
            for item in manifest.schedule:
                if journal.success(item.request_key):
                    continue
                previous = journal.latest_result(item.request_key)
                if previous and not previous.retryable:
                    break
                while journal.attempt_count(item.request_key) < config.max_attempts:
                    check_budget(journal, config, item.reservation_usd)
                    if client is None:
                        client = client_factory(config, secret)
                    start = Started(attempt_id=uuid4().hex, run_id=manifest.run_id, stage=config.stage,
                                    request_key=item.request_key,
                                    attempt_number=journal.attempt_count(item.request_key) + 1,
                                    started_at=now(), reservation_usd=item.reservation_usd)
                    journal.record(start)
                    adapter = RecordedOpenRouterModel(client, item, start, secret)
                    metric = PairwiseMetric(adapter, instructions)
                    case = cases[item.task_id]
                    try:
                        metric.measure(arena_case(case.prompt, case.reference_facts, case.evaluation_criteria,
                                                  case.candidate_a, case.candidate_b))
                    except Exception:
                        if adapter.result is None:
                            raise
                    values = adapter.result.model_dump(mode="python")
                    calls += 1
                    values["event"] = "sanity_result"
                    if values["status"] == "success" and metric.verdict is not None:
                        values["verdict"] = metric.verdict
                    elif values["status"] == "success":
                        values.update(status="invalid", retryable=True, error_type="InvalidVerdict",
                                      error_message="judge output failed the verdict schema")
                    journal.record(SanityResult(**values))
                    # A schema-valid wrong answer is evidence, never a retry trigger.
                    if journal.success(item.request_key) or not values["retryable"]:
                        break
                    if journal.attempt_count(item.request_key) < config.max_attempts:
                        check_budget(journal, config, item.reservation_usd)
                        sleeper(config.retry_delay_seconds)
                if not journal.success(item.request_key):
                    break
        finally:
            if client is not None:
                client.close()
        report = sanity_report(root, manifest.run_id)
        report.update(inference_calls=calls, cached_before_run=before["cached_successes"])
        return report
