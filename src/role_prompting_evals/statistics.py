"""Frozen M8 statistics on whole task clusters; no API or evaluator imports."""

from collections import Counter, defaultdict
import math
import random
from statistics import mean, variance

from pydantic import BaseModel, ConfigDict
from typing import Literal


LABELS = ("role", "control", "tie")
SCORES = {"role": 1.0, "control": 0.0, "tie": 0.5}
BOOTSTRAP_REPETITIONS = 10000
BOOTSTRAP_SEED = 20261213


class BaseObservation(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    task_id: str
    category: str
    generator: str
    judge: str
    pair_id: str
    label: Literal["role", "control", "tie"]

    @property
    def score(self):
        return SCORES[self.label]


def summarize_base(rows, task_categories, generators, judges):
    """Require the declared complete crossed design before computing summaries."""
    if not task_categories or not generators or len(set(generators)) != len(generators) or len(judges) != 2 or len(set(judges)) != 2:
        raise ValueError("analysis requires tasks, unique generators and exactly two judges")
    expected = {(task, model, judge) for task in task_categories for model in generators for judge in judges}
    indexed, pair_ids, reverse_pairs = {}, {}, {}
    for raw in rows:
        row = raw if isinstance(raw, BaseObservation) else BaseObservation.model_validate(raw)
        key = row.task_id, row.generator, row.judge
        pair = row.task_id, row.generator
        if key not in expected or key in indexed or row.category != task_categories[row.task_id]:
            raise ValueError("duplicate, unexpected or incorrectly grouped base observation")
        if pair in pair_ids and pair_ids[pair] != row.pair_id:
            raise ValueError("judges must assess the same pair")
        if row.pair_id in reverse_pairs and reverse_pairs[row.pair_id] != pair:
            raise ValueError("pair ID reused across task/model groups")
        pair_ids[pair], reverse_pairs[row.pair_id] = row.pair_id, pair
        indexed[key] = row
    if set(indexed) != expected:
        raise ValueError("incomplete base observations; no exclusions or imputation allowed")
    ordered = [indexed[key] for key in sorted(indexed)]
    pair_scores = {pair: mean(indexed[(*pair, judge)].score for judge in judges) for pair in sorted(pair_ids)}
    task_scores = {task: mean(pair_scores[(task, model)] for model in generators) for task in sorted(task_categories)}

    def summary(selected):
        counts = Counter({label: 0 for label in LABELS})
        counts.update(row.label for row in selected)
        return {"task_clusters": len({r.task_id for r in selected}),
                "pairs": len({r.pair_id for r in selected}), "base_denominator": len(selected),
                "counts": dict(counts), "preference": mean(r.score for r in selected)}

    groups = {}
    for dimension in ("generator", "category", "judge"):
        groups[dimension] = {key: summary([r for r in ordered if getattr(r, dimension) == key])
                             for key in sorted({getattr(r, dimension) for r in ordered})}
    groups["category_generator"] = [
        {"category": category, "generator": generator,
         **summary([r for r in ordered if r.category == category and r.generator == generator])}
        for category in sorted(set(task_categories.values())) for generator in sorted(generators)]
    primary = mean(task_scores.values())
    return {"task_clusters": len(task_scores), "pairs": len(pair_scores),
            "base_judgments": len(ordered), "primary_preference": primary,
            "difference_from_0_5": primary - 0.5, "task_scores": task_scores,
            "pooled": summary(ordered), "groups": groups,
            "agreement": agreement([(indexed[(task, model, judges[0])].label,
                                       indexed[(task, model, judges[1])].label)
                                      for task, model in sorted(pair_ids)], judges)}


def linear_quantile(sorted_values, probability):
    if not sorted_values or not 0 <= probability <= 1:
        raise ValueError("quantiles require observations and a probability in [0, 1]")
    index = (len(sorted_values) - 1) * probability
    lo, hi = math.floor(index), math.ceil(index)
    return sorted_values[lo] + (sorted_values[hi] - sorted_values[lo]) * (index - lo)


def stratified_bootstrap(task_scores, task_categories, *, repetitions=BOOTSTRAP_REPETITIONS,
                         seed=BOOTSTRAP_SEED):
    """Sorted categories/tasks, then one randrange per draw, preserve fixed strata."""
    if set(task_scores) != set(task_categories) or not task_scores or type(repetitions) is not int or repetitions < 2:
        raise ValueError("bootstrap requires complete task strata and at least two resamples")
    strata = defaultdict(list)
    for task in sorted(task_scores):
        score = task_scores[task]
        if not math.isfinite(score) or not 0 <= score <= 1:
            raise ValueError("task preferences must be finite and within [0, 1]")
        strata[task_categories[task]].append(score)
    strata = [strata[category] for category in sorted(strata)]
    rng = random.Random(seed)
    samples = sorted(mean(values[rng.randrange(len(values))] for values in strata for _ in values)
                     for _ in range(repetitions))
    return {"confidence_level": 0.95, "lower": linear_quantile(samples, 0.025),
            "upper": linear_quantile(samples, 0.975), "repetitions": repetitions, "seed": seed,
            "rng": "Python random.Random (MT19937)",
            "method": "stratified whole-task percentile bootstrap; linear quantiles",
            "draw_order": "sorted categories, sorted task IDs; randrange with replacement",
            "stratum_sizes": {category: sum(c == category for c in task_categories.values())
                              for category in sorted(set(task_categories.values()))}}


def task_t_test(task_scores):
    values = list(task_scores.values())
    if len(values) < 2 or any(not math.isfinite(x) or not 0 <= x <= 1 for x in values):
        raise ValueError("t-test requires at least two finite task preferences in [0, 1]")
    common = {"method": "exploratory two-sided one-sample t-test", "null_mean": 0.5,
              "alpha": 0.05, "task_clusters": len(values), "degrees_of_freedom": len(values) - 1}
    if variance(values) == 0:
        return {**common, "statistic": None, "p_value": None, "undefined_reason": "zero task-level variance"}
    try:
        from scipy.stats import ttest_1samp
    except ImportError as exc:
        raise ValueError("M8 statistics require the locked analysis dependency group") from exc
    result = ttest_1samp(values, popmean=0.5, alternative="two-sided")
    if not math.isfinite(result.statistic) or not math.isfinite(result.pvalue):
        return {**common, "statistic": None, "p_value": None, "undefined_reason": "nonfinite statistical result"}
    return {**common, "statistic": float(result.statistic), "p_value": float(result.pvalue), "undefined_reason": None}


def agreement(label_pairs, judges):
    if not label_pairs or len(judges) != 2 or any(a not in LABELS or b not in LABELS for a, b in label_pairs):
        raise ValueError("agreement requires decoded label pairs for two judges")
    n = len(label_pairs)
    contingency = {a: {b: 0 for b in LABELS} for a in LABELS}
    for a, b in label_pairs:
        contingency[a][b] += 1
    matched = sum(contingency[a][a] for a in LABELS)
    left, right = Counter(a for a, _ in label_pairs), Counter(b for _, b in label_pairs)
    expected_numerator = sum(left[a] * right[a] for a in LABELS)
    denominator = n * n - expected_numerator
    return {"pairs": n, "matched": matched, "exact_agreement": matched / n,
            "judges": list(judges), "contingency": contingency,
            "chance_agreement": expected_numerator / (n * n),
            "cohens_kappa": (matched * n - expected_numerator) / denominator if denominator else None,
            "undefined_reason": None if denominator else "chance agreement is one; kappa denominator is zero"}
