"""Saved-generation pairing, blinded schedules and serial recorded judging."""

from collections import defaultdict
from decimal import Decimal
import os
from pathlib import Path
import random
import time
from uuid import uuid4

import yaml

from .budget import check_budget
from .data import UniqueLoader, canonical, digest, file_digest, load_tasks, strict_json
from .evaluation_schemas import EvaluationConfig, EvaluationManifest, JudgmentRequest, JudgmentResult, Verdict
from .generation import api_client, make_manifest, now, plan_report, save_inputs
from .judge_prompt import render_judge_prompt
from .planning import BASE_URL, PROMPT_VERSION, endpoint_metadata, prices, user_prompt
from .schemas import ExperimentConfig, Manifest, Started
from .storage import (
    Journal, manifest_identity, project_lock, project_prior,
    read_manifest,
)


def load_judges(path):
    return EvaluationConfig.model_validate(yaml.load(path.read_text(encoding="utf-8"), Loader=UniqueLoader))


def decode(winner, a_variant):
    if a_variant not in {"control", "role"} or winner not in {"A", "B", "TIE"}:
        raise ValueError("invalid winner or candidate mapping")
    if winner == "TIE":
        return "tie", 0.5
    variant = a_variant if winner == "A" else ("role" if a_variant == "control" else "control")
    return variant, 1.0 if variant == "role" else 0.0


def load_pairs(root, source_run_id, kind, journal=None):
    # Validate IDs before using them as path components.
    from pydantic import TypeAdapter
    from .schemas import Identifier
    TypeAdapter(Identifier).validate_python(source_run_id)
    source = read_manifest(root / "runs" / source_run_id / "manifest.json")
    if not isinstance(source, Manifest):
        raise ValueError("judging requires a generation manifest")
    config = ExperimentConfig.model_validate(source.config)
    if len(config.models) != 4 or len({m.family for m in config.models}) != 4:
        raise ValueError("source must contain the fixed four-generator panel")
    tasks = load_tasks(root / "runs" / source_run_id / "inputs/dataset.jsonl", kind)
    journal = journal or Journal(root)
    indexed, models = {}, {m.key: m for m in config.models}
    task_map = {t.test_case_id: t for t in tasks}
    for item in source.schedule:
        if item.task_id not in task_map or item.model_key not in models:
            raise ValueError("source contains an unexpected task or generator")
        task, model = task_map[item.task_id], models[item.model_key]
        key = (item.task_id, item.model_key, item.variant)
        if key in indexed:
            raise ValueError("duplicate source task/model/condition")
        body = {"model": model.model_id,
                "messages": [{"role": "user", "content": user_prompt(task, item.variant)}],
                **model.parameters.model_dump(exclude_none=True),
                "extra_body": {"provider": {"only": [model.endpoint], "allow_fallbacks": False,
                                            "require_parameters": True}}}
        identity = {"schema_version": 1, "base_url": BASE_URL, "body": body,
                    "task_id": item.task_id, "variant": item.variant,
                    "dataset_sha256": source.dataset_sha256, "dataset_version": config.dataset_version,
                    "role_version": config.role_version, "prompt_version": PROMPT_VERSION,
                    "snapshot_sha256": item.snapshot_sha256}
        if (item.body != body or item.request_key != digest(identity)
                or item.category != task.category or item.requested_model != model.model_id
                or item.endpoint != model.endpoint):
            raise ValueError("source generation request differs from its saved configuration")
        result = journal.success(item.request_key)
        if result is None:
            raise ValueError(f"missing valid generation: {item.task_id}/{item.model_key}/{item.variant}")
        raw = result.raw_response
        choices = raw.get("choices") or []
        if (len(choices) != 1 or choices[0].get("message", {}).get("content") != result.text
                or choices[0].get("finish_reason") != "stop"
                or choices[0].get("message", {}).get("tool_calls")
                or choices[0].get("message", {}).get("refusal")
                or raw.get("model") not in {item.requested_model, item.canonical_model}
                or (raw.get("provider") and raw["provider"] != item.expected_provider)
                or (raw.get("provider_endpoint") and raw["provider_endpoint"] != item.endpoint)):
            raise ValueError("saved generation response content or identity is inconsistent")
        indexed[key] = (item, result)
    expected = len(tasks) * 4 * 2
    if len(indexed) != expected:
        raise ValueError(f"generation source requires {expected} complete responses")
    pairs = []
    for task in sorted(tasks, key=lambda t: t.test_case_id):
        for model in sorted(models):
            control = indexed[(task.test_case_id, model, "control")]
            role = indexed[(task.test_case_id, model, "role")]
            pair_id = digest({"control": control[0].request_key, "role": role[0].request_key,
                              "control_response": control[1].response_sha256,
                              "role_response": role[1].response_sha256})
            pairs.append((task, model, pair_id, control, role))
    return source, tasks, pairs


def select_audits(pairs, kind, seed):
    rng = random.Random(seed)
    if kind == "benchmark":
        strata = defaultdict(list)
        for task, model, pair_id, *_ in pairs:
            strata[(task.category, model)].append((task.test_case_id, pair_id))
        if len(strata) != 20 or any(len(s) != 10 for s in strata.values()):
            raise ValueError("benchmark audit requires twenty strata of ten pairs")
        return {pair_id for key in sorted(strata)
                for _, pair_id in rng.sample(sorted(strata[key]), 2)}
    if kind == "pilot" and len(pairs) == 20:
        # Pilot has one task per stratum: sample four whole pairs, not rounded
        # fractions in each stratum. Both judges use the same selected subset.
        candidates = sorted((task.test_case_id, model, pair_id) for task, model, pair_id, *_ in pairs)
        return {pair_id for _, _, pair_id in rng.sample(candidates, 4)}
    raise ValueError("invalid dataset kind or pilot pair count")


def judgment_body(judge, instructions, task, candidate_a, candidate_b):
    prompt = render_judge_prompt(instructions, task.prompt, task.reference_facts,
                                 task.evaluation_criteria, candidate_a, candidate_b)
    body = {"model": judge.model_id, "messages": [{"role": "user", "content": prompt}],
            **judge.parameters.model_dump(exclude_none=True),
            "extra_body": {"provider": {"only": [judge.endpoint], "allow_fallbacks": False,
                                        "require_parameters": True}}}
    if judge.response_mode == "schema":
        body["response_format"] = {"type": "json_schema", "json_schema": {
            "name": "Verdict", "strict": True, "schema": Verdict.model_json_schema()}}
    return body


def evaluation_schedule(source, pairs, kind, config, instructions, prompt_hash, metadata_loader):
    """Build or reconstruct the exact schedule from original or copied inputs."""
    audits = select_audits(pairs, kind, config.audit_seed)
    order_rng = random.Random(config.order_seed)
    schedule = []
    for judge in sorted(config.models, key=lambda m: m.key):
        endpoint, canonical_model, snapshot_hash = metadata_loader(judge)
        if judge.response_mode == "schema" and "response_format" not in endpoint["supported_parameters"]:
            raise ValueError("judge endpoint does not advertise schema response_format")
        input_price, output_price = prices(endpoint)
        for task, generator, pair_id, control, role in pairs:
            original_a = order_rng.choice(("control", "role"))
            for audit in ((False, True) if pair_id in audits else (False,)):
                a_variant = ("role" if original_a == "control" else "control") if audit else original_a
                a, b = (control, role) if a_variant == "control" else (role, control)
                body = judgment_body(judge, instructions, task, a[1].text, b[1].text)
                prompt = body["messages"][0]["content"]
                input_bound = len(canonical(body).encode("utf-8")) + 256
                if input_bound + judge.parameters.max_tokens > endpoint["context_length"]:
                    raise ValueError("judge input/output exceeds estimated context capacity")
                if endpoint.get("max_prompt_tokens") and input_bound > endpoint["max_prompt_tokens"]:
                    raise ValueError("judge input exceeds provider prompt limit")
                estimate = input_bound * input_price + judge.parameters.max_tokens * output_price
                identity = {"schema_version": 2, "base_url": BASE_URL, "body": body,
                            "pair_id": pair_id, "judge_key": judge.key, "audit": audit,
                            "a_variant": a_variant, "dataset_sha256": source.dataset_sha256,
                            "dataset_version": config.dataset_version, "role_version": config.role_version,
                            "prompt_sha256": prompt_hash, "prompt_version": config.prompt_version,
                            "snapshot_sha256": snapshot_hash, "metric_version": "pairwise-arena-v1"}
                schedule.append(JudgmentRequest(
                    request_key=digest(identity), pair_id=pair_id, task_id=task.test_case_id,
                    category=task.category, generator_key=generator, model_key=judge.key,
                    requested_model=judge.model_id, canonical_model=canonical_model,
                    endpoint=judge.endpoint, expected_provider=endpoint["provider_name"],
                    audit=audit, a_variant=a_variant,
                    control_request_key=control[0].request_key, role_request_key=role[0].request_key,
                    control_response_sha256=control[1].response_sha256,
                    role_response_sha256=role[1].response_sha256, body=body,
                    prompt_sha256=digest(prompt), snapshot_sha256=snapshot_hash,
                    estimated_usd=estimate,
                    reservation_usd=estimate * Decimal(str(config.budget.reservation_multiplier)),
                ))
    random.Random(config.seed).shuffle(schedule)
    return schedule


def build_evaluation(root, source_run_id, kind, config, config_path, run_id):
    source, tasks, pairs = load_pairs(root, source_run_id, kind)
    if (config.dataset_version != source.config["dataset_version"]
            or config.role_version != source.config["role_version"]):
        raise ValueError("judge dataset/role versions differ from generation source")
    instructions = (config_path.parent / config.prompt_path).read_text(encoding="utf-8")
    if not instructions.strip():
        raise ValueError("judge instructions must not be blank")
    prompt_hash = file_digest(config_path.parent / config.prompt_path)
    schedule = evaluation_schedule(source, pairs, kind, config, instructions, prompt_hash,
                                   lambda model: endpoint_metadata(model, config_path.parent))
    dataset_path = root / "runs" / source_run_id / "inputs/dataset.jsonl"
    common = make_manifest(run_id, config, dataset_path, config_path, [])
    context = {"source_run_id": source_run_id, "source_identity": source.identity,
               "kind": kind, "prompt_sha256": prompt_hash}
    values = common.model_dump(mode="python")
    values.update(schema_version=2, schedule=schedule, **context)
    values["identity"] = manifest_identity(common.dataset_sha256, common.config_sha256, schedule,
                                          common.config, common.environment, context)
    return EvaluationManifest(**values)


def evaluation_report(manifest, journal, config):
    report = plan_report(manifest.schedule, journal, config)
    base = [r for r in manifest.schedule if not r.audit]
    report.update(pairs=len({r.pair_id for r in base}), base_judgments=len(base),
                  audit_pairs=len({r.pair_id for r in manifest.schedule if r.audit}),
                  audit_judgments=len(manifest.schedule) - len(base),
                  source_run_id=manifest.source_run_id, kind=manifest.kind,
                  metric="custom DeepEval BaseArenaMetric + recorded OpenRouterModel",
                  planned_calls_before_retries=len(manifest.schedule))
    return report


def execute_evaluation(root, manifest, config, config_path, *, allow_paid=False,
                       client_factory=api_client, sleeper=time.sleep, result_validator=None):
    if not allow_paid:
        raise ValueError("live evaluation requires --allow-paid and separate owner spending authorization")
    api_key = os.environ.get("OPENROUTER_API_KEY", "")
    if not api_key.strip():
        raise ValueError("OPENROUTER_API_KEY is required for live evaluation")
    from contextlib import redirect_stdout
    import sys
    # DeepEval emits a read-only notice on first import; preserve CLI JSON.
    with redirect_stdout(sys.stderr):
        from .metrics import PairwiseMetric, RecordedOpenRouterModel, arena_case
    with project_lock(root):
        expected = build_evaluation(root, manifest.source_run_id, manifest.kind, config, config_path, manifest.run_id)
        if expected.identity != manifest.identity:
            raise ValueError("evaluation manifest differs from current inputs/configuration/source")
        journal = Journal(root)
        for judge in config.models:
            metadata = strict_json((config_path.parent / judge.endpoint_snapshot).parent.joinpath(
                "manifest.json").read_text(encoding="utf-8"))
            if metadata.get("planning_only"):
                raise ValueError("judge catalog is planning-only; refresh complete endpoint API snapshots before live judging")
        project_prior(root, config.budget.prior_spend_usd, create=True)
        directory = root / "runs" / manifest.run_id
        prompt_path = config_path.parent / config.prompt_path
        if not (directory / "manifest.json").exists():
            from .storage import write_new
            target = directory / "inputs/judge_prompt.txt"
            if target.exists():
                if target.read_bytes() != prompt_path.read_bytes():
                    raise ValueError("partial saved judge prompt differs")
            else:
                write_new(target, prompt_path.read_bytes())
        save_inputs(root, manifest, root / "runs" / manifest.source_run_id / "inputs/dataset.jsonl",
                    config_path, config)
        before = evaluation_report(manifest, journal, config)
        instructions = prompt_path.read_text(encoding="utf-8")
        task_map = {t.test_case_id: t for t in load_tasks(directory / "inputs/dataset.jsonl", manifest.kind)}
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
                        client = client_factory(config, api_key)
                    start = Started(attempt_id=uuid4().hex, run_id=manifest.run_id, stage=config.stage,
                                    request_key=item.request_key,
                                    attempt_number=journal.attempt_count(item.request_key) + 1,
                                    started_at=now(), reservation_usd=item.reservation_usd)
                    journal.record(start)
                    adapter = RecordedOpenRouterModel(client, item, start, api_key)
                    metric = PairwiseMetric(adapter, instructions)
                    task = task_map[item.task_id]
                    c, r = journal.success(item.control_request_key), journal.success(item.role_request_key)
                    a, b = (c, r) if item.a_variant == "control" else (r, c)
                    try:
                        metric.measure(arena_case(task.prompt, task.reference_facts,
                                                  task.evaluation_criteria, a.text, b.text))
                    except Exception:
                        # Preserve the transport's evidence even when parsing fails.
                        if adapter.result is None:
                            raise
                    result = adapter.result
                    calls += 1
                    values = result.model_dump(mode="python")
                    values["event"] = "judgment_result"
                    if result.status == "success" and metric.verdict is not None:
                        decoded, preference = decode(metric.verdict.winner, item.a_variant)
                        values.update(verdict=metric.verdict, decoded=decoded, preference=preference)
                    elif result.status == "success":
                        values.update(status="invalid", retryable=True,
                                      error_type="InvalidVerdict", error_message="judge output failed the verdict schema")
                    recorded = JudgmentResult(**values)
                    journal.record(recorded)
                    if result_validator is not None:
                        result_validator(item, recorded)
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
        report = evaluation_report(manifest, journal, config)
        report.update(inference_calls=calls, cached_before_run=before["cached_successes"],
                      complete=report["pending_requests"] == 0,
                      accounting_complete=not report["project_costs"]["unknown_cost_attempts"])
        return report
