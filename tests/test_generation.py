"""M3 contract tests use the real SDK with an in-memory HTTP transport."""

from decimal import Decimal
import json
from pathlib import Path
from types import SimpleNamespace

import httpx
from openai import OpenAI
import pytest
from pydantic import ValidationError
import yaml

from role_prompting_evals.budget import BudgetBlocked, check_budget
from role_prompting_evals.cli import main
from role_prompting_evals.data import canonical, digest, file_digest, load_config, load_tasks, strict_json
from role_prompting_evals.generation import (
    api_client, execute, make_manifest, plan_report, reconcile,
)
from role_prompting_evals.planning import build_schedule, endpoint_metadata, prices, user_prompt
from role_prompting_evals.schemas import BudgetConfig, ExperimentConfig, Parameters, ROLES, Task
from role_prompting_evals.storage import Journal, project_lock, project_prior, read_manifest
from scripts.validate_datasets import ROLES as M2_ROLES


ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "configs/generation.yaml"
DATA = ROOT / "datasets/benchmark.jsonl"


def completion(body, *, text="offline answer", cost=0.001, reason="stop", **extra):
    providers = {"openai/gpt-6-luna": "OpenAI", "anthropic/claude-haiku-5.5": "Anthropic",
                 "google/gemini-4-neon": "Google", "qwen/qwen4-35b-a3b": "Alibaba"}
    usage = {"prompt_tokens": 12, "completion_tokens": 4, "total_tokens": 16,
             "completion_tokens_details": {"reasoning_tokens": 2},
             "prompt_tokens_details": {"cached_tokens": 3}}
    if cost is not None:
        usage["cost"] = cost
    return {"id": "mock-" + digest(body)[:12], "object": "chat.completion", "created": 1,
            "model": body["model"], "provider": providers[body["model"]],
            "choices": [{"index": 0, "finish_reason": reason, "message": {
                "role": "assistant", "content": text}}], "usage": usage, **extra}


@pytest.fixture
def setup_run(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "offline-dummy-secret")
    original = load_config(CONFIG).model_dump(mode="python")
    original["models"] = original["models"][:1]
    original["models"][0]["endpoint_snapshot"] = str(CONFIG.parent / original["models"][0]["endpoint_snapshot"])
    original["budget"]["stage_limit_usd"] = Decimal("5")
    original["retry_delay_seconds"] = 0.0
    config = ExperimentConfig.model_validate(original)
    config_path = tmp_path / "config.yaml"
    config_path.write_text(yaml.safe_dump(config.model_dump(mode="json")))
    tasks = load_tasks(DATA, "benchmark")[:1]
    schedule = build_schedule(tasks, config, config_path.parent, file_digest(DATA))
    root = tmp_path / "results"
    manifest = make_manifest("offline-run", config, DATA, config_path, schedule)
    requests = []
    responses = []
    factories = []

    def respond(request):
        assert str(request.url) == "https://openrouter.ai/api/v1/chat/completions"
        body = json.loads(request.content)
        requests.append(body)
        if responses:
            response = responses.pop(0)
            if isinstance(response, BaseException):
                raise response
            if callable(response):
                return response(body)
            return httpx.Response(response[0], json=response[1])
        return httpx.Response(200, json=completion(body), headers={"x-request-id": "mock-http-id"})

    def factory(conf, key):
        factories.append((conf, key))
        return OpenAI(api_key=key, base_url="https://openrouter.ai/api/v1", max_retries=0,
                      http_client=httpx.Client(transport=httpx.MockTransport(respond)))

    def run(**kwargs):
        return execute(root, manifest, config, DATA, config_path, allow_paid=True,
                       client_factory=factory, **kwargs)

    return SimpleNamespace(**locals())


def test_all_m2_tasks_have_identical_pydantic_contract_and_roles():
    assert ROLES == M2_ROLES
    assert len(load_tasks(DATA, "benchmark")) == 50
    assert len(load_tasks(ROOT / "datasets/pilot.jsonl", "pilot")) == 5


@pytest.mark.parametrize("change", [
    {"prompt": " "}, {"test_case_id": "math_tutoring_001"}, {"role": "different"},
    {"reference_facts": []}, {"verification": [7]}, {"difficulty": None},
    {"difficulty": "expert"}, {"extra": "unexpected"}, {"prompt": ROLES["code_review"]},
])
def test_task_contract_rejects_invalid_fields(change):
    data = load_tasks(DATA, "benchmark")[0].model_dump(exclude_none=True)
    with pytest.raises(ValidationError):
        Task.model_validate(data | change)


def test_task_optional_difficulty_can_be_omitted():
    data = load_tasks(DATA, "benchmark")[0].model_dump(exclude_none=True)
    data.pop("difficulty")
    assert Task.model_validate(data).difficulty is None


@pytest.mark.parametrize("amount", ["NaN", "Infinity", "-1", True, "no", [], float("inf")])
def test_invalid_dollar_amounts(amount):
    with pytest.raises(ValidationError):
        BudgetConfig(project_limit_usd=amount)


@pytest.mark.parametrize("change", [
    {"project_limit_usd": "26"}, {"stage_limit_usd": "26"}, {"reservation_multiplier": 0.5},
])
def test_roadmap_budget_ceiling_and_reservation_validation(change):
    with pytest.raises(ValidationError):
        BudgetConfig.model_validate(change)


def test_unknown_and_unsupported_configuration_fields_fail():
    with pytest.raises(ValidationError):
        Parameters.model_validate({"max_tokens": True})
    with pytest.raises(ValidationError):
        Parameters.model_validate({"max_tokens": 10, "tools": []})
    data = load_config(CONFIG).model_dump(mode="python")
    data["models"].append(data["models"][0])
    with pytest.raises(ValidationError, match="unique"):
        ExperimentConfig.model_validate(data)


def test_duplicate_yaml_fields_fail(tmp_path):
    path = tmp_path / "config.yaml"
    path.write_text("seed: 1\nseed: 2\n")
    with pytest.raises(ValueError, match="duplicate JSON key"):
        load_config(path)


@pytest.mark.parametrize("contents", ['{}\n\n', '{"x":1,"x":2}\n', '{"x":NaN}\n'])
def test_strict_dataset_json_has_line_numbered_errors(tmp_path, contents):
    path = tmp_path / "bad.jsonl"
    path.write_text(contents)
    with pytest.raises(ValueError, match=r"bad.jsonl:1"):
        load_tasks(path, "benchmark")


def test_loader_requires_balance_unique_prompts_and_correct_kind(tmp_path):
    records = [json.loads(line) for line in DATA.read_text().splitlines()]
    path = tmp_path / "bad.jsonl"
    path.write_text("\n".join(map(json.dumps, records[:-1])) + "\n")
    with pytest.raises(ValueError, match="per category"):
        load_tasks(path, "benchmark")
    records[1]["prompt"] = records[0]["prompt"]
    path.write_text("\n".join(map(json.dumps, records)) + "\n")
    with pytest.raises(ValueError, match="duplicate task prompts"):
        load_tasks(path, "benchmark")
    with pytest.raises(ValueError):
        load_tasks(DATA, "pilot")


def test_exact_prompt_parity_and_metadata_exclusion():
    tasks = load_tasks(DATA, "benchmark")
    config = load_config(CONFIG)
    schedule = build_schedule(tasks, config, CONFIG.parent, file_digest(DATA))
    for task in tasks:
        assert user_prompt(task, "control") == task.prompt
        assert user_prompt(task, "role") == task.role + "\n\n" + task.prompt
    for item in schedule:
        body = item.body
        assert set(body) == {"model", "messages", "max_tokens", "reasoning_effort", "extra_body"}
        assert len(body["messages"]) == 1
        assert body["messages"][0]["role"] == "user"
        assert body["extra_body"]["provider"] == {
            "only": [item.endpoint], "allow_fallbacks": False, "require_parameters": True,
        }


def test_400_unique_requests_and_seeded_scheduling():
    tasks, config = load_tasks(DATA, "benchmark"), load_config(CONFIG)
    schedule = build_schedule(tasks, config, CONFIG.parent, file_digest(DATA))
    assert len(schedule) == len({r.request_key for r in schedule}) == 400
    assert schedule == build_schedule(list(reversed(tasks)), config, CONFIG.parent, file_digest(DATA))
    changed = config.model_copy(update={"seed": config.seed + 1})
    other = build_schedule(tasks, changed, CONFIG.parent, file_digest(DATA))
    assert schedule != other
    assert {r.request_key for r in schedule} == {r.request_key for r in other}


def test_cache_changes_for_task_data_versions_endpoint_and_settings(setup_run):
    s = setup_run
    keys = {r.request_key for r in s.schedule}
    for change in ({"role_version": "0.2"}, {"dataset_version": "0.2"}):
        other = build_schedule(s.tasks, s.config.model_copy(update=change), s.config_path.parent, file_digest(DATA))
        assert keys.isdisjoint(r.request_key for r in other)
    other = build_schedule(s.tasks, s.config, s.config_path.parent, "0" * 64)
    assert keys.isdisjoint(r.request_key for r in other)
    model = s.config.models[0]
    for changed in (model.model_copy(update={"endpoint": "openai/fast"}),
                    model.model_copy(update={"parameters": model.parameters.model_copy(update={"max_tokens": 2048})})):
        config = s.config.model_copy(update={"models": [changed]})
        assert keys.isdisjoint(r.request_key for r in build_schedule(s.tasks, config, s.config_path.parent, file_digest(DATA)))


def test_unsupported_parameters_and_catalog_mismatch_fail(setup_run):
    s = setup_run
    model = s.config.models[0]
    unsupported = model.model_copy(update={"parameters": Parameters(max_tokens=4096, temperature=0.0)})
    with pytest.raises(ValueError, match="unsupported parameters"):
        endpoint_metadata(unsupported, s.config_path.parent)
    with pytest.raises(ValueError, match="snapshot model mismatch"):
        endpoint_metadata(model.model_copy(update={"model_id": "other/model"}), s.config_path.parent)
    with pytest.raises(ValueError, match="unavailable or ambiguous"):
        endpoint_metadata(model.model_copy(update={"endpoint": "unselected"}), s.config_path.parent)
    oversized = model.model_copy(update={"parameters": Parameters(max_tokens=9999999)})
    with pytest.raises(ValueError, match="exceeds endpoint limit"):
        endpoint_metadata(oversized, s.config_path.parent)


def test_estimates_include_highest_price_tiers_and_cache_write():
    assert prices({"pricing": {"prompt": "0.1", "completion": "0.2", "input_cache_write": "0.15",
                              "overrides": [{"prompt": "0.3", "completion": "0.5"}]}}) == (Decimal("0.3"), Decimal("0.5"))
    with pytest.raises(ValueError):
        prices({"pricing": {"prompt": "NaN", "completion": "0.1"}})


def test_sdk_endpoint_timeout_and_retry_controls(setup_run):
    client = api_client(setup_run.config, "offline-dummy")
    try:
        assert client.max_retries == 0
        assert str(client.base_url) == "https://openrouter.ai/api/v1/"
        assert client.timeout == 60.0
    finally:
        client.close()


def test_saved_successes_resume_without_dispatch_and_preserve_metadata(setup_run):
    s = setup_run
    report = s.run()
    assert report["complete"] and report["accounting_complete"]
    assert report["inference_calls"] == 2
    second = s.run()
    assert second["inference_calls"] == 0
    assert second["cached_before_run"] == 2
    assert len(s.factories) == 1
    journal = Journal(s.root)
    result = next(iter(journal.results.values()))
    assert result.http_request_id == "mock-http-id"
    assert result.usage["completion_tokens_details"]["reasoning_tokens"] == 2
    assert result.usage["prompt_tokens_details"]["cached_tokens"] == 3
    assert result.returned_provider == "OpenAI"
    assert result.returned_endpoint is None
    assert result.actual_usd == Decimal("0.001")
    assert (s.root / "runs/offline-run/inputs/dataset.jsonl").read_bytes() == DATA.read_bytes()
    assert list((s.root / "runs/offline-run/inputs/catalog").glob("*.json"))
    assert "offline-dummy-secret" not in (s.root / "attempts.jsonl").read_text()


def test_partial_resume_preserves_schedule_and_skips_finished_request(setup_run):
    s = setup_run
    # Simulate termination between independent requests, after a durable first success.
    real_record = Journal.record
    def record_then_interrupt(journal, event):
        real_record(journal, event)
        if event.event == "result":
            raise KeyboardInterrupt
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(Journal, "record", record_then_interrupt)
        with pytest.raises(KeyboardInterrupt):
            s.run()
    assert len(s.requests) == 1
    report = s.run()
    assert report["complete"] and report["inference_calls"] == 1
    assert len(s.requests) == 2
    assert s.requests[0]["messages"] != s.requests[1]["messages"]


def test_resume_rejects_different_manifest_even_with_cached_success(setup_run):
    s = setup_run
    s.run()
    config = s.config.model_copy(update={"seed": s.config.seed + 10})
    manifest = s.manifest.model_copy(update={"identity": "0" * 64})
    with pytest.raises(ValueError, match="different"):
        execute(s.root, manifest, config, DATA, s.config_path, allow_paid=True, client_factory=s.factory)
    assert len(s.requests) == 2


@pytest.mark.parametrize("mutate", ["journal", "raw", "manifest", "partial_line"])
def test_corrupt_records_fail_closed(setup_run, mutate):
    s = setup_run
    s.run()
    path = s.root / "attempts.jsonl"
    if mutate == "partial_line":
        path.write_text(path.read_text() + '{"record":')
    elif mutate == "manifest":
        path = s.root / "runs/offline-run/manifest.json"
        data = json.loads(path.read_text())
        data["schedule"][0]["body"]["messages"][0]["content"] = "tampered"
        path.write_text(json.dumps(data))
    else:
        lines = path.read_text().splitlines()
        data = json.loads(lines[1])
        data["record"]["raw_response"]["model"] = "tampered"
        if mutate == "raw":
            data["sha256"] = digest(data["record"])
        lines[1] = json.dumps(data)
        path.write_text("\n".join(lines) + "\n")
    with pytest.raises(ValueError, match="integrity|incomplete"):
        Journal(s.root)


@pytest.mark.parametrize("reason,text,extra,status", [
    ("length", "partial", {}, "truncated"),
    ("content_filter", None, {}, "refused"),
    ("stop", " ", {}, "invalid"),
    ("stop", "answer", {"model": "wrong/model"}, "invalid"),
    ("stop", "answer", {"provider": "unexpected-provider"}, "invalid"),
])
def test_invalid_or_truncated_generations_never_become_cache_successes(setup_run, reason, text, extra, status):
    s = setup_run
    s.responses.append(lambda body: httpx.Response(200, json=completion(body, reason=reason, text=text, **extra)))
    report = s.run()
    assert not report["complete"]
    journal = Journal(s.root)
    assert next(iter(journal.results.values())).status == status
    assert report["cached_successes"] == 0
    assert s.run()["inference_calls"] == 0


def test_transient_known_cost_failure_retries_without_changing_request(setup_run):
    s = setup_run
    s.responses.append((429, {"error": {"message": "rate limit", "type": "rate_limit"}, "usage": {"cost": 0.0}}))
    report = s.run()
    assert report["complete"] and report["inference_calls"] == 3
    assert s.requests[0] == s.requests[1]
    results = list(Journal(s.root).results.values())
    assert results[0].status == "error" and results[0].actual_usd == 0


def test_retry_exhaustion_is_logged_and_new_run_cannot_reset_attempt_count(setup_run):
    s = setup_run
    s.responses.extend([(503, {"error": {"message": "unavailable"}, "usage": {"cost": 0.001}})] * 3)
    report = s.run()
    assert not report["complete"] and report["inference_calls"] == 3
    assert len(Journal(s.root).started) == 3
    second = s.manifest.model_copy(update={"run_id": "second-run"})
    report = execute(s.root, second, s.config, DATA, s.config_path, allow_paid=True, client_factory=s.factory)
    assert report["inference_calls"] == 0
    assert Journal(s.root).costs()["measured_usd"] == Decimal("0.003")


def test_permanent_errors_do_not_retry_and_secrets_are_redacted(setup_run):
    s = setup_run
    s.responses.append((401, {"error": {"message": "bad offline-dummy-secret", "type": "authentication"}, "usage": {"cost": 0.0}}))
    report = s.run()
    assert not report["complete"] and report["inference_calls"] == 1
    assert "offline-dummy-secret" not in (s.root / "attempts.jsonl").read_text()


def test_missing_cost_blocks_additional_spending_until_reconciled(setup_run):
    s = setup_run
    s.responses.append(lambda body: httpx.Response(200, json=completion(body, cost=None)))
    with pytest.raises(BudgetBlocked, match="reconciliation"):
        s.run()
    assert len(s.requests) == 1
    journal = Journal(s.root)
    result = next(iter(journal.results.values()))
    costs = journal.costs()
    assert costs["unknown_cost_attempts"] == [result.attempt_id]
    assert costs["unresolved_reserved_usd"] > 0
    reconcile(s.root, result.attempt_id, "0.002", "offline billing fixture")
    report = s.run()
    assert report["complete"] and report["inference_calls"] == 1
    assert report["project_costs"]["measured_usd"] == "0.003"


def test_timeout_is_not_blindly_retried_when_billing_is_unknown(setup_run):
    s = setup_run
    s.responses.append(httpx.ReadTimeout("offline timeout"))
    with pytest.raises(BudgetBlocked, match="reconciliation"):
        s.run()
    assert len(s.requests) == 1
    result = next(iter(Journal(s.root).results.values()))
    assert result.status == "error" and result.actual_usd is None
    reconcile(s.root, result.attempt_id, "0.001", "verified timeout billing")
    assert s.run()["complete"]


def test_interrupted_inflight_attempt_retains_reservation_and_requires_confirmation(setup_run):
    s = setup_run
    s.responses.append(KeyboardInterrupt())
    with pytest.raises(KeyboardInterrupt):
        s.run()
    journal = Journal(s.root)
    start = next(iter(journal.started.values()))
    assert journal.costs()["pending_attempts"] == [start.attempt_id]
    with pytest.raises(BudgetBlocked):
        s.run()
    with pytest.raises(ValueError, match="confirmation"):
        reconcile(s.root, start.attempt_id, "0.001", "verified no response")
    reconcile(s.root, start.attempt_id, "0.001", "verified no response", True)
    assert s.run()["complete"]


def test_explicit_opt_in_and_credentials_required_before_any_dispatch(setup_run, monkeypatch):
    s = setup_run
    with pytest.raises(ValueError, match="opt-in"):
        execute(s.root, s.manifest, s.config, DATA, s.config_path, client_factory=s.factory)
    monkeypatch.delenv("OPENROUTER_API_KEY")
    with pytest.raises(ValueError, match="OPENROUTER_API_KEY"):
        s.run()
    assert not s.root.exists()
    assert not s.requests


@pytest.mark.parametrize("change", [
    {"stage_limit_usd": "0"}, {"stage_limit_usd": "0.000001"},
    {"prior_spend_usd": "24"}, {"project_limit_usd": "1", "stage_limit_usd": "1"},
])
def test_budget_guard_prevents_dispatch(setup_run, change):
    s = setup_run
    config = s.config.model_copy(update={"budget": s.config.budget.model_copy(update={
        k: Decimal(v) for k, v in change.items()})})
    config_path = s.tmp_path / "budget-config.yaml"
    config_path.write_text(yaml.safe_dump(config.model_dump(mode="json")))
    manifest = make_manifest("budget-run", config, DATA, config_path, s.schedule)
    with pytest.raises(BudgetBlocked):
        execute(s.root, manifest, config, DATA, config_path, allow_paid=True, client_factory=s.factory)
    assert not s.requests and not s.factories


def test_cumulative_stage_spend_and_prior_baseline_cannot_reset(setup_run):
    s = setup_run
    s.run()
    journal = Journal(s.root)
    budget = s.config.budget.model_copy(update={"stage_limit_usd": Decimal("0.0021")})
    with pytest.raises(BudgetBlocked, match="stage"):
        check_budget(journal, s.config.model_copy(update={"budget": budget}), s.schedule[0].reservation_usd)
    with pytest.raises(ValueError, match="baseline"):
        project_prior(s.root, Decimal("1"))


def test_project_lock_prevents_concurrent_dispatch(tmp_path):
    with project_lock(tmp_path):
        with pytest.raises(ValueError, match="another runner"):
            with project_lock(tmp_path):
                pytest.fail("lock was not exclusive")


def test_dry_run_cli_is_offline_read_only_and_reports_400(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    results = tmp_path / "does-not-exist"
    assert main(["generate", "--config", str(CONFIG), "--dataset", str(DATA),
                 "--results-dir", str(results), "--dry-run"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["scheduled_requests"] == report["pending_requests"] == 400
    assert report["inference_calls"] == 0
    assert report["maximum_additional_attempts"] == 1200
    assert not results.exists()


def test_cli_default_is_dry_run_and_costs_is_read_only(tmp_path, capsys):
    root = tmp_path / "unused"
    assert main(["generate", "--config", str(CONFIG), "--dataset", str(DATA), "--results-dir", str(root)]) == 0
    assert json.loads(capsys.readouterr().out)["inference_calls"] == 0
    assert main(["costs", "--results-dir", str(root)]) == 0
    assert json.loads(capsys.readouterr().out)["measured_usd"] == "0"
    assert not root.exists()


def test_cli_validates_run_id_without_path_traversal(tmp_path, capsys):
    assert main(["generate", "--run-id", "../outside", "--results-dir", str(tmp_path)]) == 2
    assert "schema validation failed" in capsys.readouterr().err


def test_snapshot_artifacts_match_recorded_hashes():
    directory = CONFIG.parent / "catalog/2026-12-10"
    manifest = json.loads((directory / "manifest.json").read_text())
    assert manifest["inference_calls"] == 0
    for name, metadata in manifest["files"].items():
        assert file_digest(directory / name) == metadata["sha256"]


def test_full_400_request_mocked_acceptance_and_complete_cache_reuse(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "offline-dummy")
    config = load_config(CONFIG)
    data = config.model_dump(mode="python")
    data["budget"]["stage_limit_usd"] = Decimal("5")
    for model in data["models"]:
        model["endpoint_snapshot"] = str(CONFIG.parent / model["endpoint_snapshot"])
    config = ExperimentConfig.model_validate(data)
    config_path = tmp_path / "config.yaml"
    config_path.write_text(yaml.safe_dump(config.model_dump(mode="json")))
    schedule = build_schedule(load_tasks(DATA, "benchmark"), config, config_path.parent, file_digest(DATA))
    manifest = make_manifest("full-mock", config, DATA, config_path, schedule)
    root = tmp_path / "results"
    observed = []

    def respond(request):
        body = json.loads(request.content)
        observed.append(body)
        return httpx.Response(200, json=completion(body, text="mock answer " + digest(body), cost=0.000001))

    def factory(conf, key):
        return OpenAI(api_key=key, base_url="https://openrouter.ai/api/v1", max_retries=0,
                      http_client=httpx.Client(transport=httpx.MockTransport(respond)))

    report = execute(root, manifest, config, DATA, config_path, allow_paid=True, client_factory=factory)
    assert report["complete"] and report["inference_calls"] == 400
    assert report["project_costs"]["measured_usd"] == "0.000400"
    journal = Journal(root)
    for item in schedule:
        assert journal.success(item.request_key).text == "mock answer " + digest(item.body["extra_body"] | {
            k: v for k, v in item.body.items() if k != "extra_body"})
    second = execute(root, manifest, config, DATA, config_path, allow_paid=True, client_factory=factory)
    assert second["inference_calls"] == 0 and second["cached_successes"] == 400
    assert len(observed) == 400


def test_success_cache_is_shared_across_run_ids_without_rebilling(setup_run):
    s = setup_run
    s.run()
    second = s.manifest.model_copy(update={"run_id": "new-run"})
    report = execute(s.root, second, s.config, DATA, s.config_path, allow_paid=True, client_factory=s.factory)
    assert report["inference_calls"] == 0
    assert report["project_costs"]["measured_usd"] == "0.002"


@pytest.mark.parametrize("name", ["dataset.jsonl", "config.yaml"])
def test_saved_input_corruption_is_detected(setup_run, name):
    s = setup_run
    s.run()
    path = s.root / "runs/offline-run/inputs" / name
    path.write_text(path.read_text() + "\n")
    with pytest.raises(ValueError, match="saved input integrity"):
        Journal(s.root)


def test_billed_failure_cost_can_exceed_estimate_and_stops_new_spending(setup_run):
    s = setup_run
    s.responses.append((503, {"error": {"message": "billed failure"}, "usage": {"cost": 24.0}}))
    with pytest.raises(BudgetBlocked, match="project"):
        s.run()
    assert len(s.requests) == 1
    assert Journal(s.root).costs()["measured_usd"] == Decimal("24.0")


def test_reconciliation_is_append_only_and_cannot_replace_known_costs(setup_run):
    s = setup_run
    s.run()
    attempt = next(iter(Journal(s.root).results.values()))
    with pytest.raises(ValueError, match="measured cost"):
        reconcile(s.root, attempt.attempt_id, "0", "cannot erase billed spend")
    with pytest.raises(ValueError, match="existing"):
        reconcile(s.root, "nonexistent", "0", "no attempt")


def test_malformed_optional_provider_metadata_is_recorded_as_invalid(setup_run):
    s = setup_run
    s.responses.append(lambda body: httpx.Response(200, json=completion(body, provider={"bad": "shape"})))
    report = s.run()
    assert not report["complete"]
    result = next(iter(Journal(s.root).results.values()))
    assert result.status == "invalid"
    assert result.actual_usd == Decimal("0.001")


def test_final_missing_cost_reports_incomplete_accounting(setup_run):
    s = setup_run
    s.responses.extend([lambda body: httpx.Response(200, json=completion(body)),
                        lambda body: httpx.Response(200, json=completion(body, cost=None))])
    report = s.run()
    assert report["complete"] and not report["accounting_complete"]
    assert len(report["project_costs"]["unknown_cost_attempts"]) == 1


def test_partial_run_setup_can_resume_before_any_dispatch(setup_run):
    s = setup_run
    inputs = s.root / "runs/offline-run/inputs"
    inputs.mkdir(parents=True)
    (inputs / "dataset.jsonl").write_bytes(DATA.read_bytes())
    assert s.run()["complete"]
    assert len(s.requests) == 2


def test_missing_saved_catalog_is_an_integrity_failure(setup_run):
    s = setup_run
    s.run()
    path = next((s.root / "runs/offline-run/inputs/catalog").glob("*-models.json"))
    path.unlink()
    with pytest.raises(ValueError, match="required snapshot missing"):
        Journal(s.root)


def test_manifest_effective_configuration_is_integrity_checked(setup_run):
    s = setup_run
    s.run()
    path = s.root / "runs/offline-run/manifest.json"
    manifest = json.loads(path.read_text())
    manifest["config"]["budget"]["stage_limit_usd"] = "25"
    path.write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="manifest integrity"):
        Journal(s.root)


def test_unexpected_terminal_bill_is_reported_over_budget(setup_run):
    s = setup_run
    s.responses.extend([lambda body: httpx.Response(200, json=completion(body)),
                        lambda body: httpx.Response(200, json=completion(body, cost=30.0))])
    report = s.run()
    assert report["complete"] and report["accounting_complete"]
    assert not report["budget_within_limits"]
    assert report["project_costs"]["measured_usd"] == "30.001"


@pytest.mark.parametrize("separator", ["\u2028", "\u2029", "\u0085"])
def test_unicode_line_separators_survive_journal_resume(setup_run, separator):
    b = setup_run
    text = "First paragraph" + separator + "Second paragraph"
    b.responses.extend([lambda body: httpx.Response(200, json=completion(body, text=text))] * 2)
    assert b.run()["complete"]
    assert all(r.text == text for r in Journal(b.root).results.values())
    assert b.run()["inference_calls"] == 0
