"""M6 uses the actual six-model panel through offline SDK/DeepEval fixtures."""

from decimal import Decimal
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from types import SimpleNamespace

import httpx
from openai import OpenAI
import pytest
import yaml

from role_prompting_evals.budget import BudgetBlocked
from role_prompting_evals.cli import main
from role_prompting_evals.data import canonical, digest, file_digest, load_config, load_tasks, strict_json
from role_prompting_evals.evaluation import build_evaluation, execute_evaluation, load_judges
from role_prompting_evals.evaluation_schemas import EvaluationConfig
from role_prompting_evals.generation import execute, make_manifest, reconcile
from role_prompting_evals.pilot import ANALYSIS_SETTINGS, pilot_plan, pilot_report
from role_prompting_evals.planning import build_schedule
from role_prompting_evals.schemas import ExperimentConfig
from role_prompting_evals.storage import Journal, evaluation_context, manifest_identity


ROOT = Path(__file__).resolve().parents[1]
PROVIDERS = {
    "openai/gpt-6-luna": "OpenAI", "anthropic/claude-haiku-5.5": "Anthropic",
    "google/gemini-4-neon": "Google", "qwen/qwen4-35b-a3b": "Alibaba",
    "anthropic/claude-sonnet-5.5": "Anthropic", "deepseek/deepseek-v4.1-flash-1017": "DeepInfra",
}


def completion(body, text, cost="0.001", reason="stop", **extra):
    usage = {"prompt_tokens": 200, "completion_tokens": 30, "total_tokens": 230,
             "completion_tokens_details": {"reasoning_tokens": 8},
             "prompt_tokens_details": {"cached_tokens": 0}}
    if cost is not None:
        usage["cost"] = float(cost)
    return {"id": "fixture-" + digest(body)[:12], "object": "chat.completion", "created": 1,
            "model": body["model"], "provider": PROVIDERS[body["model"]],
            "choices": [{"index": 0, "finish_reason": reason,
                         "message": {"role": "assistant", "content": text}}], "usage": usage, **extra}


@pytest.fixture
def pilot(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "offline-m6-key")
    original = tmp_path / "original"
    configs = original / "configs"
    configs.mkdir(parents=True)
    current_generation = load_config(ROOT / "configs/generation.pilot.yaml")
    current_judges = load_judges(ROOT / "configs/judges.pilot.yaml")
    catalog_paths = {(ROOT / "configs" / m.endpoint_snapshot).parent
                     for m in current_generation.models + current_judges.models}
    for path in catalog_paths:
        shutil.copytree(path, configs / "catalog" / path.name)
    dataset, benchmark = original / "pilot.jsonl", original / "benchmark.jsonl"
    shutil.copyfile(ROOT / "datasets/pilot.jsonl", dataset)
    shutil.copyfile(ROOT / "datasets/benchmark.jsonl", benchmark)
    shutil.copyfile(ROOT / "prompts/pairwise_judge.txt", configs / "pairwise_judge.txt")
    generation_path, judges_path = configs / "generation.yaml", configs / "judges.yaml"
    generation_data = load_config(ROOT / "configs/generation.pilot.yaml").model_dump(mode="json")
    generation_data["budget"]["stage_limit_usd"] = "20"
    generation_data["retry_delay_seconds"] = 0.0
    generation_path.write_text(yaml.safe_dump(generation_data))
    judge_data = load_judges(ROOT / "configs/judges.pilot.yaml").model_dump(mode="json")
    judge_data["budget"]["stage_limit_usd"] = "20"
    judge_data["retry_delay_seconds"] = 0.0
    judge_data["prompt_path"] = "pairwise_judge.txt"
    judges_path.write_text(yaml.safe_dump(judge_data))
    generation, judges = load_config(generation_path), load_judges(judges_path)
    root = tmp_path / "results"
    schedule = build_schedule(load_tasks(dataset, "pilot"), generation, configs, file_digest(dataset))
    source = make_manifest("pilot-generation", generation, dataset, generation_path, schedule)
    calls, generation_replies, judge_replies, policies = [], [], [], []
    state = SimpleNamespace(evaluation=None)

    def respond(request):
        body = json.loads(request.content)
        calls.append(body)
        assert body["provider"]["allow_fallbacks"] is False
        assert body["provider"]["require_parameters"] is True
        assert len(body["provider"]["only"]) == 1 and "temperature" not in body
        is_judge = "response_format" in body
        replies = judge_replies if is_judge else generation_replies
        if replies:
            response = replies.pop(0)
            if isinstance(response, BaseException):
                raise response
            return response(body)
        if is_judge:
            item = next(r for r in state.evaluation.schedule if r.requested_model == body["model"]
                        and r.body["messages"] == body["messages"])
            target = policies[0](item) if policies else ("role" if item.model_key == "sonnet" else "control")
            winner = "TIE" if target == "tie" else ("A" if item.a_variant == target else "B")
            text = canonical({"winner": winner, "justification": "Fixture reasoning against the supplied rubric."})
            cost = "0.002"
        else:
            text, cost = "Fixture answer for " + digest(body), "0.001"
        return httpx.Response(200, json=completion(body, text, cost), headers={"x-request-id": "m6-fixture"})

    def factory(config, key):
        return OpenAI(api_key=key, base_url="https://openrouter.ai/api/v1", max_retries=0,
                      http_client=httpx.Client(transport=httpx.MockTransport(respond)))

    def generate():
        return execute(root, source, generation, dataset, generation_path, allow_paid=True, client_factory=factory)

    def prepare():
        state.evaluation = build_evaluation(root, source.run_id, "pilot", judges, judges_path, "pilot-judgments")
        return state.evaluation

    def evaluate():
        if state.evaluation is None:
            prepare()
        return execute_evaluation(root, state.evaluation, judges, judges_path, allow_paid=True, client_factory=factory)

    def complete():
        assert generate()["complete"]
        assert evaluate()["complete"]
        return pilot_report(root, state.evaluation.run_id, benchmark)

    return SimpleNamespace(**locals())


def test_default_pilot_plan_is_read_only_with_approved_budget(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    root = tmp_path / "absent"
    assert main(["pilot-plan", "--results-dir", str(root)]) == 0
    report = json.loads(capsys.readouterr().out)
    assert not root.exists() and report["inference_calls"] == 0
    assert report["planned_calls_before_retries"] == 88
    assert report["shared_stage"] == "m6-pilot"
    assert report["generation"]["stage_limit_usd"] == report["judging"]["stage_limit_usd"] == "10"
    assert not report["paid_execution_authorized"] and report["metadata_refresh_required_before_live"]
    assert Decimal(report["combined"]["estimated_pending_usd"]) == Decimal("5.332719313")
    assert Decimal(report["proposed_stage_limit_usd"]) == 10
    assert report["proposal_fits_project_with_headroom"]
    assert report["all_attempt_reservations_fit_project"]  # This isolated root has no historical spending.


def test_complete_actual_panel_report_counts_agreement_usage_cost_and_resume(pilot):
    p = pilot
    report = p.complete()
    assert report["ready_for_owner_review"] and len(p.calls) == 88
    assert report["complete"] and report["accounting_complete"] and report["metadata_complete"]
    assert report["cohort_cost_usd"] == "0.136"
    assert report["stage_costs"]["measured_usd"] == "0.136"
    assert report["analysis"]["task_clusters"] == 5
    assert report["analysis"]["pairs"] == 20 and report["analysis"]["base_judgments"] == 40
    assert report["analysis"]["audit_judgments"] == 8 and report["analysis"]["primary_preference"] == 0.5
    assert report["inter_judge_agreement"] == {"pairs": 20, "agreeing_pairs": 0, "fraction": 0.0,
                                                "labels": "decoded role/control/tie; agreement is not validity"}
    assert all(v["fraction"] == 1 for v in report["analysis"]["audit_consistency"].values())
    assert len(report["observations"]) == 88 and len(report["decoded_base_verdicts"]) == 40
    assert {r["returned_provider"] for r in report["observations"]} == set(PROVIDERS.values())
    assert all(r["returned_endpoint"] is None for r in report["observations"])
    assert report["groups"]["judging/sonnet/base"]["usage"]["prompt_tokens"]["sum"] == 4000
    assert report["groups"]["judging/sonnet/base"]["actual_usd"] == "0.040"
    assert report["freeze_candidate"]["analysis_settings"] == ANALYSIS_SETTINGS
    assert p.generate()["inference_calls"] == p.evaluate()["inference_calls"] == 0
    assert len(p.calls) == 88 and pilot_report(p.root, p.state.evaluation.run_id, p.benchmark) == report


def test_exact_saved_generation_replan_replaces_cold_assumption(pilot):
    p = pilot
    cold = pilot_plan(p.root, p.dataset, p.generation_path, p.judges_path)
    p.generate()
    actual = pilot_plan(p.root, p.dataset, p.generation_path, p.judges_path, p.source.run_id)
    assert len(p.calls) == 40
    assert actual["generation"]["pending_requests"] == 0
    assert actual["judging"]["scheduled_requests"] == 48
    assert Decimal(actual["judging"]["estimated_pending_usd"]) < Decimal(cold["judging"]["estimated_pending_usd"])
    assert actual["judging_estimate_method"].startswith("Exact saved")


def test_prior_spending_is_included_in_cold_budget_feasibility(pilot):
    p = pilot
    for path, config in ((p.generation_path, p.generation), (p.judges_path, p.judges)):
        data = config.model_dump(mode="json")
        data["budget"]["prior_spend_usd"] = "0.04"
        path.write_text(yaml.safe_dump(data))
    report = pilot_plan(p.root, p.dataset, p.generation_path, p.judges_path)
    assert not report["all_attempt_reservations_fit_project"]
    assert report["generation"]["project_costs"]["accounted_usd"] == "0.04"
    assert report["proposed_key_total_limit_usd"] == "11"
    assert not p.root.exists()


def test_complete_cache_reuse_across_run_ids_never_rebills(pilot):
    p = pilot
    original = p.complete()
    alias = make_manifest("pilot-generation-alias", p.generation, p.dataset, p.generation_path, p.schedule)
    assert execute(p.root, alias, p.generation, p.dataset, p.generation_path,
                   allow_paid=True, client_factory=p.factory)["inference_calls"] == 0
    evaluation = build_evaluation(p.root, alias.run_id, "pilot", p.judges, p.judges_path, "pilot-evaluation-alias")
    assert execute_evaluation(p.root, evaluation, p.judges, p.judges_path,
                              allow_paid=True, client_factory=p.factory)["inference_calls"] == 0
    report = pilot_report(p.root, evaluation.run_id, p.benchmark)
    assert report["cohort_cost_usd"] == original["cohort_cost_usd"] == "0.136"
    assert report["project_costs"] == original["project_costs"]
    assert len(p.calls) == 88


def test_judge_token_limit_recovery_requires_fresh_judgments_but_reuses_generations(pilot):
    p = pilot
    p.complete()
    old = p.state.evaluation
    models = [model.model_copy(update={"parameters": model.parameters.model_copy(update={"max_tokens": 16384})})
              for model in p.judges.models]
    config = p.judges.model_copy(update={"models": models})
    path = p.configs / "larger-judges.yaml"
    path.write_text(yaml.safe_dump(config.model_dump(mode="json")))
    manifest = build_evaluation(p.root, p.source.run_id, "pilot", config, path, "larger-judge-limits")
    assert not {r.request_key for r in old.schedule} & {r.request_key for r in manifest.schedule}
    before = {(r.pair_id, r.model_key, r.audit): r for r in old.schedule}
    for item in manifest.schedule:
        original = before[(item.pair_id, item.model_key, item.audit)]
        assert item.body["messages"] == original.body["messages"]
        assert item.a_variant == original.a_variant and item.body["max_tokens"] == 16384
    report = execute_evaluation(p.root, manifest, config, path, allow_paid=True, client_factory=p.factory)
    assert report["inference_calls"] == 48 and report["complete"]
    assert len(p.calls) == 136
    assert sum(body["model"] in PROVIDERS and "response_format" not in body for body in p.calls) == 40
    assert pilot_report(p.root, manifest.run_id, p.benchmark)["ready_for_owner_review"]


def test_lower_judge_reasoning_reuses_only_unchanged_judge_and_counts_all_spend(pilot):
    p = pilot
    p.complete()
    old = p.state.evaluation
    models = [model.model_copy(update={"parameters": model.parameters.model_copy(update={"reasoning_effort": "low"})})
              if model.key == "deepseek" else model for model in p.judges.models]
    config = p.judges.model_copy(update={"models": models})
    path = p.configs / "low-reasoning-judge.yaml"
    path.write_text(yaml.safe_dump(config.model_dump(mode="json")))
    manifest = build_evaluation(p.root, p.source.run_id, "pilot", config, path, "low-judge-reasoning")
    original = {(item.pair_id, item.model_key, item.audit): item for item in old.schedule}
    for item in manifest.schedule:
        prior = original[(item.pair_id, item.model_key, item.audit)]
        assert (item.request_key == prior.request_key) == (item.model_key == "sonnet")
        assert item.body["messages"] == prior.body["messages"]
    result = execute_evaluation(p.root, manifest, config, path, allow_paid=True, client_factory=p.factory)
    assert result["inference_calls"] == 24 and result["cached_before_run"] == 24
    assert len(p.calls) == 112
    assert all(body["reasoning_effort"] == "low" for body in p.calls[-24:])
    report = pilot_report(p.root, manifest.run_id, p.benchmark)
    assert report["ready_for_owner_review"] and report["cohort_cost_usd"] == "0.136"
    assert report["project_costs"]["measured_usd"] == "0.184"


@pytest.mark.parametrize("field,value", [("stage", "separate-stage"), ("budget", None)])
def test_split_stage_or_budget_is_rejected_before_dispatch(pilot, field, value):
    p = pilot
    data = p.judges.model_dump(mode="json")
    if field == "budget":
        data["budget"]["stage_limit_usd"] = "19"
    else:
        data[field] = value
    p.judges_path.write_text(yaml.safe_dump(data))
    with pytest.raises(ValueError, match="share one stage"):
        pilot_plan(p.root, p.dataset, p.generation_path, p.judges_path)
    assert not p.calls and not p.root.exists()


def test_pilot_and_judging_share_spending_guard(pilot):
    p = pilot
    p.generate()
    data = p.judges.model_dump(mode="json")
    data["budget"]["stage_limit_usd"] = "0.04"
    config = EvaluationConfig.model_validate(data)
    path = p.configs / "low-budget.yaml"
    path.write_text(yaml.safe_dump(data))
    manifest = build_evaluation(p.root, p.source.run_id, "pilot", config, path, "blocked-judgments")
    with pytest.raises(BudgetBlocked, match="stage"):
        execute_evaluation(p.root, manifest, config, path, allow_paid=True, client_factory=p.factory)
    assert len(p.calls) == 40


def test_audits_never_enter_preference_and_ties_have_explicit_agreement(pilot):
    p = pilot
    p.policies.append(lambda item: "control" if item.audit else "tie")
    report = p.complete()
    assert report["analysis"]["primary_preference"] == 0.5
    assert report["inter_judge_agreement"]["fraction"] == 1
    assert all(v["consistent"] == 0 for v in report["analysis"]["audit_consistency"].values())
    assert all(v["counts"]["tie"] == 20 for v in report["analysis"]["judges"].values())


def test_invalid_judgment_retry_is_billed_preserved_and_identical(pilot):
    p = pilot
    p.generate()
    p.judge_replies.append(lambda body: httpx.Response(200, json=completion(body, "invalid JSON", "0.0003")))
    report = p.evaluate()
    assert report["inference_calls"] == 49
    saved = pilot_report(p.root, p.state.evaluation.run_id, p.benchmark)
    assert saved["ready_for_owner_review"] and saved["cohort_cost_usd"] == "0.1363"
    assert saved["failures"][0]["status"] == "invalid"
    assert saved["failures"][0]["actual_usd"] == "0.0003"
    assert p.calls[40] == p.calls[41]


@pytest.mark.parametrize("reason,text,status", [("length", "partial", "truncated"), ("content_filter", "", "refused")])
def test_incomplete_judging_reports_failure_without_imputation(pilot, reason, text, status):
    p = pilot
    p.generate()
    p.judge_replies.append(lambda body: httpx.Response(200, json=completion(body, text, reason=reason)))
    assert not p.evaluate()["complete"]
    report = pilot_report(p.root, p.state.evaluation.run_id, p.benchmark)
    assert not report["complete"] and not report["ready_for_owner_review"]
    assert len(report["missing_request_keys"]) == 48
    assert report["analysis"] is None and report["full_run_projection"] is None
    assert report["failures"][0]["status"] == status and len(p.calls) == 41


def test_missing_generation_blocks_pairing_and_judging(pilot):
    p = pilot
    p.generation_replies.append(lambda body: httpx.Response(200, json=completion(body, "partial", reason="length")))
    assert not p.generate()["complete"]
    with pytest.raises(ValueError, match="missing valid generation"):
        p.prepare()
    assert len(p.calls) == 1


def test_interruption_and_resume_skip_completed_requests(pilot):
    p = pilot
    p.generate()
    p.judge_replies.extend([
        lambda body: httpx.Response(200, json=completion(body, canonical({"winner": "TIE", "justification": "same"}), "0.002")),
        KeyboardInterrupt(),
    ])
    with pytest.raises(KeyboardInterrupt):
        p.evaluate()
    journal = Journal(p.root)
    assert len(journal.costs()["pending_attempts"]) == 1
    pending = journal.costs()["pending_attempts"][0]
    with pytest.raises(BudgetBlocked, match="unresolved billing"):
        p.evaluate()
    reconcile(p.root, pending, Decimal("0"), "Offline fixture proves interrupted call has no usable output", True)
    assert p.evaluate()["inference_calls"] == 47
    report = pilot_report(p.root, p.state.evaluation.run_id, p.benchmark)
    assert report["ready_for_owner_review"] and len(p.calls) == 89
    assert sum(a["status"] == "reconciled_no_response" for a in report["failures"]) == 1
    assert not any(a["status"] == "pending" for a in report["attempts"])
    assert all(a["reconciled"] and not a["response_available"] for a in report["failures"])


def test_unknown_final_bill_blocks_projection_until_reconciled(pilot):
    p = pilot
    p.generate()
    p.prepare()
    def last_unknown(body):
        return httpx.Response(200, json=completion(body, canonical({"winner": "TIE", "justification": "equal"}), None))
    # Put a missing-cost response last, so output collection can complete.
    for _ in range(47):
        p.judge_replies.append(lambda body: httpx.Response(200, json=completion(body, canonical({"winner": "TIE", "justification": "equal"}), "0.002")))
    p.judge_replies.append(last_unknown)
    assert p.evaluate()["complete"]
    report = pilot_report(p.root, p.state.evaluation.run_id, p.benchmark)
    assert report["complete"] and not report["accounting_complete"]
    assert not report["ready_for_owner_review"] and report["cohort_cost_usd"] is None
    assert report["full_run_projection"] is None
    unknown = report["project_costs"]["unknown_cost_attempts"][0]
    reconcile(p.root, unknown, Decimal("0.002"), "Mock billing evidence")
    fixed = pilot_report(p.root, p.state.evaluation.run_id, p.benchmark)
    assert fixed["ready_for_owner_review"] and fixed["cohort_cost_usd"] == "0.136"


@pytest.mark.parametrize("missing", ["provider", "prompt_tokens", "completion_tokens", "total_tokens"])
def test_absent_required_metadata_is_explicit_and_blocks_projection(pilot, missing):
    p = pilot
    def response(body):
        raw = completion(body, "fixture answer")
        if missing == "provider":
            raw.pop(missing)
        else:
            raw["usage"].pop(missing)
        return httpx.Response(200, json=raw)
    p.generation_replies.append(response)
    report = p.complete()
    assert report["complete"] and not report["metadata_complete"]
    assert not report["ready_for_owner_review"] and report["full_run_projection"] is None
    assert report["missing_required_metadata"][0]["fields"] == ["returned_provider" if missing == "provider" else missing]


def test_projection_denominators_contingency_and_no_double_counting(pilot):
    p = pilot
    report = p.complete()
    projection = report["full_run_projection"]
    assert (projection["generation_requests"], projection["base_judgments"], projection["audit_judgments"]) == (400, 400, 80)
    assert projection["planned_calls"] == 880
    assert sum(map(Decimal, projection["components_usd"].values())) == Decimal(projection["first_pass_usd"])
    assert Decimal(projection["with_contingency_usd"]) == Decimal(projection["maximum_observed_output_scenario_usd"]) * Decimal("1.25")
    assert Decimal(projection["projected_cumulative_usd"]) == Decimal("0.136") + Decimal(projection["with_contingency_usd"])
    assert projection["benchmark_sha256"] == file_digest(p.benchmark)
    assert projection["fits_project_with_headroom"]
    # More supplied context must affect projected input cost without new API calls.
    records = [strict_json(line) for line in p.benchmark.read_text().splitlines()]
    for record in records:
        record["prompt"] += " Additional supplied context." * 100
    p.benchmark.write_text("\n".join(canonical(r) for r in records) + "\n")
    increased = pilot_report(p.root, p.state.evaluation.run_id, p.benchmark)["full_run_projection"]
    assert Decimal(increased["first_pass_usd"]) > Decimal(projection["first_pass_usd"])
    assert len(p.calls) == 88


def test_missing_benchmark_leaves_projection_pending(pilot):
    p = pilot
    p.complete()
    report = pilot_report(p.root, p.state.evaluation.run_id)
    assert report["complete"] and report["full_run_projection"] is None
    assert not report["ready_for_owner_review"]


def test_projection_preserves_known_charges_when_provider_reports_zero_tokens(pilot):
    p = pilot
    def zero_usage(body):
        text = canonical({"winner": "TIE", "justification": "equal"}) if "response_format" in body else "answer"
        raw = completion(body, text)
        raw["usage"] = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0, "cost": 0.001}
        return httpx.Response(200, json=raw)
    p.generation_replies.extend([zero_usage] * 40)
    p.judge_replies.extend([zero_usage] * 48)
    report = p.complete()
    assert report["cohort_cost_usd"] == "0.088"
    assert Decimal(report["full_run_projection"]["first_pass_usd"]) == Decimal("0.880")


def test_benchmark_cannot_reuse_pilot_prompts(pilot):
    p = pilot
    p.complete()
    records = [strict_json(line) for line in p.benchmark.read_text().splitlines()]
    records[0]["prompt"] = load_tasks(p.dataset, "pilot")[0].prompt
    p.benchmark.write_text("\n".join(canonical(r) for r in records) + "\n")
    with pytest.raises(ValueError, match="must remain separate"):
        pilot_report(p.root, p.state.evaluation.run_id, p.benchmark)


@pytest.mark.parametrize("which", ["generation", "evaluation"])
def test_rehashed_altered_schedule_is_rejected(pilot, which):
    p = pilot
    p.complete()
    manifest = p.source if which == "generation" else p.state.evaluation
    data = manifest.model_dump(mode="python")
    data["schedule"][0]["body"]["messages"][0]["content"] += " Altered instruction."
    schema = type(manifest)
    altered = schema.model_validate(data)
    context = evaluation_context(altered) if which == "evaluation" else None
    altered = altered.model_copy(update={"identity": manifest_identity(altered.dataset_sha256, altered.config_sha256,
        altered.schedule, altered.config, altered.environment, context)})
    (p.root / "runs" / manifest.run_id / "manifest.json").write_text(canonical(altered.model_dump(mode="json")) + "\n")
    with pytest.raises(ValueError, match="differs|different|inconsistent|integrity"):
        pilot_report(p.root, p.state.evaluation.run_id, p.benchmark)


def test_corrupt_response_cost_is_rejected_even_with_rehashed_journal(pilot):
    p = pilot
    p.complete()
    path = p.root / "attempts.jsonl"
    events = [strict_json(line) for line in path.read_text().splitlines()]
    event = next(e for e in events if e["record"]["event"] == "judgment_result")
    event["record"]["actual_usd"] = "0.003"
    event["sha256"] = digest(event["record"])
    path.write_text("\n".join(canonical(e) for e in events) + "\n")
    with pytest.raises(ValueError, match="metadata/cost"):
        pilot_report(p.root, p.state.evaluation.run_id, p.benchmark)


def test_report_survives_relocation_missing_originals_and_blocks_network_and_deepeval(pilot, tmp_path):
    p = pilot
    report = p.complete()
    copied_benchmark = p.root / "runs" / p.source.run_id / "inputs/benchmark.jsonl"
    shutil.copyfile(p.benchmark, copied_benchmark)
    relocated = tmp_path / "relocated"
    shutil.copytree(p.root, relocated)
    shutil.rmtree(p.original)
    saved_benchmark = relocated / copied_benchmark.relative_to(p.root)
    assert pilot_report(relocated, p.state.evaluation.run_id, saved_benchmark) == report
    code = '''
import json, socket, sys
def blocked(*args, **kwargs):
    raise AssertionError("unexpected network")
socket.socket.connect = socket.socket.connect_ex = socket.getaddrinfo = blocked
class NoDeepEval:
    def find_spec(self, fullname, *args):
        if fullname == "deepeval" or fullname.startswith("deepeval."):
            raise AssertionError("unexpected DeepEval import")
sys.meta_path.insert(0, NoDeepEval())
from role_prompting_evals.cli import main
raise SystemExit(main(sys.argv[1:]))
'''
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src")}
    env.pop("OPENROUTER_API_KEY", None)
    result = subprocess.run([sys.executable, "-c", code, "pilot-report", "--results-dir", str(relocated),
                             "--run-id", p.state.evaluation.run_id, "--benchmark", str(saved_benchmark)],
                            cwd=tmp_path, env=env, text=True, capture_output=True, timeout=30)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == report


@pytest.mark.parametrize("command,extra", [("generate", []), ("evaluate", ["--generation-run-id", "source"])])
def test_live_commands_require_stable_ids_before_dispatch(command, extra, capsys):
    assert main([command, "--allow-paid", *extra]) == 2
    assert "stable --run-id" in capsys.readouterr().err


def test_frozen_config_status_is_explicit_and_does_not_change_effective_requests(pilot):
    p = pilot
    frozen = ExperimentConfig.model_validate({**p.generation.model_dump(mode="python"), "status": "frozen"})
    assert frozen.status == "frozen"
    assert build_schedule(load_tasks(p.dataset, "pilot"), frozen, p.configs, file_digest(p.dataset)) == p.schedule


@pytest.mark.parametrize("affected_model", ["claude", "qwen", "gpt", "gemini"])
def test_reasoning_truncation_recovery_changes_only_affected_model_cache_keys(pilot, affected_model):
    p = pilot
    models = [model.model_copy(update={"parameters": model.parameters.model_copy(update={"max_tokens": 16384})})
              if model.key == affected_model else model for model in p.generation.models]
    changed = p.generation.model_copy(update={"models": models})
    schedule = build_schedule(load_tasks(p.dataset, "pilot"), changed, p.configs, file_digest(p.dataset))
    before = {(r.task_id, r.model_key, r.variant): r for r in p.schedule}
    replaced = 0
    for item in schedule:
        old = before[(item.task_id, item.model_key, item.variant)]
        if item.model_key == affected_model:
            assert item.request_key != old.request_key and item.body["max_tokens"] == 16384
            assert {k: v for k, v in item.body.items() if k != "max_tokens"} == {
                k: v for k, v in old.body.items() if k != "max_tokens"}
            replaced += 1
        else:
            assert item == old
    assert replaced == 10 and len(schedule) == 40


@pytest.mark.parametrize("run_id", ["../escape", "", "/tmp/escape"])
def test_pilot_report_rejects_invalid_identifiers(tmp_path, run_id):
    with pytest.raises(ValueError):
        pilot_report(tmp_path, run_id)
