"""M4 completeness and task-level arithmetic only; statistical reporting is M8."""

from collections import Counter, defaultdict
from statistics import mean

from .evaluation import decode, load_pairs, select_audits
from .evaluation_schemas import EvaluationConfig, EvaluationManifest, JudgmentResult
from .storage import Journal, read_manifest


def aggregate_scores(rows):
    """Average judges within pair, models within task, then equally weight tasks."""
    pairs = defaultdict(list)
    for task_id, generator, score in rows:
        pairs[(task_id, generator)].append(score)
    tasks = defaultdict(list)
    for (task_id, _), scores in pairs.items():
        tasks[task_id].append(mean(scores))
    task_scores = {key: mean(scores) for key, scores in sorted(tasks.items())}
    if not task_scores:
        raise ValueError("cannot aggregate empty results")
    return task_scores, mean(task_scores.values())


def analyze(root, run_id):
    from pydantic import TypeAdapter
    from .schemas import Identifier
    TypeAdapter(Identifier).validate_python(run_id)
    manifest = read_manifest(root / "runs" / run_id / "manifest.json")
    if not isinstance(manifest, EvaluationManifest):
        raise ValueError("analysis requires an evaluation manifest")
    config = EvaluationConfig.model_validate(manifest.config)
    journal = Journal(root)
    source, tasks, pairs = load_pairs(root, manifest.source_run_id, manifest.kind, journal)
    expected_audits = select_audits(pairs, manifest.kind, config.audit_seed)
    expected_pairs = {p[2]: p for p in pairs}
    judge_keys = {j.key for j in config.models}
    seen, collected, rows = set(), {}, []
    counts = {j: Counter({"role": 0, "control": 0, "tie": 0}) for j in sorted(judge_keys)}
    judge_scores = defaultdict(list)
    for item in manifest.schedule:
        key = item.pair_id, item.model_key, item.audit
        if key in seen or item.pair_id not in expected_pairs or item.model_key not in judge_keys:
            raise ValueError("duplicate or unexpected scheduled judgment")
        seen.add(key)
        task, generator, _, control, role = expected_pairs[item.pair_id]
        if ((item.task_id, item.category, item.generator_key) != (task.test_case_id, task.category, generator)
                or item.control_request_key != control[0].request_key
                or item.role_request_key != role[0].request_key
                or item.control_response_sha256 != control[1].response_sha256
                or item.role_response_sha256 != role[1].response_sha256):
            raise ValueError("judgment source mapping is inconsistent")
        result = journal.success(item.request_key)
        if not isinstance(result, JudgmentResult):
            raise ValueError(f"incomplete evaluation: missing valid judgment {item.request_key}")
        decoded, preference = decode(result.verdict.winner, item.a_variant)
        collected[key] = (item, decoded)
        if not item.audit:
            rows.append((item.task_id, item.generator_key, preference))
            counts[item.model_key][decoded] += 1
            judge_scores[item.model_key].append(preference)
    expected_keys = {(pair_id, judge, False) for pair_id in expected_pairs for judge in judge_keys}
    expected_keys |= {(pair_id, judge, True) for pair_id in expected_audits for judge in judge_keys}
    if seen != expected_keys:
        raise ValueError("evaluation schedule is incomplete or contains unexpected audits")
    consistency = {}
    for judge in sorted(judge_keys):
        transitions = Counter()
        for pair_id in sorted(expected_audits):
            base, label = collected[(pair_id, judge, False)]
            audit, audit_label = collected[(pair_id, judge, True)]
            if base.a_variant == audit.a_variant:
                raise ValueError("audit did not reverse its judge's original mapping")
            transitions[f"{label}->{audit_label}"] += 1
        matched = sum(count for key, count in transitions.items() if len(set(key.split("->"))) == 1)
        consistency[judge] = {"pairs": len(expected_audits), "consistent": matched,
                              "fraction": matched / len(expected_audits), "transitions": dict(transitions)}
    task_scores, preference = aggregate_scores(rows)
    return {
        "kind": manifest.kind, "run_id": run_id, "source_run_id": manifest.source_run_id,
        "complete": True, "task_clusters": len(tasks), "pairs": len(pairs),
        "accounting_complete": not journal.costs()["unknown_cost_attempts"],
        "base_judgments": len(rows), "audit_judgments": len(seen) - len(rows),
        "primary_preference": preference, "difference_from_0_5": preference - 0.5,
        "task_scores": task_scores,
        "judges": {key: {"base_denominator": len(judge_scores[key]), "counts": dict(counts[key]),
                         "preference": mean(judge_scores[key])} for key in sorted(judge_keys)},
        "audit_consistency": consistency, "inference_calls": 0,
        "statistical_reporting": "Deferred to M8; pilot/development outputs are not benchmark findings.",
    }
