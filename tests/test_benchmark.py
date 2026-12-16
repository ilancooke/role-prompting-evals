"""M7 acceptance uses isolated synthetic ledgers and real SDK/DeepEval mocks."""

from decimal import Decimal
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
from types import SimpleNamespace

import httpx
from openai import OpenAI
import pytest
import yaml

from role_prompting_evals.benchmark import (approved_execution, benchmark_plan, benchmark_report,
                                          freeze_benchmark, frozen_configs, judging_projection,
                                          validate_attempt)
from role_prompting_evals.cli import main
from role_prompting_evals.data import canonical, digest, file_digest, load_config, load_tasks
from role_prompting_evals.evaluation import build_evaluation, execute_evaluation, load_judges
from role_prompting_evals.generation import execute, make_manifest, reconcile
from role_prompting_evals.planning import build_schedule
from role_prompting_evals.storage import Journal, evaluation_context, manifest_identity, project_prior


ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def bench(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "offline-m7-key")
    original = tmp_path / "original"
    configs = original / "configs"
    configs.mkdir(parents=True)
    generation_path, judge_path = configs / "generation.yaml", configs / "judges.yaml"
    for kind, target in (("generation", generation_path), ("judges", judge_path)):
        data = yaml.safe_load((ROOT / f"configs/{kind}.benchmark.frozen.yaml").read_text())
        data["budget"]["stage_limit_usd"] = "17"
        target.write_text(yaml.safe_dump(data))
    generation, judges = load_config(generation_path), load_judges(judge_path)
    for path in {(ROOT / "configs" / m.endpoint_snapshot).parent for m in generation.models + judges.models}:
        shutil.copytree(path, configs / "catalog" / path.name)
    (original / "prompts").mkdir()
    shutil.copyfile(ROOT / "prompts/pairwise_judge.txt", original / "prompts/pairwise_judge.txt")
    dataset = original / "benchmark.jsonl"
    shutil.copyfile(ROOT / "datasets/benchmark.jsonl", dataset)
    freeze_path = original / "freeze.json"
    shutil.copyfile(ROOT / "reports/m6_freeze.approved.json", freeze_path)
    root = tmp_path / "results"
    schedule = build_schedule(load_tasks(dataset, "benchmark"), generation, configs, file_digest(dataset))
    source = make_manifest("benchmark-generation", generation, dataset, generation_path, schedule)
    state = SimpleNamespace(evaluation=None, stop_after=None, replies=[], calls=[])
    by_request = {digest(r.body): r for r in schedule}

    def respond(request):
        if state.stop_after is not None and len(state.calls) >= state.stop_after:
            raise KeyboardInterrupt()
        body = json.loads(request.content)
        # Flattening extra_body is the real SDK serialization behavior.
        key_body = {k: v for k, v in body.items() if k != "provider"}
        key_body["extra_body"] = {"provider": body["provider"]}
        item = by_request[digest(key_body)]
        state.calls.append(body)
        if state.replies:
            return state.replies.pop(0)(body, item)
        if "response_format" in body:
            # Audits favor control; base favors role. Analysis must exclude audits.
            target = "control" if item.audit else "role"
            text = canonical({"winner": "A" if item.a_variant == target else "B",
                              "justification": "Fixture evidence tied to the rubric."})
        else:
            text = "Synthetic benchmark answer " + item.request_key
        return reply(body, item, text)

    def reply(body, item, text="Fixture answer", cost="0.000001", reason="stop", provider=True):
        usage = {"prompt_tokens": 200, "completion_tokens": 30, "total_tokens": 230}
        if cost is not None:
            usage["cost"] = float(cost)
        data = {"id": "fixture-" + digest(body)[:12], "object": "chat.completion", "created": 1,
                "model": body["model"], "choices": [{"index": 0, "finish_reason": reason,
                "message": {"role": "assistant", "content": text}}], "usage": usage}
        if provider:
            data["provider"] = item.expected_provider
        return httpx.Response(200, json=data)

    def factory(config, key):
        return OpenAI(api_key=key, base_url="https://openrouter.ai/api/v1", max_retries=0,
                      http_client=httpx.Client(transport=httpx.MockTransport(respond)))

    def generate():
        return execute(root, source, generation, dataset, generation_path, allow_paid=True,
                       client_factory=factory, sleeper=lambda _: None, result_validator=validate_attempt)

    def prepare():
        state.evaluation = build_evaluation(root, source.run_id, "benchmark", judges, judge_path, "benchmark-evaluation")
        by_request.update({digest(r.body): r for r in state.evaluation.schedule})
        return state.evaluation

    def evaluate():
        if state.evaluation is None:
            prepare()
        return execute_evaluation(root, state.evaluation, judges, judge_path, allow_paid=True,
                                  client_factory=factory, sleeper=lambda _: None, result_validator=validate_attempt)

    def complete():
        assert generate()["complete"]
        assert evaluate()["complete"]
        return benchmark_report(root, source.run_id, state.evaluation.run_id)

    return SimpleNamespace(**locals())


def test_full_880_request_cohort_reports_freezes_and_resumes_without_calls(bench):
    b = bench
    report = b.complete()
    assert report["ready_for_owner_review"] and len(b.state.calls) == 880
    assert report["completed_counts"] == {"generation": 400, "base": 400, "audit": 80}
    assert report["stage_costs"]["measured_usd"] == "0.000880"
    assert report["offline_validation"]["task_clusters"] == 50
    assert report["offline_validation"]["pairs"] == 200
    assert all(v["pairs"] == 40 and v["consistent"] == 0 for v in report["offline_validation"]["audit_consistency"].values())
    assert b.generate()["inference_calls"] == b.evaluate()["inference_calls"] == 0
    inventory = freeze_benchmark(b.root, b.source.run_id, b.state.evaluation.run_id)
    assert inventory == freeze_benchmark(b.root, b.source.run_id, b.state.evaluation.run_id)
    snapshot = b.root / "frozen" / b.state.evaluation.run_id
    assert benchmark_report(snapshot, b.source.run_id, b.state.evaluation.run_id) == report
    assert len(b.state.calls) == 880
    (snapshot / "benchmark-report.json").write_text("corrupt")
    with pytest.raises(ValueError, match="inventory"):
        freeze_benchmark(b.root, b.source.run_id, b.state.evaluation.run_id)


def test_plan_is_read_only_and_zero_budget_is_not_authorization(tmp_path, capsys, monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    root = tmp_path / "absent"
    assert main(["benchmark-plan", "--results-dir", str(root)]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["planned_calls_before_retries"] == 880 and report["inference_calls"] == 0
    assert report["generation"]["stage_limit_usd"] == "0" and not root.exists()


@pytest.mark.parametrize("change", ["model", "reasoning", "seed", "timeout", "stage", "budget", "prompt", "dataset"])
def test_frozen_inputs_reject_experimental_or_shared_budget_changes(bench, change):
    b = bench
    gen, judges = b.generation, b.judges
    if change in {"model", "reasoning"}:
        models = list(gen.models)
        models[0] = models[0].model_copy(update={"model_id": "openai/changed"} if change == "model" else
                                             {"parameters": models[0].parameters.model_copy(update={"reasoning_effort": "low"})})
        gen = gen.model_copy(update={"models": models})
    elif change == "seed":
        gen = gen.model_copy(update={"seed": 1})
    elif change == "timeout":
        gen = gen.model_copy(update={"timeout_seconds": 30.0})
    elif change == "stage":
        gen = gen.model_copy(update={"stage": "m6-pilot"})
    elif change == "budget":
        judges = judges.model_copy(update={"budget": judges.budget.model_copy(update={"stage_limit_usd": Decimal("18")})})
    elif change == "prompt":
        (b.original / "prompts/pairwise_judge.txt").write_text("Changed instructions")
    else:
        b.dataset.write_text(b.dataset.read_text() + "\n")
    with pytest.raises(ValueError):
        frozen_configs(gen, judges, b.dataset, b.generation_path, b.judge_path, b.freeze_path)


def test_partial_generation_and_unresolved_billing_block_completion(bench):
    b = bench
    b.state.replies.append(lambda body, item: b.reply(body, item, cost=None))
    with pytest.raises(ValueError, match="unresolved billing"):
        b.generate()
    report = benchmark_report(b.root, b.source.run_id, "benchmark-evaluation")
    assert not report["complete"] and not report["accounting_complete"]
    assert report["completed_counts"]["generation"] == 1
    assert report["judgments_not_yet_scheduled"] == 480
    with pytest.raises(ValueError, match="cannot freeze"):
        freeze_benchmark(b.root, b.source.run_id, "benchmark-evaluation")
    start = next(iter(Journal(b.root).started.values()))
    reconcile(b.root, start.attempt_id, Decimal("0.000001"), "Fixture billing evidence")
    assert b.generate()["complete"] and len(b.state.calls) == 400


def test_required_provider_metadata_pauses_before_next_dispatch(bench):
    b = bench
    b.state.replies.append(lambda body, item: b.reply(body, item, provider=False))
    with pytest.raises(ValueError, match="missing required metadata"):
        b.generate()
    report = benchmark_report(b.root, b.source.run_id, "benchmark-evaluation")
    assert len(b.state.calls) == 1 and not report["metadata_complete"]


def test_interruption_requires_reconciliation_and_resume_keeps_successes(bench):
    b = bench
    b.state.stop_after = 2
    with pytest.raises(KeyboardInterrupt):
        b.generate()
    journal = Journal(b.root)
    pending = [s for s in journal.started.values() if s.attempt_id not in journal.results]
    assert len(pending) == 1
    with pytest.raises(ValueError, match="unresolved billing"):
        b.generate()
    reconcile(b.root, pending[0].attempt_id, Decimal("0"), "Fixture confirmed undispatched", True)
    b.state.stop_after = None
    assert b.generate()["complete"] and len(b.state.calls) == 400


def test_report_rejects_missing_audit_and_rehashed_schedule_corruption(bench):
    b = bench
    b.generate(); b.prepare()
    b.state.replies.append(lambda body, item: b.reply(body, item, reason="length"))
    assert not b.evaluate()["complete"]
    report = benchmark_report(b.root, b.source.run_id, b.state.evaluation.run_id)
    assert not report["ready_for_owner_review"] and report["failures"][0]["status"] == "truncated"
    path = b.root / "runs" / b.state.evaluation.run_id / "manifest.json"
    altered = b.state.evaluation.model_copy(update={"schedule": b.state.evaluation.schedule[:-1]})
    identity = manifest_identity(altered.dataset_sha256, altered.config_sha256, altered.schedule,
                                 altered.config, altered.environment, evaluation_context(altered))
    path.write_text(canonical(altered.model_copy(update={"identity": identity}).model_dump(mode="json")))
    with pytest.raises(ValueError):
        benchmark_report(b.root, b.source.run_id, b.state.evaluation.run_id)


def test_relocated_report_needs_no_original_inputs_or_deepeval(bench, tmp_path, monkeypatch):
    b = bench
    expected = b.complete()
    relocated = tmp_path / "relocated"
    shutil.copytree(b.root, relocated)
    shutil.rmtree(b.original)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    import builtins
    original_import = builtins.__import__
    def guarded(name, *args, **kwargs):
        if name == "deepeval" or name.startswith("deepeval."):
            raise AssertionError("offline reporting must not import DeepEval")
        return original_import(name, *args, **kwargs)
    monkeypatch.setattr(builtins, "__import__", guarded)
    assert benchmark_report(relocated, b.source.run_id, b.state.evaluation.run_id) == expected


def test_authorization_and_ledger_prefix_are_mandatory(bench):
    b = bench
    b.generate()
    approval = {"status": "owner_approved", "execution_authorized": True,
                "freeze_sha256": file_digest(b.freeze_path), "shared_stage": "m7-benchmark",
                "stage_limit_usd": "17", "project_limit_usd": "25", "headroom_usd": "1",
                "ledger_prefix_bytes": 1, "ledger_prefix_sha256": "0" * 64,
                "scope": {"tasks": 50, "generation_responses": 400, "pairs": 200,
                          "base_judgments": 400, "audit_pairs": 40, "audit_judgments": 80,
                          "planned_calls_before_retries": 880}}
    path = b.original / "approval.json"
    path.write_text(canonical(approval))
    with pytest.raises(ValueError, match="ledger prefix"):
        approved_execution(b.root, b.generation, b.judges, b.dataset, b.generation_path,
                           b.judge_path, b.freeze_path, path)
    approval["execution_authorized"] = False
    path.write_text(canonical(approval))
    with pytest.raises(ValueError, match="explicit approval"):
        approved_execution(b.root, b.generation, b.judges, b.dataset, b.generation_path,
                           b.judge_path, b.freeze_path, path)


def test_projection_counts_exact_480_inputs_and_honors_remaining_shared_budget(bench):
    b = bench
    # Produce separate synthetic pilot observations through the same real runners.
    pilot_dataset = b.original / "pilot.jsonl"
    shutil.copyfile(ROOT / "datasets/pilot.jsonl", pilot_dataset)
    schedule = build_schedule(load_tasks(pilot_dataset, "pilot"), b.generation, b.configs, file_digest(pilot_dataset))
    source = make_manifest("pilot-generation", b.generation, pilot_dataset, b.generation_path, schedule)
    b.by_request.update({digest(r.body): r for r in schedule})
    execute(b.root, source, b.generation, pilot_dataset, b.generation_path, allow_paid=True, client_factory=b.factory)
    pilot = build_evaluation(b.root, source.run_id, "pilot", b.judges, b.judge_path, "pilot-evaluation")
    b.by_request.update({digest(r.body): r for r in pilot.schedule})
    execute_evaluation(b.root, pilot, b.judges, b.judge_path, allow_paid=True, client_factory=b.factory)
    b.generate(); b.prepare()
    forecast = judging_projection(b.root, b.state.evaluation, pilot.run_id)
    assert forecast["remaining_judgments"] == 480 and forecast["fits_authorized_remaining_allowance"]
    assert Decimal(forecast["measured_estimate_with_25pct_contingency_usd"]) >= Decimal(forecast["measured_output_estimate_usd"])
    config = dict(b.state.evaluation.config)
    config["budget"] = {**config["budget"], "stage_limit_usd": "0.000001"}
    assert not judging_projection(b.root, b.state.evaluation.model_copy(update={"config": config}), pilot.run_id)["fits_authorized_remaining_allowance"]


def test_live_wrapper_requires_paid_opt_in_before_inputs_or_credentials(monkeypatch, capsys):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    spec = importlib.util.spec_from_file_location("benchmark_live", ROOT / "scripts/benchmark_live.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.main(["run", "--phase", "generate", "--run-id", "benchmark-generation"]) == 2
    assert "--allow-paid" in capsys.readouterr().out


def test_m7_dispatch_requires_exact_body_durable_reservation_and_exclusive_marker(bench, monkeypatch):
    b = bench
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    from benchmark_live import pending_dispatch
    from role_prompting_evals.generation import save_inputs
    from role_prompting_evals.schemas import Started
    save_inputs(b.root, b.source, b.dataset, b.generation_path, b.generation)
    project_prior(b.root, Decimal("0"), create=True)
    item = b.source.schedule[0]
    queue = b.original / "queue"
    directory = queue / "request-001"
    directory.mkdir(parents=True)
    (queue / "pending.json").write_text(canonical({"sequence": 1, "directory": str(directory)}))
    body = {k: v for k, v in item.body.items() if k != "extra_body"}
    body.update(item.body["extra_body"])
    (directory / "request.json").write_text(canonical(body))
    with pytest.raises(ValueError, match="durable"):
        pending_dispatch(b.root, queue, b.source.run_id)
    start = Started(attempt_id="fixture-dispatch", run_id=b.source.run_id,
                    stage="m7-benchmark", request_key=item.request_key, attempt_number=1,
                    started_at="2026-12-13T00:00:00Z", reservation_usd=item.reservation_usd)
    Journal(b.root).record(start)
    environment = b.root / "runs" / b.source.run_id / "environment"
    environment.mkdir()
    (environment / "authorization.json").write_text(canonical({"execution_authorized": True, "stage_limit_usd": "17"}))
    (directory / "request.json").write_text(canonical({**body, "model": "unapproved/model"}))
    with pytest.raises(ValueError, match="differs"):
        pending_dispatch(b.root, queue, b.source.run_id)
    assert not (directory / "dispatched.json").exists()
    (directory / "request.json").write_text(canonical(body))
    assert pending_dispatch(b.root, queue, b.source.run_id)["attempt_id"] == start.attempt_id
    with pytest.raises(FileExistsError):
        pending_dispatch(b.root, queue, b.source.run_id)


def test_judgment_validator_stops_after_required_metadata_failure(bench):
    b = bench
    b.generate()
    b.prepare()
    verdict = canonical({"winner": "TIE", "justification": "Fixture judgment."})
    b.state.replies.append(lambda body, item: b.reply(body, item, text=verdict, provider=False))
    with pytest.raises(ValueError, match="missing required metadata"):
        b.evaluate()
    assert len(b.state.calls) == 401
    assert not benchmark_report(b.root, b.source.run_id, b.state.evaluation.run_id)["metadata_complete"]


@pytest.mark.parametrize("change", ["config", "schedule", "dataset"])
def test_live_judging_rejects_unapproved_source_before_build_or_dispatch(bench, monkeypatch, change):
    b = bench
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    import benchmark_live
    args = SimpleNamespace(allow_paid=True, run_id="evaluation", generation_run_id=b.source.run_id,
                           results_dir=b.root, generation_config=b.generation_path,
                           judge_config=b.judge_path, dataset=b.dataset, freeze=b.freeze_path,
                           authorization=b.freeze_path, phase="evaluate")
    monkeypatch.setattr(benchmark_live, "approved_execution", lambda *a: None)
    updates = {"config": {**b.source.config, "seed": 1}} if change == "config" else (
        {"schedule": b.source.schedule[:-1]} if change == "schedule" else {"dataset_sha256": "0" * 64})
    monkeypatch.setattr(benchmark_live, "read_manifest", lambda *a: b.source.model_copy(update=updates))
    def forbidden(*a, **k):
        raise AssertionError("Must reject source before scheduling judges")
    monkeypatch.setattr(benchmark_live, "build_evaluation", forbidden)
    with pytest.raises(ValueError, match="approved generation profile"):
        benchmark_live.run(args)
    assert not b.state.calls
