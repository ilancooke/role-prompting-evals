"""M8 known-answer statistics and complete-cohort offline acceptance."""

from copy import deepcopy
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

from role_prompting_evals.analysis_exports import export_analysis, safe_output_directory
from role_prompting_evals.benchmark_analysis import benchmark_analysis, operational_summary, verify_inventory
from role_prompting_evals.cli import main
from role_prompting_evals.data import canonical, file_digest
from role_prompting_evals.statistics import (agreement, linear_quantile, stratified_bootstrap,
                                            summarize_base, task_t_test)
from test_benchmark import bench


@pytest.fixture
def toy():
    outcomes = {("t1", "m1"): ("role", "role"), ("t1", "m2"): ("tie", "tie"),
                ("t2", "m1"): ("control", "control"), ("t2", "m2"): ("role", "control")}
    rows = [{"task_id": task, "category": "c" + task[-1], "generator": model,
             "pair_id": task + model, "judge": judge, "label": label}
            for (task, model), labels in outcomes.items() for judge, label in zip(("j1", "j2"), labels)]
    return rows, {"t1": "c1", "t2": "c2"}, ["m1", "m2"], ["j1", "j2"]


def test_known_crossed_scoring_task_weighting_and_explicit_counts(toy):
    result = summarize_base(*toy)
    assert result["task_scores"] == {"t1": 0.75, "t2": 0.25}
    assert result["primary_preference"] == 0.5
    assert (result["task_clusters"], result["pairs"], result["base_judgments"]) == (2, 4, 8)
    assert result["groups"]["judge"]["j1"]["preference"] == 0.625
    assert result["groups"]["judge"]["j2"]["preference"] == 0.375
    assert result["pooled"]["counts"] == {"role": 3, "control": 3, "tie": 2}
    assert result["groups"]["category"]["c1"]["task_clusters"] == 1


@pytest.mark.parametrize("change", ["empty", "missing", "duplicate", "category", "model", "judge", "pair", "reused_pair", "invalid_label", "extra", "empty_generators"])
def test_base_observations_reject_incomplete_or_invalid_inputs(toy, change):
    rows, categories, models, judges = deepcopy(toy)
    if change == "empty":
        rows = []
    elif change == "missing":
        rows.pop()
    elif change == "duplicate":
        rows.append(rows[0])
    elif change in ("category", "judge"):
        rows[0][change] = "unexpected"
    elif change == "model":
        rows[0]["generator"] = "unexpected"
    elif change == "pair":
        rows[0]["pair_id"] = "unexpected"
    elif change == "reused_pair":
        rows[2]["pair_id"] = rows[3]["pair_id"] = rows[0]["pair_id"]
    elif change == "invalid_label":
        rows[0]["label"] = "TIE"
    elif change == "extra":
        rows[0]["audit"] = True
    else:
        models = []
    with pytest.raises(ValueError):
        summarize_base(rows, categories, models, judges)


def test_bootstrap_preserves_whole_task_strata_and_fixed_defaults():
    scores = {**{f"a{i}": 0.0 for i in range(10)}, **{f"b{i}": 1.0 for i in range(10)}}
    categories = {task: task[0] for task in scores}
    result = stratified_bootstrap(scores, categories)
    assert result["lower"] == result["upper"] == 0.5
    assert result["seed"] == 20261213 and result["repetitions"] == 10000
    assert result["stratum_sizes"] == {"a": 10, "b": 10}
    assert result == stratified_bootstrap(dict(reversed(list(scores.items()))), categories)


def test_bootstrap_nonconstant_seeded_golden_interval():
    # Four task means give a discrete resampling distribution with exact bounds.
    scores = {"a1": 0.0, "a2": 1.0, "b1": 0.25, "b2": 0.75}
    categories = {task: task[0] for task in scores}
    result = stratified_bootstrap(scores, categories)
    assert (result["lower"], result["upper"]) == (0.125, 0.875)
    assert result == stratified_bootstrap(scores, categories)


def test_linear_quantiles_use_interpolation_not_nearest_rank():
    assert linear_quantile([0, 10, 20, 30], 0.025) == pytest.approx(0.75)
    assert linear_quantile([0, 10, 20, 30], 0.975) == pytest.approx(29.25)
    assert linear_quantile([2], 0.5) == 2


@pytest.mark.parametrize("values,categories", [({}, {}), ({"a": 0.5}, {}), ({"a": float("nan")}, {"a": "c"}), ({"a": 2}, {"a": "c"})])
def test_bootstrap_rejects_invalid_task_clusters(values, categories):
    with pytest.raises(ValueError):
        stratified_bootstrap(values, categories)


@pytest.mark.parametrize("values,statistic", [([0.75, 1.0], 3), ([0.0, 0.25], -3)])
def test_t_test_matches_analytic_cauchy_tail_at_one_degree_of_freedom(values, statistic):
    pytest.importorskip("scipy")
    result = task_t_test(dict(enumerate(values)))
    assert result["statistic"] == pytest.approx(statistic)
    assert result["p_value"] == pytest.approx(2 * math.atan(1 / 3) / math.pi)
    assert result["task_clusters"] == 2 and result["degrees_of_freedom"] == 1


@pytest.mark.parametrize("score", [0.0, 0.5, 1.0])
def test_zero_variance_never_fabricates_a_finite_test(score):
    result = task_t_test({"a": score, "b": score})
    assert result["statistic"] is result["p_value"] is None
    assert result["undefined_reason"] == "zero task-level variance"


def test_exact_agreement_and_kappa_match_hand_computed_table():
    result = agreement([("role", "role"), ("control", "tie"), ("tie", "control"), ("tie", "tie")], ["j1", "j2"])
    assert result["exact_agreement"] == 0.5
    assert result["chance_agreement"] == 0.375
    assert result["cohens_kappa"] == 0.2
    assert sum(sum(row.values()) for row in result["contingency"].values()) == 4


@pytest.mark.parametrize("label", ["role", "control", "tie"])
def test_undefined_kappa_is_null_with_reason(label):
    result = agreement([(label, label)] * 3, ["j1", "j2"])
    assert result["exact_agreement"] == 1
    assert result["cohens_kappa"] is None and result["undefined_reason"]


@pytest.mark.parametrize("pairs", [[], [("A", "role")]])
def test_agreement_rejects_missing_or_undecoded_labels(pairs):
    with pytest.raises(ValueError):
        agreement(pairs, ["j1", "j2"])


def test_operational_pair_differences_preserve_direction_and_decimal_money():
    rows = [{"phase": "generation", "model": "g", "condition": condition,
             "task_id": "t", "category": "c", "latency_seconds": latency,
             "output_characters": length, "usage": {"completion_tokens": tokens}, "actual_usd": cost}
            for condition, latency, length, tokens, cost in
            [("control", 3, 10, 20, "0.10000000001"), ("role", 5, 25, 30, "0.10000000002")]]
    result = operational_summary(rows)
    pair = result["paired_differences"][0]
    assert pair["visible_characters_difference"] == 15
    assert pair["latency_seconds_difference"] == 2
    assert pair["completion_tokens_difference"] == 10
    from decimal import Decimal
    assert Decimal(pair["cost_usd_difference"]) == Decimal("0.00000000001")


def add_fixture_freeze(b):
    environment = b.root / "runs" / b.source.run_id / "environment"
    environment.mkdir(exist_ok=True)
    shutil.copyfile(b.freeze_path, environment / "m6-freeze.json")


def test_complete_benchmark_statistics_exclude_audits_and_export_offline(bench, tmp_path, monkeypatch):
    pytest.importorskip("matplotlib")
    b = bench
    evidence = b.complete()
    add_fixture_freeze(b)
    before = file_digest(b.root / "attempts.jsonl")
    calls = len(b.state.calls)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.setitem(sys.modules, "deepeval", None)
    report = benchmark_analysis(b.root, b.source.run_id, b.state.evaluation.run_id, require_inventory=False)
    assert report["primary_preference"] == report["bootstrap_95"]["lower"] == report["bootstrap_95"]["upper"] == 1
    assert report["exploratory_t_test"]["p_value"] is None
    assert report["agreement"]["pairs"] == 200 and report["agreement"]["cohens_kappa"] is None
    assert all(a["pairs"] == 40 and a["consistent"] == 0 for a in report["audit_consistency"].values())
    assert report["pooled"]["counts"] == {"role": 400, "control": 0, "tie": 0}
    assert len(report["base_observations"]) == 400 and len(report["operations"]["paired_differences"]) == 200
    assert report["costs"]["m7_total_usd"] == evidence["stage_costs"]["measured_usd"]
    assert report["costs"]["failed_or_cancelled_attempts_usd"] == "0.000000"
    (tmp_path / "derived").mkdir()
    (tmp_path / "derived" / "unrelated.txt").write_text("Keep outside the artifact inventory")
    artifact = export_analysis(report, b.root, tmp_path / "derived")
    assert "unrelated.txt" not in artifact["files"]
    assert len(artifact["files"]) == 14
    assert file_digest(b.root / "attempts.jsonl") == before and len(b.state.calls) == calls
    relocated = tmp_path / "relocated"
    shutil.copytree(b.root, relocated)
    shutil.rmtree(b.original)
    assert benchmark_analysis(relocated, b.source.run_id, b.state.evaluation.run_id, require_inventory=False) == report


def test_partial_or_missing_freeze_never_produces_statistics(bench):
    b = bench
    b.generate()
    with pytest.raises(ValueError, match="complete"):
        benchmark_analysis(b.root, b.source.run_id, "absent-evaluation", require_inventory=False)
    b.evaluate()
    with pytest.raises(ValueError, match="freeze"):
        benchmark_analysis(b.root, b.source.run_id, b.state.evaluation.run_id, require_inventory=False)
    add_fixture_freeze(b)
    path = b.root / "runs" / b.source.run_id / "environment/m6-freeze.json"
    freeze = json.loads(path.read_text())
    freeze["analysis_settings"]["bootstrap_seed"] = 42
    path.write_text(canonical(freeze))
    with pytest.raises(ValueError, match="analysis specification"):
        benchmark_analysis(b.root, b.source.run_id, b.state.evaluation.run_id, require_inventory=False)


@pytest.mark.parametrize("change", ["missing_audit", "unknown_bill", "raw_response"])
def test_saved_corruption_or_unresolved_results_block_m8(bench, change):
    b = bench
    b.complete()
    add_fixture_freeze(b)
    path = b.root / "attempts.jsonl"
    lines = [json.loads(line) for line in path.read_text().splitlines()]
    audit = next(r for r in b.state.evaluation.schedule if r.audit)
    result = next(e for e in lines if e["record"]["event"] == "judgment_result" and e["record"]["request_key"] == audit.request_key)
    if change == "missing_audit":
        lines.remove(result)
    elif change == "unknown_bill":
        result["record"]["actual_usd"] = None
        from role_prompting_evals.data import digest
        result["sha256"] = digest(result["record"])
    else:
        result["record"]["raw_response"]["model"] = "wrong/model"
    path.write_text("".join(canonical(e) + "\n" for e in lines))
    with pytest.raises(ValueError):
        benchmark_analysis(b.root, b.source.run_id, b.state.evaluation.run_id, require_inventory=False)


def test_inventory_checks_files_and_rejects_path_escape(tmp_path):
    (tmp_path / "data").write_text("original")
    path = tmp_path / "inventory.json"
    path.write_text(canonical({"files": {"data": file_digest(tmp_path / "data")}}))
    assert verify_inventory(tmp_path)["files_verified"] == 1
    (tmp_path / "extra").write_text("unlisted")
    with pytest.raises(ValueError, match="unlisted"):
        verify_inventory(tmp_path)
    path.write_text(canonical({"files": {"../escape": "0" * 64}}))
    with pytest.raises(ValueError, match="integrity"):
        verify_inventory(tmp_path)


@pytest.mark.parametrize("target", ["root", "runs/derived", "frozen/derived", "snapshot", "snapshot/nested"])
def test_exports_cannot_modify_raw_runs_or_snapshots(tmp_path, target):
    root = tmp_path / "root"
    snapshot = tmp_path / "snapshot"
    snapshot.mkdir()
    (snapshot / "inventory.json").write_text("{}")
    (snapshot / "attempts.jsonl").write_text("")
    output = root if target == "root" else (tmp_path / target if target.startswith("snapshot") else root / target)
    with pytest.raises(ValueError):
        safe_output_directory(root, output)


def test_analysis_cli_rejects_incomplete_data_without_creating_exports(tmp_path, capsys):
    output = tmp_path / "derived"
    assert main(["benchmark-analysis", "--results-dir", str(tmp_path / "absent"), "--output-dir", str(output)]) == 2
    assert not output.exists()
    assert "ERROR" in capsys.readouterr().err


def test_exports_protect_a_different_live_ledger_and_symlinked_raw_run(tmp_path):
    live = tmp_path / "live"
    run = live / "runs" / "accepted"
    run.mkdir(parents=True)
    (live / "project.json").write_text("{}")
    (live / "attempts.jsonl").write_text("")
    (run / "manifest.json").write_text("{}")
    link = tmp_path / "linked"
    link.symlink_to(run, target_is_directory=True)
    for output in (run, live / "runs", link / "derived"):
        with pytest.raises(ValueError):
            safe_output_directory(tmp_path / "another-snapshot", output)
    assert safe_output_directory(live, live / "analysis") == (live / "analysis").resolve()


def test_notebook_runner_executes_a_fresh_kernel_without_socket_binding(tmp_path):
    nbformat = pytest.importorskip("nbformat")
    pytest.importorskip("nbclient")
    pytest.importorskip("ipykernel")
    source, target = tmp_path / "input.ipynb", tmp_path / "executed.ipynb"
    notebook = nbformat.v4.new_notebook(cells=[nbformat.v4.new_code_cell(
        "import os\nassert 'OPENROUTER_API_KEY' not in os.environ\nprint(6 * 7)")])
    nbformat.write(notebook, source)
    runner = Path(__file__).resolve().parents[1] / "scripts/run_analysis_notebook.py"
    completed = subprocess.run([sys.executable, str(runner), "--notebook", str(source),
                                "--results-dir", str(tmp_path / "absent"),
                                "--output-dir", str(tmp_path / "derived"),
                                "--executed-notebook", str(target)], capture_output=True, text=True, timeout=30)
    assert completed.returncode == 0, completed.stderr
    assert "Traceback" not in completed.stderr and "Exception ignored" not in completed.stderr
    executed = nbformat.read(target, as_version=4)
    assert executed.cells[0].execution_count == 1
    assert executed.cells[0].outputs[0].text == "42\n"


def test_frozen_analysis_requires_inventory(tmp_path):
    with pytest.raises(ValueError, match="inventory.json"):
        benchmark_analysis(tmp_path, "generation", "evaluation")


def test_final_notebook_narrative_tracks_changed_statistics_and_undefined_test():
    from IPython.display import Markdown
    notebook = json.loads((Path(__file__).resolve().parents[1] / "notebooks/final_results.ipynb").read_text())
    source = next("".join(c["source"]) for c in notebook["cells"]
                  if c["cell_type"] == "code" and "The estimated role preference" in "".join(c["source"]))
    outputs = []
    exec(source, {"report": {"primary_preference": 0.7}, "ci": {"lower": 0.6, "upper": 0.8},
                  "test": {"p_value": None}, "display": outputs.append, "Markdown": Markdown})
    text = outputs[0].data
    assert "70.000%" in text and "60.00%–80.00%" in text
    assert "undefined" in text and "excludes 50%" in text
    assert "52.625%" not in text
