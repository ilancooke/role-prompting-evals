"""Reviewable M8 tables and matplotlib figures derived only from saved results."""

import csv
import json
from pathlib import Path

from .data import file_digest
from .statistics import LABELS


def safe_output_directory(root, output):
    root, output = Path(root).resolve(), Path(output).resolve()
    protected = [root, root / "runs", root / "frozen"]
    if output == root or any(output.is_relative_to(p) for p in protected[1:]):
        raise ValueError("analysis exports cannot overwrite raw results or frozen artifacts")
    if (root / "inventory.json").exists() and output.is_relative_to(root):
        raise ValueError("analysis exports must be outside the immutable snapshot")
    # Also reject a snapshot elsewhere in the same project, including symlinks.
    if any((p / "inventory.json").exists() and (p / "attempts.jsonl").exists()
           for p in (output, *output.parents)):
        raise ValueError("analysis exports cannot be written inside a frozen snapshot")
    for parent in (output, *output.parents):
        if (parent / "manifest.json").is_file():
            raise ValueError("analysis exports cannot be written inside a saved raw run")
        if (parent / "project.json").is_file() and (parent / "attempts.jsonl").is_file():
            if output == parent or any(output.is_relative_to(parent / name) for name in ("runs", "frozen")):
                raise ValueError("analysis exports cannot overwrite another project's raw artifacts")
    return output


def write_csv(path, rows):
    if not rows:
        raise ValueError("cannot export an empty table")
    fields = list(dict.fromkeys(key for row in rows for key in row))
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def flatten(row):
    return {f"{key}_{subkey}" if isinstance(value, dict) else key: subvalue
            for key, value in row.items()
            for subkey, subvalue in (value.items() if isinstance(value, dict) else [(None, value)])}


def render_figures(report, output):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError as exc:
        raise ValueError("figure exports require the locked analysis dependency group") from exc
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                         "figure.dpi": 140, "savefig.dpi": 160})
    paths = []

    def save(fig, name):
        fig.tight_layout()
        path = output / name
        fig.savefig(path, metadata={"Software": "role-prompting-evals M8"})
        plt.close(fig)
        paths.append(path)

    fig, ax = plt.subplots(figsize=(7, 2.5))
    point, ci = report["primary_preference"], report["bootstrap_95"]
    ax.errorbar(point, 0, xerr=[[point - ci["lower"]], [ci["upper"] - point]], fmt="o", capsize=6, color="#176B87")
    ax.axvline(0.5, color="#777777", linestyle="--")
    ax.set(xlim=(0, 1), yticks=[], xlabel="Tie-adjusted role preference (0.5 = no average preference)",
           title=f"Overall: {point:.3f}, 95% task bootstrap [{ci['lower']:.3f}, {ci['upper']:.3f}]\n50 task clusters; 400 base verdicts; audits excluded")
    save(fig, "preference_overall.png")

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.8))
    for dimension, ax in zip(("generator", "category"), axes):
        groups = report["groups"][dimension]
        ax.scatter([v["preference"] for v in groups.values()], range(len(groups)), color="#176B87")
        ax.axvline(0.5, color="#777777", linestyle="--")
        ax.set(yticks=range(len(groups)), yticklabels=list(groups), xlim=(0, 1),
               xlabel="Role preference", title=f"Descriptive {dimension} results")
    fig.suptitle("Fixed-panel subgroup summaries; no subgroup significance tests", fontsize=11)
    save(fig, "preference_breakdowns.png")

    fig, ax = plt.subplots(figsize=(8, 4))
    groups = {**report["groups"]["judge"], "pooled": report["pooled"]}
    left = [0.0] * len(groups)
    for label, color in zip(LABELS, ("#176B87", "#C45C44", "#C9D2D9")):
        values = [g["counts"][label] / g["base_denominator"] for g in groups.values()]
        ax.barh(list(groups), values, left=left, label=label, color=color)
        left = [a + b for a, b in zip(left, values)]
    ax.set(xlim=(0, 1), xlabel="Fraction of base judgments", title="Separate judge verdicts and pooled distribution")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.16), ncol=3)
    save(fig, "verdict_distributions.png")

    fig, axes = plt.subplots(1, 3, figsize=(12, 3.8))
    for ax, (name, data) in zip(axes, [("Inter-judge base", report["agreement"]["contingency"])] +
                             [(f"Audit: {judge}", audit) for judge, audit in report["audit_consistency"].items()]):
        matrix = [[data[a][b] if name == "Inter-judge base" else data["transitions"].get(f"{a}->{b}", 0)
                   for b in LABELS] for a in LABELS]
        ax.imshow(matrix, cmap="Blues")
        for i in range(3):
            for j in range(3):
                ax.text(j, i, str(matrix[i][j]), ha="center", va="center", color="#E15759")
        ax.set(xticks=range(3), xticklabels=LABELS, yticks=range(3), yticklabels=LABELS, title=name,
               xlabel="Second judge / reversed label", ylabel="First judge / base label")
    save(fig, "agreement_and_audits.png")

    fig, axes = plt.subplots(1, 3, figsize=(12, 4.5))
    rows = [r for r in report["operations"]["groups"] if r["phase"] == "generation"]
    models = sorted({r["model"] for r in rows})
    for ax, metric, title in zip(axes, ("visible_characters", "latency_seconds", "cost_usd"),
                               ("Mean visible characters", "Mean latency, orchestration included (s)", "Mean successful response cost (USD)")):
        for offset, condition, color in ((-0.18, "control", "#8899A6"), (0.18, "role", "#176B87")):
            selected = [next(r for r in rows if r["model"] == m and r["condition"] == condition) for m in models]
            values = [float(r[metric]) / r["responses"] if metric == "cost_usd" else r[metric]["mean"] for r in selected]
            ax.barh([i + offset for i in range(len(models))], values, height=0.34, label=condition, color=color)
        ax.set(yticks=range(len(models)), yticklabels=models, title=title)
    axes[0].legend()
    save(fig, "generation_operations.png")
    return paths


def export_analysis(report, root, output):
    output = safe_output_directory(root, output)
    output.mkdir(parents=True, exist_ok=True)
    (output / "analysis.json").write_text(json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False) + "\n")
    write_csv(output / "base_observations.csv", report["base_observations"])
    write_csv(output / "task_scores.csv", [{"task_id": task, "category": report["task_categories"][task], "score": score}
                                          for task, score in report["task_scores"].items()])
    preferences = [{"group": "overall", "value": "overall", **report["pooled"]}]
    for group in ("judge", "generator", "category"):
        preferences.extend({"group": group, "value": value, **summary} for value, summary in report["groups"][group].items())
    preferences.extend({"group": "category_generator", "value": r["category"] + "/" + r["generator"], **r}
                       for r in report["groups"]["category_generator"])
    write_csv(output / "preferences.csv", [{**{k: v for k, v in r.items() if k != "counts"}, **r["counts"]} for r in preferences])
    write_csv(output / "agreement.csv", [{"judge_1_label": a, "judge_2_label": b, "pairs": n}
                                        for a, row in report["agreement"]["contingency"].items() for b, n in row.items()])
    write_csv(output / "audits.csv", [{"judge": judge, "base_label": a, "reversed_label": b,
                                      "count": audit["transitions"].get(f"{a}->{b}", 0), "audit_pairs": audit["pairs"]}
                                     for judge, audit in report["audit_consistency"].items() for a in LABELS for b in LABELS])
    write_csv(output / "operations.csv", [flatten(r) for r in report["operations"]["groups"]])
    write_csv(output / "paired_differences.csv", report["operations"]["paired_differences"])
    write_csv(output / "paired_summary.csv", [flatten(r) for r in report["operations"]["paired_summary"]])
    figures = render_figures(report, output)
    names = ("analysis.json", "base_observations.csv", "task_scores.csv", "preferences.csv",
             "agreement.csv", "audits.csv", "operations.csv", "paired_differences.csv", "paired_summary.csv")
    paths = sorted([output / name for name in names] + figures)
    artifact = {"analysis_version": report["analysis_version"], "input_ledger_sha256": report["provenance"]["ledger_sha256"],
                "files": {p.name: file_digest(p) for p in paths}}
    (output / "artifacts.json").write_text(json.dumps(artifact, indent=2) + "\n")
    return artifact
