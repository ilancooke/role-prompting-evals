"""M7 frozen-input checks, saved-answer planning and offline execution evidence."""

from collections import defaultdict
from decimal import Decimal
import hashlib
from pathlib import Path
import shutil

from pydantic import TypeAdapter

from .analysis import analyze
from .data import canonical, file_digest, load_config, load_tasks, strict_json
from .evaluation import build_evaluation, evaluation_report, evaluation_schedule, load_judges, load_pairs
from .evaluation_schemas import EvaluationConfig, EvaluationManifest
from .generation import plan_report, stringify_costs
from .pilot import (numeric_summary, reported_cost, resolved_cost, saved_configuration,
                    saved_loader, token_count, validate_response)
from .planning import build_schedule, prices
from .schemas import ExperimentConfig, Identifier, Manifest
from .storage import Journal, project_lock, project_prior, read_manifest, write_new


def frozen_configs(generation, judges, dataset, generation_path, judge_path, freeze_path):
    """Execution profiles may activate a budget; experimental settings stay exact."""
    freeze = strict_json(freeze_path.read_text())
    if freeze.get("status") != "owner_approved_frozen" or not freeze.get("protocol_frozen"):
        raise ValueError("benchmark requires the owner-approved protocol freeze")
    if generation.stage != "m7-benchmark" or judges.stage != generation.stage or generation.budget != judges.budget:
        raise ValueError("benchmark generation and judging require one identical shared M7 budget")
    for config, key in ((generation, "benchmark_generation_config"), (judges, "benchmark_judge_config")):
        values = config.model_dump(mode="json")
        values["budget"]["stage_limit_usd"] = "0"
        if values != freeze[key]:
            raise ValueError("benchmark configuration differs from frozen inference/operational settings")
    for path, key in ((dataset, "datasets/benchmark.jsonl"),
                      (judge_path.parent / judges.prompt_path, "prompts/pairwise_judge.txt")):
        if file_digest(path) != freeze["inputs_sha256"][key]:
            raise ValueError("benchmark dataset/judge prompt differs from frozen inputs")
    tasks = load_tasks(dataset, "benchmark")
    return freeze, tasks


def approved_execution(root, generation, judges, dataset, generation_path, judge_path,
                       freeze_path, authorization_path):
    """A file records explicit owner authorization; it never grants it implicitly."""
    freeze, tasks = frozen_configs(generation, judges, dataset, generation_path, judge_path, freeze_path)
    approval = strict_json(authorization_path.read_text())
    if (approval.get("status") != "owner_approved" or approval.get("execution_authorized") is not True
            or approval.get("freeze_sha256") != file_digest(freeze_path)
            or approval.get("shared_stage") != generation.stage
            or generation.budget.stage_limit_usd != Decimal(approval["stage_limit_usd"])
            or generation.budget.stage_limit_usd <= 0
            or generation.budget.project_limit_usd != Decimal(approval["project_limit_usd"])
            or generation.budget.headroom_usd != Decimal(approval["headroom_usd"])):
        raise ValueError("execution requires explicit approval matching the shared limits and freeze")
    if approval.get("scope") != {"tasks": 50, "generation_responses": 400, "pairs": 200,
                                 "base_judgments": 400, "audit_pairs": 40,
                                 "audit_judgments": 80, "planned_calls_before_retries": 880}:
        raise ValueError("authorization does not cover the complete frozen benchmark scope")
    ledger = (root / "attempts.jsonl").read_bytes()
    prefix = ledger[:approval["ledger_prefix_bytes"]]
    if hashlib.sha256(prefix).hexdigest() != approval["ledger_prefix_sha256"]:
        raise ValueError("authoritative pre-M7 ledger prefix differs from authorization")
    from .sanity import sanity_report
    if not sanity_report(root, freeze["final_sanity_run_id"])["ready"]:
        raise ValueError("frozen judge sanity prerequisite is not ready")
    for key, identity in (("pilot_generation_run_id", "pilot_generation_identity"),
                          ("pilot_evaluation_run_id", "pilot_evaluation_identity"),
                          ("final_sanity_run_id", "final_sanity_identity")):
        if read_manifest(root / "runs" / freeze[key] / "manifest.json").identity != freeze[identity]:
            raise ValueError("accepted pilot/sanity identity differs from freeze")
    load_pairs(root, freeze["pilot_generation_run_id"], "pilot")
    analyze(root, freeze["pilot_evaluation_run_id"])
    return approval


def judging_projection(root, manifest, pilot_run_id):
    """Use actual benchmark inputs and observed pilot judge output scenarios."""
    journal = Journal(root)
    pilot = read_manifest(root / "runs" / pilot_run_id / "manifest.json")
    pilot_config = EvaluationConfig.model_validate(pilot.config)
    config = EvaluationConfig.model_validate(manifest.config)
    if config.models != pilot_config.models or config.prompt_version != pilot_config.prompt_version:
        raise ValueError("judging projection requires the frozen pilot judge settings")
    samples = {(r.category, r.generator_key, r.model_key): (r, journal.success(r.request_key))
               for r in pilot.schedule if not r.audit}
    maxima = {m.key: max(token_count(journal.success(r.request_key), "completion_tokens")
                        for r in pilot.schedule if r.model_key == m.key) for m in config.models}
    loader = saved_loader(pilot, root / "runs" / pilot_run_id / "inputs")
    central, stress = Decimal("0"), Decimal("0")
    remaining = 0
    for request in manifest.schedule:
        if journal.success(request.request_key):
            continue
        old, result = samples[(request.category, request.generator_key, request.model_key)]
        if result is None or resolved_cost(journal, result) is None:
            raise ValueError("projection requires complete, billed pilot judgments")
        input_price, output_price = prices(loader(next(m for m in config.models if m.key == request.model_key))[0])
        old_bytes = len(canonical(old.body).encode()) + 256
        new_bytes = len(canonical(request.body).encode()) + 256
        input_tokens = Decimal(token_count(result, "prompt_tokens")) * new_bytes / old_bytes
        output_tokens = token_count(result, "completion_tokens")
        basis = token_count(result, "prompt_tokens") * input_price + output_tokens * output_price
        factor = max(Decimal("1"), resolved_cost(journal, result) / basis) if basis else Decimal("1")
        central += max((input_tokens * input_price + output_tokens * output_price) * factor,
                       resolved_cost(journal, result))
        stress += max((input_tokens * input_price + maxima[request.model_key] * output_price) * factor,
                      resolved_cost(journal, result))
        remaining += 1
    project = journal.costs(project_prior(root, config.budget.prior_spend_usd))
    stage = journal.costs(stage=config.stage)
    contingency = central * Decimal("1.25")
    return {"remaining_judgments": remaining, "measured_output_estimate_usd": str(central),
            "measured_estimate_with_25pct_contingency_usd": str(contingency),
            "maximum_pilot_output_scenario_usd": str(stress),
            "fits_authorized_remaining_allowance": (
                not project["unknown_cost_attempts"]
                and stage["accounted_usd"] + contingency < config.budget.stage_limit_usd
                and project["accounted_usd"] + contingency + config.budget.headroom_usd < config.budget.project_limit_usd),
            "method": "Actual saved benchmark candidate inputs; pilot category/generator/judge input ratios and output tokens; maximum catalog tiers; no cache discounts.",
            "limitation": "Forecast scenarios are not guaranteed billing bounds. Every dispatch still requires a full reservation."}


def benchmark_plan(root, dataset, generation_path, judge_path, freeze_path,
                   generation_run_id=None, evaluation_run_id="m7-benchmark-evaluation-v1"):
    generation, judges = load_config(generation_path), load_judges(judge_path)
    freeze, tasks = frozen_configs(generation, judges, dataset, generation_path, judge_path, freeze_path)
    schedule = build_schedule(tasks, generation, generation_path.parent, file_digest(dataset))
    journal = Journal(root)
    report = {"kind": "benchmark", "generation_requests": 400, "pairs": 200,
              "base_judgments": 400, "audit_pairs": 40, "audit_judgments": 80,
              "planned_calls_before_retries": 880, "inference_calls": 0,
              "generation": plan_report(schedule, journal, generation), "judging": None,
              "judging_projection": None, "requires_complete_generations_before_judging": True}
    proposal_path = freeze_path.parent / "m6_full_run.proposed.json"
    if proposal_path.exists():
        if file_digest(proposal_path) != freeze["inputs_sha256"]["reports/m6_full_run.proposed.json"]:
            raise ValueError("benchmark forecast differs from the reviewed M6 proposal")
        proposal = strict_json(proposal_path.read_text())
        report["pilot_based_forecast"] = {key: proposal[key] for key in (
            "central_first_pass_estimate_usd", "central_estimate_with_25pct_contingency_usd",
            "stress_scenario_with_contingency_usd", "pilot_forecast_not_a_completion_guarantee")}
    if generation_run_id:
        manifest = build_evaluation(root, generation_run_id, "benchmark", judges, judge_path, evaluation_run_id)
        source = read_manifest(root / "runs" / generation_run_id / "manifest.json")
        if source.config != generation.model_dump(mode="json") or source.schedule != schedule:
            raise ValueError("saved benchmark generation differs from supplied frozen profile")
        report["judging"] = evaluation_report(manifest, journal, judges)
        report["judging_projection"] = judging_projection(root, manifest, freeze["pilot_evaluation_run_id"])
    return report


def validate_attempt(item, result):
    """Pause before more requests if a successful response lacks required evidence."""
    if result.status != "success":
        return
    validate_response(item, result)
    missing = [name for name in ("prompt_tokens", "completion_tokens", "total_tokens")
               if token_count(result, name) is None]
    if not result.returned_provider:
        missing.append("returned_provider")
    if missing:
        raise ValueError("benchmark response missing required metadata: " + ", ".join(missing))


def benchmark_report(root, generation_run_id, evaluation_run_id):
    for run_id in (generation_run_id, evaluation_run_id):
        TypeAdapter(Identifier).validate_python(run_id)
    source = read_manifest(root / "runs" / generation_run_id / "manifest.json")
    if not isinstance(source, Manifest):
        raise ValueError("benchmark reporting requires a generation source")
    inputs = root / "runs" / generation_run_id / "inputs"
    generation = saved_configuration(source, inputs, ExperimentConfig)
    if generation.stage != "m7-benchmark" or generation.status != "frozen":
        raise ValueError("benchmark reporting rejects development/pilot sources")
    context = root / "runs" / generation_run_id / "environment/m6-freeze.json"
    if context.exists():
        freeze = strict_json(context.read_text())
        values = generation.model_dump(mode="json")
        values["budget"]["stage_limit_usd"] = "0"
        if values != freeze["benchmark_generation_config"] or source.dataset_sha256 != freeze["inputs_sha256"]["datasets/benchmark.jsonl"]:
            raise ValueError("saved generation differs from its accepted protocol freeze")
    tasks = load_tasks(inputs / "dataset.jsonl", "benchmark")
    expected = build_schedule(tasks, generation, Path(), source.dataset_sha256,
                              metadata_loader=saved_loader(source, inputs))
    if source.schedule != expected:
        raise ValueError("saved benchmark generation schedule differs from copied inputs")
    journal = Journal(root)
    evaluation_path = root / "runs" / evaluation_run_id / "manifest.json"
    evaluation = read_manifest(evaluation_path) if evaluation_path.exists() else None
    if evaluation:
        if (not isinstance(evaluation, EvaluationManifest) or evaluation.kind != "benchmark"
                or evaluation.source_run_id != generation_run_id):
            raise ValueError("benchmark evaluation has an incorrect source/kind")
        judge_inputs = evaluation_path.parent / "inputs"
        judges = saved_configuration(evaluation, judge_inputs, EvaluationConfig)
        if judges.stage != generation.stage or judges.budget != generation.budget or judges.status != "frozen":
            raise ValueError("saved benchmark profiles do not share frozen status and budget")
        if context.exists():
            values = judges.model_dump(mode="json")
            values["budget"]["stage_limit_usd"] = "0"
            if values != freeze["benchmark_judge_config"] or evaluation.prompt_sha256 != freeze["inputs_sha256"]["prompts/pairwise_judge.txt"]:
                raise ValueError("saved judging differs from its accepted protocol freeze")
        _, _, pairs = load_pairs(root, generation_run_id, "benchmark", journal)
        rebuilt = evaluation_schedule(source, pairs, "benchmark", judges,
                                      (judge_inputs / "judge_prompt.txt").read_text(),
                                      evaluation.prompt_sha256, saved_loader(evaluation, judge_inputs))
        if rebuilt != evaluation.schedule:
            raise ValueError("saved benchmark judgment schedule differs from copied inputs")
    items = [("generation", item) for item in source.schedule]
    if evaluation:
        items += [("audit" if item.audit else "base", item) for item in evaluation.schedule]
    counts = {"generation": 0, "base": 0, "audit": 0}
    missing, metadata_missing, observations = [], [], []
    groups = defaultdict(list)
    for phase, item in items:
        result = journal.success(item.request_key)
        if result is None:
            previous = journal.latest_result(item.request_key)
            missing.append({"phase": phase, "request_key": item.request_key,
                            "status": previous.status if previous else "not_completed"})
            continue
        validate_response(item, result)
        try:
            validate_attempt(item, result)
        except ValueError as exc:
            metadata_missing.append({"request_key": item.request_key, "reason": str(exc)})
        counts[phase] += 1
        cost = resolved_cost(journal, result)
        row = {"phase": phase, "model": item.model_key, "request_key": item.request_key,
               "task_id": item.task_id, "category": item.category,
               "condition": item.variant if phase == "generation" else phase,
               "requested_model": item.requested_model, "returned_model": result.returned_model,
               "requested_endpoint": item.endpoint, "returned_provider": result.returned_provider,
               "returned_endpoint": result.returned_endpoint, "finish_reason": result.finish_reason,
               "usage": result.usage, "latency_seconds": result.latency_seconds,
               "output_characters": len(result.text), "actual_usd": str(cost) if cost is not None else None}
        observations.append(row)
        groups[f"{phase}/{item.model_key}/{row['condition']}"].append(row)
    attempts = []
    keys = {item.request_key for _, item in items}
    for start in journal.started.values():
        if start.request_key not in keys:
            continue
        result = journal.results.get(start.attempt_id)
        reconciliation = journal.reconciled.get(start.attempt_id)
        cost = reconciliation.actual_usd if reconciliation else (result.actual_usd if result else None)
        attempts.append({"attempt_id": start.attempt_id, "request_key": start.request_key,
                         "run_id": start.run_id, "attempt_number": start.attempt_number,
                         "status": result.status if result else ("reconciled_no_response" if reconciliation else "pending"),
                         "actual_usd": str(cost) if cost is not None else None,
                         "error_type": result.error_type if result else None})
    project = journal.costs(project_prior(root, generation.budget.prior_spend_usd))
    stage = journal.costs(stage=generation.stage)
    complete = evaluation is not None and counts == {"generation": 400, "base": 400, "audit": 80} and not missing
    analysis = analyze(root, evaluation_run_id) if complete else None
    within_limits = (stage["accounted_usd"] <= generation.budget.stage_limit_usd
                     and project["accounted_usd"] <= generation.budget.project_limit_usd)
    return {"kind": "benchmark", "generation_run_id": generation_run_id,
            "evaluation_run_id": evaluation_run_id, "complete": complete,
            "expected_counts": {"generation": 400, "base": 400, "audit": 80}, "completed_counts": counts,
            "judging_manifest_available": evaluation is not None, "missing": missing,
            "judgments_not_yet_scheduled": 0 if evaluation else 480,
            "metadata_complete": not metadata_missing, "missing_required_metadata": metadata_missing,
            "accounting_complete": not project["unknown_cost_attempts"], "budget_within_limits": within_limits,
            "project_costs": stringify_costs(project), "stage_costs": stringify_costs(stage),
            "attempts": attempts, "failures": [a for a in attempts if a["status"] != "success"],
            "observations": observations,
            "groups": {key: {"responses": len(rows),
                              "successful_response_cost_usd": str(sum((Decimal(r["actual_usd"]) for r in rows), Decimal("0"))) if all(r["actual_usd"] is not None for r in rows) else None,
                              "latency_seconds": numeric_summary([r["latency_seconds"] for r in rows]),
                              "output_characters": numeric_summary([r["output_characters"] for r in rows])}
                       for key, rows in sorted(groups.items())},
            "offline_validation": {key: analysis[key] for key in ("task_clusters", "pairs", "base_judgments", "audit_judgments", "audit_consistency")} if analysis else None,
            "ready_for_owner_review": complete and not metadata_missing and not project["unknown_cost_attempts"] and within_limits,
            "limitations": ["Returned endpoint/precision may be unavailable; provider restrictions are requested controls.",
                            "Client latency includes transport orchestration.",
                            "Statistical reporting and notebook remain M8; development observations are excluded."],
            "inference_calls": 0}


def freeze_benchmark(root, generation_run_id, evaluation_run_id):
    """Snapshot the cumulative journal and linked runs; never lock or reset the live ledger."""
    with project_lock(root):
        report = benchmark_report(root, generation_run_id, evaluation_run_id)
        if not report["ready_for_owner_review"]:
            raise ValueError("cannot freeze an incomplete, invalid or unreconciled benchmark")
        target = root / "frozen" / evaluation_run_id
        if target.exists():
            inventory = strict_json((target / "inventory.json").read_text())
            if any(file_digest(target / name) != expected for name, expected in inventory["files"].items()):
                raise ValueError("frozen benchmark inventory integrity failure")
            return inventory
        temporary = target.with_name(target.name + ".preparing")
        if temporary.exists():
            raise ValueError("inspect interrupted benchmark freeze before retrying")
        temporary.mkdir(parents=True)
        journal = Journal(root)
        linked = {generation_run_id, evaluation_run_id, *(s.run_id for s in journal.started.values())}
        for name in ("project.json", "attempts.jsonl"):
            shutil.copyfile(root / name, temporary / name)
        for run_id in sorted(linked):
            shutil.copytree(root / "runs" / run_id, temporary / "runs" / run_id)
        evidence = root / "m7-evidence"
        if evidence.exists():
            shutil.copytree(evidence, temporary / "m7-evidence")
        write_new(temporary / "benchmark-report.json", (canonical(report) + "\n").encode())
        inventory = {"schema_version": 1, "generation_run_id": generation_run_id,
                     "evaluation_run_id": evaluation_run_id,
                     "files": {str(p.relative_to(temporary)): file_digest(p)
                               for p in sorted(temporary.rglob("*")) if p.is_file()}}
        write_new(temporary / "inventory.json", (canonical(inventory) + "\n").encode())
        temporary.rename(target)
        return inventory
