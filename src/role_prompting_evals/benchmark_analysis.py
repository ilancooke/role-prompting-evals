"""M8 offline analysis of the complete frozen benchmark, with provenance."""

from collections import defaultdict
from decimal import Decimal, ROUND_DOWN
import importlib.metadata
from pathlib import Path
import platform
from statistics import mean, median

from .analysis import analyze
from .benchmark import benchmark_report
from .data import file_digest, strict_json
from .evaluation import decode, load_pairs
from .evaluation_schemas import EvaluationManifest
from .pilot import attempt_cost
from .statistics import (BOOTSTRAP_REPETITIONS, BOOTSTRAP_SEED, BaseObservation,
                         stratified_bootstrap, summarize_base, task_t_test)
from .storage import Journal, read_manifest


ANALYSIS_VERSION = "m8-analysis-v1"
ANALYSIS_SETTINGS = {
    "status": "owner_approved_frozen", "unit": "task",
    "bootstrap_repetitions": BOOTSTRAP_REPETITIONS, "bootstrap_seed": BOOTSTRAP_SEED,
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
LIMITATIONS = [
    "Inference uses 50 task clusters, not 200 independent pairs or 400 independent judgments.",
    "Tasks are a curated convenience sample; uncertainty is conditional on these categories and fixed models/judges.",
    "The t-test assumes independent task means and an adequate sampling approximation; related task templates can weaken it.",
    "A single generation per task/model/condition does not estimate within-prompt generation variability.",
    "Small subgroups have limited power; subgroup results are descriptive, without confirmatory tests.",
    "Nonsignificance is not equivalence; significance alone does not establish practical importance. No practical-effect threshold was frozen.",
    "Agreement and kappa measure judge reliability, not correctness or agreement with human experts; sanity tests cover clear cases only.",
    "Sonnet generators and the Opus judge share a model family; judges can share reference errors and style preferences.",
    "Reverse-order disagreements combine position sensitivity and ordinary variability; consistency does not prove absence of position bias.",
    "Relative preference does not measure absolute quality; two poor answers can tie or receive a winner.",
    "Response characters measure visible length; completion token usage may include billed reasoning and is not a common cross-model tokenizer.",
    "Latency includes transport/operator orchestration; randomized serial scheduling does not isolate provider processing time.",
    "Returned endpoint/precision can be unavailable; requested provider restrictions do not establish unreturned precision.",
    "The experiment concerns these exact role sentences; added tokens and persona semantics are not isolated.",
    "Illustrative examples are selected transparently and are not prevalence estimates or a new human-labeled evaluation.",
]


def verify_inventory(root, *, required=True):
    path = root / "inventory.json"
    if not path.exists():
        if required:
            raise ValueError("frozen analysis requires inventory.json")
        return None
    inventory = strict_json(path.read_text())
    for name, expected in inventory["files"].items():
        target = (root / name).resolve()
        if not target.is_relative_to(root.resolve()) or file_digest(target) != expected:
            raise ValueError("frozen inventory integrity failure")
    actual = {str(p.relative_to(root)) for p in root.rglob("*") if p.is_file() and p != path}
    if actual != set(inventory["files"]):
        raise ValueError("frozen inventory contains missing or unlisted files")
    return {"sha256": file_digest(path), "files_verified": len(inventory["files"])}


def distribution(values):
    known = [x for x in values if x is not None]
    return {"known": len(known), "missing": len(values) - len(known),
            "mean": mean(known) if known else None, "median": median(known) if known else None,
            "minimum": min(known) if known else None, "maximum": max(known) if known else None}


def operational_summary(observations):
    """Accepted responses and within-pair changes; failed charges are separate."""
    grouped, generations = defaultdict(list), {}
    for row in observations:
        grouped[(row["phase"], row["model"], row["condition"])].append(row)
        if row["phase"] == "generation":
            generations[(row["task_id"], row["model"], row["condition"])] = row
    groups = []
    for (phase, model, condition), rows in sorted(grouped.items()):
        groups.append({"phase": phase, "model": model, "condition": condition, "responses": len(rows),
                       "cost_usd": str(sum((Decimal(r["actual_usd"]) for r in rows), Decimal("0"))),
                       "latency_seconds": distribution([r["latency_seconds"] for r in rows]),
                       "visible_characters": distribution([r["output_characters"] for r in rows]),
                       "completion_tokens": distribution([r["usage"].get("completion_tokens") for r in rows])})
    paired = []
    for task, model in sorted({(task, model) for task, model, _ in generations}):
        control, role = (generations[(task, model, condition)] for condition in ("control", "role"))
        paired.append({"task_id": task, "category": role["category"], "generator": model,
                       "visible_characters_difference": role["output_characters"] - control["output_characters"],
                       "latency_seconds_difference": role["latency_seconds"] - control["latency_seconds"],
                       "completion_tokens_difference": role["usage"]["completion_tokens"] - control["usage"]["completion_tokens"],
                       "cost_usd_difference": str(Decimal(role["actual_usd"]) - Decimal(control["actual_usd"]))})
    differences = []
    for model in sorted({r["generator"] for r in paired}):
        selected = [r for r in paired if r["generator"] == model]
        differences.append({"generator": model, "pairs": len(selected),
                            **{key: distribution([r[key] for r in selected]) for key in
                               ("visible_characters_difference", "latency_seconds_difference", "completion_tokens_difference")},
                            "mean_cost_usd_difference": str(sum((Decimal(r["cost_usd_difference"]) for r in selected), Decimal("0")) / len(selected))})
    return {"groups": groups, "paired_differences": paired, "paired_summary": differences,
            "difference_direction": "role minus control; descriptive only"}


def select_examples(pairs, base, audits):
    """First task-ID/model pair for each stated diagnostic; never select by prose."""
    ordered = sorted(pairs, key=lambda p: (p[0].test_case_id, p[1]))
    judges = sorted({judge for _, judge in base})
    selected = []
    for label in ("role", "control", "tie", "disagreement"):
        for pair in ordered:
            outcomes = [base[(pair[2], j)]["label"] for j in judges]
            match = len(set(outcomes)) > 1 if label == "disagreement" else set(outcomes) == {label}
            if match:
                selected.append(("first_pair_with_" + label, pair))
                break
    for judge in judges:
        for pair in ordered:
            if (pair[2], judge) in audits and audits[(pair[2], judge)]["label"] != base[(pair[2], judge)]["label"]:
                selected.append(("first_audit_transition_" + judge, pair))
                break
    examples = []
    for reason, (task, model, pair_id, control, role) in selected:
        examples.append({"selection": reason, "task_id": task.test_case_id, "category": task.category,
                         "generator": model, "pair_id": pair_id, "prompt": task.prompt,
                         "reference_facts": task.reference_facts, "criteria": task.evaluation_criteria,
                         "responses": {"control": control[1].text, "role": role[1].text},
                         "response_hashes": {"control": control[1].response_sha256, "role": role[1].response_sha256},
                         "judgments": {j: base[(pair_id, j)] for j in judges},
                         "audits": {j: audits[(pair_id, j)] for j in judges if (pair_id, j) in audits}})
    return examples


def benchmark_analysis(root, generation_run_id, evaluation_run_id, *, require_inventory=True):
    root = Path(root)
    inventory = verify_inventory(root, required=require_inventory)
    evidence = benchmark_report(root, generation_run_id, evaluation_run_id)
    if not evidence["ready_for_owner_review"]:
        raise ValueError("M8 requires complete, valid, billed benchmark results within approved limits")
    freeze_path = root / "runs" / generation_run_id / "environment/m6-freeze.json"
    if not freeze_path.exists():
        raise ValueError("M8 requires the saved owner-approved protocol freeze")
    freeze = strict_json(freeze_path.read_text())
    if (freeze.get("status") != "owner_approved_frozen" or freeze.get("protocol_version") != "1.0"
            or freeze.get("analysis_settings") != ANALYSIS_SETTINGS):
        raise ValueError("saved analysis specification differs from the approved freeze")
    journal = Journal(root)
    source, tasks, pairs = load_pairs(root, generation_run_id, "benchmark", journal)
    evaluation = read_manifest(root / "runs" / evaluation_run_id / "manifest.json")
    if not isinstance(evaluation, EvaluationManifest):
        raise ValueError("M8 requires a benchmark evaluation manifest")
    judges = sorted(m["key"] for m in evaluation.config["models"])
    generators = sorted(m["key"] for m in source.config["models"])
    categories = {t.test_case_id: t.category for t in tasks}
    rows, base, audits = [], {}, {}
    for item in evaluation.schedule:
        result = journal.success(item.request_key)
        label, _ = decode(result.verdict.winner, item.a_variant)
        detail = {"label": label, "justification": result.verdict.justification,
                  "request_key": item.request_key, "attempt_id": result.attempt_id,
                  "a_variant": item.a_variant}
        (audits if item.audit else base)[(item.pair_id, item.model_key)] = detail
        if not item.audit:
            rows.append(BaseObservation(task_id=item.task_id, category=item.category,
                                        generator=item.generator_key, judge=item.model_key,
                                        pair_id=item.pair_id, label=label))
    summary = summarize_base(rows, categories, generators, judges)
    previous = analyze(root, evaluation_run_id)
    if (summary["task_scores"] != previous["task_scores"] or summary["task_clusters"] != 50
            or summary["pairs"] != 200 or summary["base_judgments"] != 400):
        raise ValueError("M8 task aggregation differs from validated benchmark denominators")
    successful = sum((Decimal(r["actual_usd"]) for r in evidence["observations"]), Decimal("0"))
    costs = [attempt_cost(journal, start) for start in journal.started.values()]
    truncated = sum((c.quantize(Decimal("0.000000001"), rounding=ROUND_DOWN) for c in costs), Decimal("0"))
    packages = {}
    for name in ("role-prompting-evals", "numpy", "scipy", "pandas", "matplotlib", "nbformat", "nbclient", "ipykernel"):
        try:
            packages[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            packages[name] = None
    code = Path(__file__).parent
    return {"schema_version": 1, "analysis_version": ANALYSIS_VERSION, "kind": "benchmark",
            "generation_run_id": generation_run_id, "evaluation_run_id": evaluation_run_id,
            "complete": True, **summary,
            "bootstrap_95": stratified_bootstrap(summary["task_scores"], categories),
            "exploratory_t_test": task_t_test(summary["task_scores"]),
            "audit_judgments": 80, "audit_consistency": previous["audit_consistency"],
            "task_categories": categories,
            "base_observations": [r.model_dump() for r in sorted(rows, key=lambda r: (r.task_id, r.generator, r.judge))],
            "operations": operational_summary(evidence["observations"]),
            "costs": {"m7_total_usd": evidence["stage_costs"]["measured_usd"],
                      "accepted_responses_usd": str(successful),
                      "failed_or_cancelled_attempts_usd": str(Decimal(evidence["stage_costs"]["measured_usd"]) - successful),
                      "project_total_usd": evidence["project_costs"]["accounted_usd"],
                      "project_known_charges_truncated_per_request_usd": str(truncated),
                      "project_prior_spend_usd": evidence["project_costs"]["prior_spend_usd"],
                      "note": "Per-request nine-decimal truncation is the observed key-usage precision view; known response charges remain unchanged."},
            "failures": evidence["failures"], "examples": select_examples(pairs, base, audits),
            "provenance": {"protocol_version": "1.0", "analysis_settings": ANALYSIS_SETTINGS,
                           "source_identity": source.identity, "evaluation_identity": evaluation.identity,
                           "dataset_sha256": source.dataset_sha256, "judge_prompt_sha256": evaluation.prompt_sha256,
                           "ledger_sha256": file_digest(root / "attempts.jsonl"),
                           "project_baseline_sha256": file_digest(root / "project.json"),
                           "freeze_sha256": file_digest(freeze_path), "inventory": inventory,
                           "analysis_source_sha256": {name: file_digest(code / name) for name in
                                                      ("statistics.py", "benchmark_analysis.py", "analysis_exports.py")},
                           "python": platform.python_version(), "packages": packages},
            "limitations": LIMITATIONS, "inference_calls": 0}
