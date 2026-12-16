"""M6 planning and saved-pilot diagnostics; no inference or statistical tests."""

from collections import defaultdict
from decimal import Decimal, ROUND_CEILING
from pathlib import Path
from statistics import mean
from types import SimpleNamespace

from pydantic import TypeAdapter
import yaml

from .analysis import analyze
from .data import UniqueLoader, canonical, digest, file_digest, load_config, load_tasks
from .evaluation import (
    build_evaluation, evaluation_schedule, judgment_body, load_judges, load_pairs,
)
from .evaluation_schemas import EvaluationConfig, EvaluationManifest
from .generation import plan_report, reported_cost, stringify_costs
from .planning import build_schedule, endpoint_metadata, prices, saved_endpoint_metadata, user_prompt
from .schemas import ExperimentConfig, Identifier
from .storage import Journal, project_prior, read_manifest


ANALYSIS_SETTINGS = {
    "status": "proposed_pending_final_owner_review",
    "unit": "task", "bootstrap_repetitions": 10000, "bootstrap_seed": 20261213,
    "bootstrap_rng": "Python random.Random (MT19937), locked Python runtime",
    "bootstrap_sampling": "ten whole tasks with replacement within each of five categories",
    "bootstrap_interval": "percentile 95%; linearly interpolated 0.025/0.975 quantiles",
    "hypothesis_test": "two-sided one-sample t-test of 50 task means against 0.5; alpha=0.05",
    "zero_variance_t_test": "null statistic/p-value with explicit undefined reason",
    "kappa": "unweighted, decoded role/control/tie labels; null when denominator is zero",
    "audit_policy": "excluded from primary preference; consistency reported separately per judge",
    "development_policy": "exclude pilot, sanity and all other development observations",
    "implementation": "statistical calculations and notebook deferred to M8",
}


def compatible_pilot_configs(generation, judges):
    if len(generation.models) != 4 or {m.family for m in generation.models} != {"gpt", "claude", "gemini", "qwen"}:
        raise ValueError("pilot requires the fixed four-generator families")
    if generation.stage != judges.stage or generation.budget != judges.budget:
        raise ValueError("pilot generation and judging must share one stage and identical budget settings")
    if (generation.dataset_version, generation.role_version) != (judges.dataset_version, judges.role_version):
        raise ValueError("pilot dataset/role versions must agree")


def catalog_sources(config, config_path):
    from .data import strict_json
    paths = sorted({(config_path.parent / m.endpoint_snapshot).parent / "manifest.json" for m in config.models})
    return [{"path": str(path), "sha256": file_digest(path),
             "retrieved_at": strict_json(path.read_text())["retrieved_at"]} for path in paths]


def pilot_plan(root, dataset, generation_path, judges_path, source_run_id=None):
    """Cold judging estimates use a declared text-size assumption, never fake results."""
    generation, judges = load_config(generation_path), load_judges(judges_path)
    compatible_pilot_configs(generation, judges)
    tasks = load_tasks(dataset, "pilot")
    schedule = build_schedule(tasks, generation, generation_path.parent, file_digest(dataset))
    journal = Journal(root)
    if source_run_id:
        manifest = build_evaluation(root, source_run_id, "pilot", judges, judges_path, "m6-pilot-plan")
        source = read_manifest(root / "runs" / source_run_id / "manifest.json")
        if source.dataset_sha256 != file_digest(dataset) or source.config != generation.model_dump(mode="json"):
            raise ValueError("saved pilot generation differs from the supplied dataset/configuration")
        judgments = manifest.schedule
        method = "Exact saved candidate texts; conservative input bytes and maximum judge output."
    else:
        indexed = {(r.task_id, r.model_key, r.variant): r for r in schedule}
        pairs = []
        for task in sorted(tasks, key=lambda t: t.test_case_id):
            for model in sorted(generation.models, key=lambda m: m.key):
                # This is an explicit planning assumption, not a tokenizer bound.
                text = "x" * (model.parameters.max_tokens * 4)
                candidate = SimpleNamespace(text=text, response_sha256=digest(text))
                control = indexed[(task.test_case_id, model.key, "control")], candidate
                role = indexed[(task.test_case_id, model.key, "role")], candidate
                pairs.append((task, model.key, digest([task.test_case_id, model.key]), control, role))
        source = SimpleNamespace(dataset_sha256=file_digest(dataset))
        prompt_path = judges_path.parent / judges.prompt_path
        judgments = evaluation_schedule(source, pairs, "pilot", judges, prompt_path.read_text(),
                                        file_digest(prompt_path),
                                        lambda model: endpoint_metadata(model, judges_path.parent))
        method = ("Cold assumption: each candidate uses its full output limit at 4 UTF-8 bytes/token; "
                  "input byte proxy plus 256, maximum judge output. Not a guaranteed size/billing bound. "
                  "Replan with --generation-run-id before judging.")
    gen_report, judge_report = plan_report(schedule, journal, generation), plan_report(judgments, journal, judges)
    fields = ("estimated_pending_usd", "reserved_pending_usd", "estimated_maximum_attempts_usd",
              "reserved_maximum_attempts_usd")
    combined = {field: sum((Decimal(r[field]) for r in (gen_report, judge_report)), Decimal("0")) for field in fields}
    stage = journal.costs(stage=generation.stage)
    project = journal.costs(project_prior(root, generation.budget.prior_spend_usd))
    # A proposal only. Existing config/key limits must be explicitly approved separately.
    proposal = (stage["accounted_usd"] + combined["reserved_pending_usd"] * Decimal("1.25")).to_integral_value(rounding=ROUND_CEILING)
    key_total = (project["accounted_usd"] + proposal - stage["accounted_usd"]).to_integral_value(rounding=ROUND_CEILING)
    return {
        "kind": "pilot", "generation_requests": 40, "pairs": 20, "base_judgments": 40,
        "audit_pairs": 4, "audit_judgments": 8, "planned_calls_before_retries": 88,
        "generation": gen_report, "judging": judge_report, "judging_estimate_method": method,
        "combined": {k: str(v) for k, v in combined.items()}, "shared_stage": generation.stage,
        "proposed_stage_limit_usd": str(proposal), "proposed_key_total_limit_usd": str(key_total),
        "proposal_method": "shared stage spend + 1.25 times pending 1.5x reservations, rounded up to dollars",
        "proposal_fits_project_with_headroom": project["accounted_usd"] + proposal - stage["accounted_usd"] + generation.budget.headroom_usd < generation.budget.project_limit_usd,
        "all_attempt_reservations_fit_project": project["accounted_usd"] + combined["reserved_maximum_attempts_usd"] + generation.budget.headroom_usd < generation.budget.project_limit_usd,
        "catalog_sources": catalog_sources(generation, generation_path) + catalog_sources(judges, judges_path),
        "metadata_refresh_required_before_live": True, "paid_execution_authorized": False,
        "inference_calls": 0,
    }


def saved_loader(manifest, inputs):
    cache = {}
    def resolve(model):
        if model.key in cache:
            return cache[model.key]
        hashes = {r.snapshot_sha256 for r in manifest.schedule if r.model_key == model.key}
        if len(hashes) != 1:
            raise ValueError("pilot model has missing or inconsistent snapshot identities")
        cache[model.key] = saved_endpoint_metadata(model, inputs, hashes.pop())
        return cache[model.key]
    return resolve


def saved_configuration(manifest, inputs, schema):
    config = schema.model_validate(yaml.load((inputs / "config.yaml").read_text(), Loader=UniqueLoader))
    if config.model_dump(mode="json") != manifest.config:
        raise ValueError("saved pilot configuration differs from its manifest")
    return config


def token_count(result, name):
    value = (result.usage or {}).get(name)
    return value if type(value) is int and value >= 0 else None


def numeric_summary(values):
    known = [v for v in values if v is not None]
    return {"known": len(known), "missing": len(values) - len(known),
            "sum": sum(known) if known else None, "mean": mean(known) if known else None,
            "maximum": max(known) if known else None}


def attempt_cost(journal, start):
    if start.attempt_id in journal.reconciled:
        return journal.reconciled[start.attempt_id].actual_usd
    result = journal.results.get(start.attempt_id)
    return result.actual_usd if result else None


def resolved_cost(journal, result):
    reconciliation = journal.reconciled.get(result.attempt_id)
    return reconciliation.actual_usd if reconciliation else result.actual_usd


def validate_response(item, result):
    raw = result.raw_response
    if (raw.get("model") not in {item.requested_model, item.canonical_model}
            or (raw.get("provider") and raw["provider"] != item.expected_provider)
            or (raw.get("provider_endpoint") and raw["provider_endpoint"] != item.endpoint)
            or raw.get("usage") != result.usage or reported_cost(raw) != result.actual_usd
            or raw.get("model") != result.returned_model or raw.get("provider") != result.returned_provider
            or raw.get("provider_endpoint") != result.returned_endpoint):
        raise ValueError("saved pilot response metadata/cost is inconsistent")
    message = raw["choices"][0]["message"]
    if message.get("refusal") or message.get("tool_calls") or result.finish_reason != "stop":
        raise ValueError("saved pilot success contains refusal, tools or abnormal finish")


def full_run_projection(benchmark, tasks, source, evaluation, journal, generation, judges,
                        generation_loader, judge_loader, instructions, project):
    """Scenario estimates from five pilot tasks; no confidence or budget guarantee."""
    benchmark_tasks = load_tasks(benchmark, "benchmark")
    if ({t.test_case_id for t in tasks} & {t.test_case_id for t in benchmark_tasks}
            or {" ".join(t.prompt.lower().split()) for t in tasks}
            & {" ".join(t.prompt.lower().split()) for t in benchmark_tasks}):
        raise ValueError("pilot and benchmark tasks must remain separate")
    gen_samples = {(r.category, r.model_key, r.variant): (r, journal.success(r.request_key)) for r in source.schedule}
    judge_samples = {(r.category, r.generator_key, r.model_key): (r, journal.success(r.request_key))
                     for r in evaluation.schedule if not r.audit}
    model_samples = {m.key: [journal.success(r.request_key) for r in source.schedule if r.model_key == m.key]
                     for m in generation.models}
    judge_outputs = {m.key: [token_count(journal.success(r.request_key), "completion_tokens")
                            for r in evaluation.schedule if r.model_key == m.key] for m in judges.models}
    totals, upper = defaultdict(lambda: Decimal("0")), defaultdict(lambda: Decimal("0"))
    for task in benchmark_tasks:
        for model in generation.models:
            input_price, output_price = prices(generation_loader(model)[0])
            for variant in ("control", "role"):
                item, result = gen_samples[(task.category, model.key, variant)]
                old_bytes = len(item.body["messages"][0]["content"].encode("utf-8")) + 256
                new_bytes = len(user_prompt(task, variant).encode("utf-8")) + 256
                input_tokens = Decimal(token_count(result, "prompt_tokens")) * Decimal(new_bytes) / Decimal(old_bytes)
                output_tokens = token_count(result, "completion_tokens")
                estimated = input_tokens * input_price + output_tokens * output_price
                # Preserve observed charges above catalog-priced usage (fees, rounding, etc.).
                observed_basis = token_count(result, "prompt_tokens") * input_price + output_tokens * output_price
                factor = max(Decimal("1"), resolved_cost(journal, result) / observed_basis) if observed_basis else Decimal("1")
                totals["generation/" + model.key] += max(estimated * factor, resolved_cost(journal, result))
                max_output = max(token_count(r, "completion_tokens") for r in model_samples[model.key])
                upper["generation/" + model.key] += max((input_tokens * input_price + max_output * output_price) * factor,
                                                       resolved_cost(journal, result))
            control = gen_samples[(task.category, model.key, "control")][1].text
            role = gen_samples[(task.category, model.key, "role")][1].text
            for judge in judges.models:
                item, result = judge_samples[(task.category, model.key, judge.key)]
                a, b = (control, role) if item.a_variant == "control" else (role, control)
                body = judgment_body(judge, instructions, task, a, b)
                old_bytes = len(canonical(item.body).encode("utf-8")) + 256
                new_bytes = len(canonical(body).encode("utf-8")) + 256
                input_tokens = Decimal(token_count(result, "prompt_tokens")) * Decimal(new_bytes) / Decimal(old_bytes)
                input_price, output_price = prices(judge_loader(judge)[0])
                output_tokens = token_count(result, "completion_tokens")
                observed_basis = token_count(result, "prompt_tokens") * input_price + output_tokens * output_price
                factor = max(Decimal("1"), resolved_cost(journal, result) / observed_basis) if observed_basis else Decimal("1")
                # 10 base + 2 reverse judgments per category/generator/judge stratum.
                totals["judging/" + judge.key] += max((input_tokens * input_price + output_tokens * output_price) * factor,
                                                     resolved_cost(journal, result)) * Decimal("1.2")
                upper["judging/" + judge.key] += max((input_tokens * input_price + max(judge_outputs[judge.key]) * output_price) * factor,
                                                    resolved_cost(journal, result)) * Decimal("1.2")
    # Round projected components upward at 12 decimals so displayed components
    # sum exactly regardless of dictionary iteration order. Ledger money is untouched.
    totals = {key: value.quantize(Decimal("0.000000000001"), rounding=ROUND_CEILING)
              for key, value in sorted(totals.items())}
    central = sum(totals.values(), Decimal("0"))
    maximum_output_scenario = max(central, sum(upper.values(), Decimal("0"))).quantize(
        Decimal("0.000000000001"), rounding=ROUND_CEILING)
    with_contingency = maximum_output_scenario * Decimal("1.25")
    cumulative = project["accounted_usd"] + with_contingency
    return {
        "benchmark_sha256": file_digest(benchmark), "generation_requests": 400,
        "base_judgments": 400, "audit_judgments": 80, "planned_calls": 880,
        "first_pass_usd": str(central), "components_usd": {k: str(v) for k, v in sorted(totals.items())},
        "maximum_observed_output_scenario_usd": str(maximum_output_scenario),
        "retry_contingency_fraction": "0.25", "with_contingency_usd": str(with_contingency),
        "three_attempt_scenario_usd": str(maximum_output_scenario * 3),
        "project_spent_including_pilot_usd": str(project["accounted_usd"]),
        "projected_cumulative_usd": str(cumulative), "headroom_usd": str(generation.budget.headroom_usd),
        "fits_project_with_headroom": cumulative + generation.budget.headroom_usd < generation.budget.project_limit_usd,
        "method": "Category/model/condition pilot output and input-token/UTF-8-byte ratios applied to all benchmark prompts; judge inputs reuse corresponding pilot candidate texts; highest catalog text/cache/reasoning prices; no assumed cache discounts; audit weight 1.2.",
        "limitations": "One task per category, unknown benchmark answer lengths and changing reasoning usage; maximum observed outputs and 25% contingency are scenarios, not confidence intervals or guaranteed bounds. Full-run authorization remains required.",
    }


def pilot_report(root, run_id, benchmark=None):
    TypeAdapter(Identifier).validate_python(run_id)
    evaluation = read_manifest(root / "runs" / run_id / "manifest.json")
    if not isinstance(evaluation, EvaluationManifest) or evaluation.kind != "pilot":
        raise ValueError("pilot reporting requires a separate pilot evaluation manifest")
    journal = Journal(root)
    source, tasks, pairs = load_pairs(root, evaluation.source_run_id, "pilot", journal)
    context_path = root / "runs" / source.run_id / "environment/pilot-context.json"
    if context_path.exists():
        from .data import strict_json
        context = strict_json(context_path.read_text())
        saved_benchmark = context_path.with_name("benchmark.jsonl")
        if (context.get("manifest_identity") != source.identity
                or file_digest(saved_benchmark) != context.get("benchmark_sha256")):
            raise ValueError("saved pilot benchmark context integrity check failed")
        if benchmark is None:
            benchmark = saved_benchmark
        elif file_digest(benchmark) != context["benchmark_sha256"]:
            raise ValueError("benchmark differs from saved pilot projection context")
    gen_inputs = root / "runs" / source.run_id / "inputs"
    judge_inputs = root / "runs" / run_id / "inputs"
    generation = saved_configuration(source, gen_inputs, ExperimentConfig)
    judges = saved_configuration(evaluation, judge_inputs, EvaluationConfig)
    compatible_pilot_configs(generation, judges)
    gen_loader, judge_loader = saved_loader(source, gen_inputs), saved_loader(evaluation, judge_inputs)
    if build_schedule(tasks, generation, Path(), source.dataset_sha256, metadata_loader=gen_loader) != source.schedule:
        raise ValueError("saved pilot generation schedule differs from copied inputs")
    instructions = (judge_inputs / "judge_prompt.txt").read_text()
    expected = evaluation_schedule(source, pairs, "pilot", judges, instructions, evaluation.prompt_sha256, judge_loader)
    if expected != evaluation.schedule:
        raise ValueError("saved pilot evaluation schedule differs from copied inputs")
    items = {r.request_key: r for r in source.schedule + evaluation.schedule}
    groups, missing, metadata_missing, examples = defaultdict(list), [], [], []
    observations = []
    generation_keys = {r.request_key for r in source.schedule}
    for key, item in items.items():
        result = journal.success(key)
        if result is None:
            missing.append(key)
            continue
        validate_response(item, result)
        phase = "generation" if key in generation_keys else "judging"
        condition = item.variant if phase == "generation" else ("audit" if item.audit else "base")
        group = f"{phase}/{item.model_key}/{condition}"
        groups[group].append((item, result))
        absent = [field for field in ("prompt_tokens", "completion_tokens", "total_tokens") if token_count(result, field) is None]
        if not result.returned_provider:
            absent.append("returned_provider")
        if absent:
            metadata_missing.append({"request_key": key, "fields": absent})
        observations.append({"request_key": key, "phase": phase, "model": item.model_key,
                             "category": item.category, "condition": condition,
                             "requested_model": item.requested_model, "expected_provider": item.expected_provider,
                             "returned_model": result.returned_model, "returned_provider": result.returned_provider,
                             "requested_endpoint": item.endpoint, "returned_endpoint": result.returned_endpoint,
                             "finish_reason": result.finish_reason, "usage": result.usage,
                             "completion_limit": item.body["max_tokens"],
                             "near_output_limit": (token_count(result, "completion_tokens") is not None and
                                                   token_count(result, "completion_tokens") >= item.body["max_tokens"] * 0.9),
                             "output_characters": len(result.text), "output_utf8_bytes": len(result.text.encode("utf-8")),
                             "latency_seconds": result.latency_seconds,
                             "actual_usd": str(resolved_cost(journal, result)) if resolved_cost(journal, result) is not None else None})
        if phase == "judging" and not item.audit:
            examples.append({"pair_id": item.pair_id, "category": item.category, "generator": item.generator_key,
                             "judge": item.model_key, "a_variant": item.a_variant,
                             "winner": result.verdict.winner, "decoded": result.decoded,
                             "preference": result.preference, "justification": result.verdict.justification})
    attempts = []
    for start in journal.started.values():
        if start.request_key not in items:
            continue
        result = journal.results.get(start.attempt_id)
        cost = attempt_cost(journal, start)
        item = items[start.request_key]
        phase = "generation" if start.request_key in generation_keys else "judging"
        condition = item.variant if phase == "generation" else ("audit" if item.audit else "base")
        reconciliation = journal.reconciled.get(start.attempt_id)
        status = result.status if result else ("reconciled_no_response" if reconciliation else "pending")
        attempts.append({"attempt_id": start.attempt_id, "run_id": start.run_id, "request_key": start.request_key,
                         "phase": phase, "model": item.model_key, "condition": condition,
                         "attempt_number": start.attempt_number, "status": status,
                         "response_available": result is not None, "reconciled": reconciliation is not None,
                         "error_type": result.error_type if result else None,
                         "actual_usd": str(cost) if cost is not None else None})
    project = journal.costs(project_prior(root, generation.budget.prior_spend_usd))
    stage = journal.costs(stage=generation.stage)
    complete = not missing
    accounting_complete = not project["unknown_cost_attempts"]
    summary = {}
    for group, entries in sorted(groups.items()):
        costs = [a["actual_usd"] for a in attempts if f"{a['phase']}/{a['model']}/{a['condition']}" == group]
        summary[group] = {"responses": len(entries),
                          "attempts": len(costs),
                          "actual_usd": str(sum((Decimal(c) for c in costs), Decimal("0"))) if all(c is not None for c in costs) else None,
                          "latency_seconds": numeric_summary([r.latency_seconds for _, r in entries]),
                          "output_characters": numeric_summary([len(r.text) for _, r in entries]),
                          "usage": {field: numeric_summary([token_count(r, field) for _, r in entries])
                                    for field in ("prompt_tokens", "completion_tokens", "total_tokens")}}
    analysis = analyze(root, run_id) if complete else None
    labels = defaultdict(dict)
    for item in examples:
        labels[item["pair_id"]][item["judge"]] = item["decoded"]
    agreement = None
    if complete:
        matches = sum(len(set(verdicts.values())) == 1 for verdicts in labels.values())
        agreement = {"pairs": 20, "agreeing_pairs": matches, "fraction": matches / 20,
                     "labels": "decoded role/control/tie; agreement is not validity"}
    projection = None
    if complete and accounting_complete and not metadata_missing and benchmark is not None:
        projection = full_run_projection(benchmark, tasks, source, evaluation, journal, generation, judges,
                                         gen_loader, judge_loader, instructions, project)
    within_limits = (project["accounted_usd"] <= generation.budget.project_limit_usd
                     and stage["accounted_usd"] <= generation.budget.stage_limit_usd)
    return {
        "kind": "pilot", "run_id": run_id, "source_run_id": source.run_id,
        "complete": complete, "scheduled_generations": 40, "scheduled_base_judgments": 40,
        "scheduled_audit_judgments": 8, "missing_request_keys": sorted(missing),
        "accounting_complete": accounting_complete, "budget_within_limits": within_limits,
        "project_costs": stringify_costs(project), "stage_costs": stringify_costs(stage),
        "remaining_project_usd": str(generation.budget.project_limit_usd - project["accounted_usd"]),
        "cohort_cost_usd": str(sum((Decimal(a["actual_usd"]) for a in attempts), Decimal("0"))) if all(a["actual_usd"] is not None for a in attempts) else None,
        "attempts": attempts, "failures": [a for a in attempts if a["status"] != "success"],
        "metadata_complete": not metadata_missing, "missing_required_metadata": metadata_missing,
        "observations": observations, "groups": summary, "inter_judge_agreement": agreement,
        "decoded_base_verdicts": examples, "analysis": analysis, "full_run_projection": projection,
        "ready_for_owner_review": complete and accounting_complete and within_limits and not metadata_missing and projection is not None,
        "freeze_candidate": {"status": "pending_live_validation_and_final_owner_approval",
                             "pilot_dataset_sha256": source.dataset_sha256,
                             "benchmark_sha256": file_digest(benchmark) if benchmark else None,
                             "generation_identity": source.identity, "evaluation_identity": evaluation.identity,
                             "generation_config_sha256": source.config_sha256, "judge_config_sha256": evaluation.config_sha256,
                             "judge_prompt_sha256": evaluation.prompt_sha256,
                             "generation_config": source.config, "judge_config": evaluation.config,
                             "environment": {"generation": source.environment, "evaluation": evaluation.environment},
                             "analysis_settings": ANALYSIS_SETTINGS},
        "limitations": ["Pilot preferences are diagnostics, excluded from final benchmark analysis.",
                        "Absent returned endpoints/precision remain unavailable; routing restrictions are requested controls.",
                        "Latency is client-observed elapsed time and can include transport orchestration.",
                        "Near-limit usage is a review flag, not proof of truncation; no arbitrary agreement threshold is imposed.",
                        "No paid execution, protocol freeze or M7 authorization follows from this report."],
        "inference_calls": 0,
    }
