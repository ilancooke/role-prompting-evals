"""M5 readiness, persistence and billing checks use offline HTTP fixtures."""

from decimal import Decimal
import json
from pathlib import Path
import shutil
import subprocess
import sys
from types import SimpleNamespace

import httpx
from openai import OpenAI
import pytest
import yaml

from role_prompting_evals.analysis import analyze
from role_prompting_evals.budget import BudgetBlocked
from role_prompting_evals.cli import main
from role_prompting_evals.data import canonical, digest, file_digest, load_config, load_tasks, strict_json
from role_prompting_evals.evaluation import load_judges, load_pairs
from role_prompting_evals.generation import execute, make_manifest, reconcile
from role_prompting_evals.planning import build_schedule
from role_prompting_evals.sanity import (
    build_sanity, execute_sanity, load_sanity, load_sanity_config, sanity_context, sanity_plan, sanity_report,
)
from role_prompting_evals.sanity_schemas import SanityConfig, SanityManifest, SanityResult
from role_prompting_evals.storage import Journal, manifest_identity, read_manifest


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "datasets/judge_sanity.jsonl"


def completion(body, text, *, cost=0.000001, reason="stop", **extra):
    providers = {"anthropic/claude-sonnet-5.5": "Anthropic", "deepseek/deepseek-v4.1-flash-1017": "DeepSeek",
                 "openai/gpt-6-luna": "OpenAI"}
    usage = {"prompt_tokens": 30, "completion_tokens": 20, "total_tokens": 50,
             "completion_tokens_details": {"reasoning_tokens": 3}}
    if cost is not None:
        usage["cost"] = cost
    return {"id": "fixture-" + digest(body)[:12], "object": "chat.completion", "created": 1,
            "model": body["model"], "provider": providers[body["model"]],
            "choices": [{"index": 0, "finish_reason": reason,
                         "message": {"role": "assistant", "content": text}}], "usage": usage, **extra}


@pytest.fixture
def setup_sanity(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "offline-sanity-secret")
    data = load_sanity_config(ROOT / "configs/sanity.yaml").model_dump(mode="python")
    data["budget"]["stage_limit_usd"] = Decimal("5")
    data["retry_delay_seconds"] = 0.0
    for model in data["models"]:
        model["endpoint_snapshot"] = str(ROOT / "configs" / model["endpoint_snapshot"])
    data["prompt_path"] = str(ROOT / "prompts/pairwise_judge.txt")
    config = SanityConfig.model_validate(data)
    config_path = tmp_path / "sanity.yaml"
    config_path.write_text(yaml.safe_dump(config.model_dump(mode="json")))
    root = tmp_path / "results"
    manifest = build_sanity(DATA, config, config_path, "sanity-fixture")
    cases = {c.sanity_case_id: c for c in load_sanity(DATA)}
    lookup = {(r.requested_model, r.body["messages"][0]["content"]): cases[r.task_id]
              for r in manifest.schedule}
    calls, replies, overrides = [], [], {}

    def respond(request):
        body = json.loads(request.content)
        calls.append(body)
        assert body["provider"]["allow_fallbacks"] is False
        assert body["provider"]["require_parameters"] is True
        if replies:
            reply = replies.pop(0)
            if isinstance(reply, BaseException):
                raise reply
            return reply(body)
        case = lookup[(body["model"], body["messages"][0]["content"])]
        winner = overrides.get((body["model"], case.sanity_case_id), case.expected_winner)
        return httpx.Response(200, json=completion(body, canonical({
            "winner": winner, "justification": "Fixture evidence for " + winner})))

    def factory(config, key):
        return OpenAI(api_key=key, base_url="https://openrouter.ai/api/v1", max_retries=0,
                      http_client=httpx.Client(transport=httpx.MockTransport(respond)))

    def run(current=manifest, current_config=config, current_path=config_path):
        return execute_sanity(root, current, current_config, DATA, current_path,
                              allow_paid=True, client_factory=factory)

    return SimpleNamespace(**locals())


def test_fixed_suite_exact_payloads_orientations_and_24_call_plan(setup_sanity):
    s = setup_sanity
    assert len(s.manifest.schedule) == len({r.request_key for r in s.manifest.schedule}) == 24
    assert sum(c.critical for c in s.cases.values()) == 7
    assert sum(any(t.startswith("reversal_of:") for t in c.checks) for c in s.cases.values()) == 5
    for item in s.manifest.schedule:
        case = s.cases[item.task_id]
        prompt = item.body["messages"][0]["content"]
        payload = strict_json(prompt.rsplit("\n\n", 1)[1])
        assert payload == {"task": case.prompt, "reference_facts": case.reference_facts,
                           "evaluation_criteria": case.evaluation_criteria,
                           "A": case.candidate_a, "B": case.candidate_b}
        for private in ("expected_winner", "expected_reason", "critical", "checks", case.sanity_case_id, item.request_key):
            assert private not in prompt
        assert "temperature" not in item.body
    assert not s.root.exists()
    report = sanity_plan(s.manifest, Journal(s.root), s.config)
    assert report["pending_requests"] == 24 and report["maximum_additional_attempts"] == 72
    assert Decimal(report["estimated_pending_usd"]) == Decimal("0.6836570")


def test_complete_mocked_suite_saved_reporting_and_zero_call_resume(setup_sanity, capsys):
    s = setup_sanity
    report = s.run()
    assert report["complete"] and report["ready"] and report["inference_calls"] == 24
    assert all(j["correct"] == 12 and j["critical_correct"] == 7 for j in report["judge_results"].values())
    assert s.run()["inference_calls"] == 0 and len(s.calls) == 24
    journal = Journal(s.root)
    assert all(isinstance(r, SanityResult) for r in journal.results.values())
    assert journal.costs()["measured_usd"] == Decimal("0.000024")
    assert read_manifest(s.root / "runs/sanity-fixture/manifest.json") == s.manifest
    assert main(["sanity-report", "--results-dir", str(s.root), "--run-id", s.manifest.run_id]) == 0
    assert json.loads(capsys.readouterr().out)["ready"]


@pytest.mark.parametrize("misses,critical,expected_ready", [(0, False, True), (1, False, True), (2, False, False), (1, True, False)])
def test_threshold_boundaries_and_wrong_valid_verdicts_never_retry(setup_sanity, misses, critical, expected_ready):
    s = setup_sanity
    selected = [c for c in s.cases.values() if c.critical == critical][:misses]
    for model in s.config.models:
        for case in selected:
            s.overrides[(model.model_id, case.sanity_case_id)] = "B" if case.expected_winner == "A" else "A"
    report = s.run()
    assert report["complete"] and report["behavior_passed"] is expected_ready
    assert report["ready"] is expected_ready and len(s.calls) == 24
    for judge in report["judge_results"].values():
        assert judge["correct"] == 12 - misses
        assert len(judge["critical_failures"]) == (misses if critical else 0)


def test_judges_must_pass_individually(setup_sanity, capsys):
    s = setup_sanity
    model = s.config.models[0]
    case = s.cases["sanity_002"]
    s.overrides[(model.model_id, case.sanity_case_id)] = "B"
    report = s.run()
    assert not report["ready"] and report["judge_results"][model.key]["correct"] == 11
    assert main(["sanity-report", "--results-dir", str(s.root), "--run-id", s.manifest.run_id]) == 1
    assert not json.loads(capsys.readouterr().out)["ready"]


def test_new_run_is_fresh_full_suite_even_when_first_run_passes(setup_sanity):
    s = setup_sanity
    s.run()
    other = build_sanity(DATA, s.config, s.config_path, "fresh-full-suite")
    assert {r.request_key for r in other.schedule}.isdisjoint(r.request_key for r in s.manifest.schedule)
    assert s.run(other)["inference_calls"] == 24
    assert len(s.calls) == 48 and len(Journal(s.root).results) == 48
    assert sanity_report(s.root, s.manifest.run_id)["ready"]


def test_prompt_change_requires_new_run_and_full_suite_preserving_earlier_attempts(setup_sanity):
    s = setup_sanity
    s.run()
    prompt = s.config_path.parent / "revised-prompt.txt"
    prompt.write_text((ROOT / "prompts/pairwise_judge.txt").read_text() + "\nUse supplied evidence.\n")
    config = s.config.model_copy(update={"prompt_path": str(prompt), "prompt_version": "pairwise-judge-test-v2"})
    path = s.config_path.parent / "revised.yaml"
    path.write_text(yaml.safe_dump(config.model_dump(mode="json")))
    changed = build_sanity(DATA, config, path, s.manifest.run_id)
    with pytest.raises(ValueError, match="different dataset/configuration/schedule"):
        s.run(changed, config, path)
    changed = build_sanity(DATA, config, path, "revised-full-suite")
    for item in changed.schedule:
        s.lookup[(item.requested_model, item.body["messages"][0]["content"])] = s.cases[item.task_id]
    assert s.run(changed, config, path)["inference_calls"] == 24
    assert len(Journal(s.root).results) == 48
    assert sanity_report(s.root, s.manifest.run_id)["ready"]


@pytest.mark.parametrize("text", ["not json", '{"winner":"A","winner":"B","justification":"duplicate"}',
                                 '{"winner":"TIE","justification":" "}', '{"winner":"A","justification":"x","extra":true}'])
def test_malformed_attempt_is_billed_logged_and_retried_unchanged(setup_sanity, text):
    s = setup_sanity
    s.replies.append(lambda body: httpx.Response(200, json=completion(body, text, cost=0.001)))
    assert s.run()["ready"]
    assert len(s.calls) == 25 and s.calls[0] == s.calls[1]
    result = next(iter(Journal(s.root).results.values()))
    assert result.status == "invalid" and result.verdict is None and result.actual_usd == Decimal("0.001")


def test_malformed_attempts_exhaust_and_incomplete_report_cannot_pass(setup_sanity):
    s = setup_sanity
    s.replies.extend([lambda body: httpx.Response(200, json=completion(body, "bad json"))] * 3)
    report = s.run()
    assert not report["complete"] and not report["ready"] and len(s.calls) == 3
    assert s.run()["inference_calls"] == 0
    assert sum(len(j["missing_cases"]) for j in report["judge_results"].values()) == 24
    assert all(r.verdict is None for r in Journal(s.root).results.values())


def test_transient_billed_failure_retries_same_body(setup_sanity):
    s = setup_sanity
    s.replies.append(lambda body: httpx.Response(503, json={"error": {"message": "fixture outage"}, "usage": {"cost": 0.001}}))
    assert s.run()["inference_calls"] == 25
    assert s.calls[0] == s.calls[1]
    assert next(iter(Journal(s.root).results.values())).actual_usd == Decimal("0.001")


def test_unknown_cost_blocks_next_dispatch_and_reconciliation_preserves_success(setup_sanity):
    s = setup_sanity
    item = s.manifest.schedule[0]
    winner = s.cases[item.task_id].expected_winner
    s.replies.append(lambda body: httpx.Response(200, json=completion(body, canonical({"winner": winner, "justification": "Evidence."}), cost=None)))
    with pytest.raises(BudgetBlocked, match="reconciliation"):
        s.run()
    assert len(s.calls) == 1 and not sanity_report(s.root, s.manifest.run_id)["accounting_complete"]
    result = next(iter(Journal(s.root).results.values()))
    reconcile(s.root, result.attempt_id, "0.002", "fixture billing lookup")
    assert s.run()["inference_calls"] == 23 and len(s.calls) == 24


def test_unknown_final_cost_allows_behavior_pass_but_blocks_readiness(setup_sanity):
    s = setup_sanity
    for item in s.manifest.schedule:
        winner = s.cases[item.task_id].expected_winner
        cost = None if item == s.manifest.schedule[-1] else 0.000001
        s.replies.append(lambda body, winner=winner, cost=cost: httpx.Response(200, json=completion(
            body, canonical({"winner": winner, "justification": "Evidence."}), cost=cost)))
    report = s.run()
    assert report["complete"] and report["behavior_passed"] and not report["ready"]
    assert not report["accounting_complete"]


def test_partial_resume_skips_saved_verdict(setup_sanity, monkeypatch):
    s = setup_sanity
    original = Journal.record
    def interrupt(journal, event):
        original(journal, event)
        if isinstance(event, SanityResult):
            raise KeyboardInterrupt
    with monkeypatch.context() as patch:
        patch.setattr(Journal, "record", interrupt)
        with pytest.raises(KeyboardInterrupt):
            s.run()
    assert s.run()["inference_calls"] == 23 and len(s.calls) == 24


def test_inflight_attempt_requires_billing_reconciliation_before_resume(setup_sanity):
    s = setup_sanity
    s.replies.append(KeyboardInterrupt())
    with pytest.raises(KeyboardInterrupt):
        s.run()
    with pytest.raises(BudgetBlocked):
        s.run()
    attempt = next(iter(Journal(s.root).started.values()))
    with pytest.raises(ValueError, match="confirmation"):
        reconcile(s.root, attempt.attempt_id, "0", "fixture evidence")
    reconcile(s.root, attempt.attempt_id, "0", "fixture evidence", True)
    assert s.run()["ready"]


@pytest.mark.parametrize("extra,reason,text", [({"model": "wrong/judge"}, "stop", "valid"),
    ({"provider": "Wrong"}, "stop", "valid"), ({"provider_endpoint": "wrong"}, "stop", "valid"),
    ({}, "length", "partial"), ({}, "content_filter", None)])
def test_wrong_identity_truncation_and_refusal_remain_failures(setup_sanity, extra, reason, text):
    s = setup_sanity
    s.replies.append(lambda body: httpx.Response(200, json=completion(body, text, reason=reason, **extra)))
    report = s.run()
    assert not report["complete"] and not report["ready"] and len(s.calls) == 1
    assert next(iter(Journal(s.root).results.values())).verdict is None


def test_authorization_credentials_and_zero_stage_limit_block_dispatch(setup_sanity, monkeypatch):
    s = setup_sanity
    with pytest.raises(ValueError, match="allow-paid"):
        execute_sanity(s.root, s.manifest, s.config, DATA, s.config_path, client_factory=s.factory)
    with monkeypatch.context() as patch:
        patch.delenv("OPENROUTER_API_KEY")
        with pytest.raises(ValueError, match="OPENROUTER_API_KEY"):
            s.run()
    config = s.config.model_copy(update={"budget": s.config.budget.model_copy(update={"stage_limit_usd": Decimal("0")})})
    path = s.config_path.parent / "zero.yaml"
    path.write_text(yaml.safe_dump(config.model_dump(mode="json")))
    manifest = build_sanity(DATA, config, path, "zero-budget")
    with pytest.raises(BudgetBlocked, match="stage"):
        s.run(manifest, config, path)
    assert not s.calls


def test_planning_only_metadata_still_blocks_live_dispatch(setup_sanity):
    s = setup_sanity
    old = load_judges(ROOT / "configs/judges.yaml").model_dump(mode="python")
    old["stage"] = "sanity-development"
    for model in old["models"]:
        model["endpoint_snapshot"] = str(ROOT / "configs" / model["endpoint_snapshot"])
    old["prompt_path"] = str(ROOT / "prompts/pairwise_judge.txt")
    config = SanityConfig.model_validate(old)
    path = s.config_path.parent / "planning.yaml"
    path.write_text(yaml.safe_dump(config.model_dump(mode="json")))
    manifest = build_sanity(DATA, config, path, "planning-only")
    with pytest.raises(ValueError, match="planning-only"):
        s.run(manifest, config, path)
    assert not s.calls and not s.root.exists()


def test_cli_default_dry_run_has_no_key_network_results_or_deepeval_import(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    root = tmp_path / "absent"
    assert main(["sanity", "--results-dir", str(root), "--run-id", "dry-only"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["scheduled_requests"] == 24 and report["inference_calls"] == 0
    assert report["critical_cases_per_judge"] == 7 and not root.exists()


@pytest.mark.parametrize("run_id", ["../escape", "/absolute", "a/b"])
def test_invalid_run_ids_cannot_traverse_paths(tmp_path, run_id, capsys):
    assert main(["sanity", "--results-dir", str(tmp_path), "--run-id", run_id]) == 2
    assert "schema validation failed" in capsys.readouterr().err
    assert main(["sanity-report", "--results-dir", str(tmp_path), "--run-id", run_id]) == 2


@pytest.mark.parametrize("change", ["count", "duplicate", "winner", "critical", "blank", "reversal", "coverage", "identical", "extra"])
def test_strict_suite_loading_rejects_invalid_contracts(tmp_path, change):
    records = [json.loads(line) for line in DATA.read_text().splitlines()]
    if change == "count":
        records.pop()
    elif change == "duplicate":
        records[1]["sanity_case_id"] = records[0]["sanity_case_id"]
    elif change == "winner":
        records[0]["expected_winner"] = "C"
    elif change == "critical":
        records[0]["critical"] = 1
    elif change == "blank":
        records[0]["candidate_a"] = " "
    elif change == "reversal":
        records[2]["candidate_a"] = "not swapped"
    elif change == "coverage":
        records[3]["critical"] = records[4]["critical"] = False
    elif change == "identical":
        records[0]["expected_winner"] = "A"
    else:
        records[0]["unexpected"] = True
    path = tmp_path / "bad.jsonl"
    path.write_text("\n".join(canonical(r) for r in records) + "\n")
    with pytest.raises(ValueError):
        load_sanity(path)


@pytest.mark.parametrize("line", ['{"a":1,"a":2}', 'NaN', '', '[]'])
def test_suite_loading_rejects_malformed_json_with_line_number(tmp_path, line):
    path = tmp_path / "bad.jsonl"
    path.write_text(line + "\n")
    with pytest.raises(ValueError, match=r"bad.jsonl:1:"):
        load_sanity(path)


@pytest.mark.parametrize("mutate", ["prompt", "suite", "config", "catalog", "verdict", "identity", "schedule"])
def test_saved_input_and_result_corruption_is_rejected(setup_sanity, mutate):
    s = setup_sanity
    s.run()
    directory = s.root / "runs" / s.manifest.run_id
    if mutate in {"prompt", "suite", "config"}:
        name = {"prompt": "judge_prompt.txt", "suite": "dataset.jsonl", "config": "config.yaml"}[mutate]
        (directory / "inputs" / name).write_text("corrupt")
    elif mutate == "catalog":
        next((directory / "inputs/catalog").glob("*-models.json")).write_text("{}")
    elif mutate in {"verdict", "identity"}:
        path = s.root / "attempts.jsonl"
        lines = path.read_text().splitlines()
        for i, line in enumerate(lines):
            envelope = json.loads(line)
            event = envelope["record"]
            if event["event"] != "sanity_result":
                continue
            if mutate == "verdict":
                event["verdict"]["winner"] = "C" if event["verdict"]["winner"] == "A" else "A"
            else:
                event["raw_response"]["provider"] = "Wrong provider"
                event["response_sha256"] = digest(event["raw_response"])
            envelope["sha256"] = digest(event)
            lines[i] = canonical(envelope)
            break
        path.write_text("\n".join(lines) + "\n")
    else:
        item = s.manifest.schedule[0]
        changed = s.manifest.model_copy(update={"schedule": [item.model_copy(update={"body": item.body | {"max_tokens": 2048}}), *s.manifest.schedule[1:]]})
        changed = changed.model_copy(update={"identity": manifest_identity(
            changed.dataset_sha256, changed.config_sha256, changed.schedule, changed.config,
            changed.environment, sanity_context(changed))})
        (directory / "manifest.json").write_text(canonical(changed.model_dump(mode="json")) + "\n")
    with pytest.raises(ValueError):
        sanity_report(s.root, s.manifest.run_id)


def test_saved_reporting_survives_missing_original_paths_and_moved_results(setup_sanity):
    s = setup_sanity
    originals = s.root.parent / "original-inputs"
    originals.mkdir()
    data = s.config.model_dump(mode="python")
    for model in data["models"]:
        source = Path(model["endpoint_snapshot"])
        destination = originals / source.parent.name
        if not destination.exists():
            shutil.copytree(source.parent, destination)
        model["endpoint_snapshot"] = str(destination / source.name)
    prompt = originals / "judge-prompt.txt"
    prompt.write_text(Path(data["prompt_path"]).read_text())
    data["prompt_path"] = str(prompt)
    config = SanityConfig.model_validate(data)
    path = originals / "config.yaml"
    path.write_text(yaml.safe_dump(config.model_dump(mode="json")))
    manifest = build_sanity(DATA, config, path, s.manifest.run_id)
    s.run(manifest, config, path)
    moved = s.root.parent / "moved"
    shutil.copytree(s.root, moved)
    shutil.rmtree(originals)
    assert sanity_report(moved, s.manifest.run_id)["ready"]


def test_planning_subprocess_never_imports_deepeval_or_uses_network(tmp_path):
    script = """
import builtins, socket
original = builtins.__import__
def checked(name, *args, **kwargs):
    if name.split('.')[0] == 'deepeval':
        raise AssertionError('DeepEval imported during planning')
    return original(name, *args, **kwargs)
builtins.__import__ = checked
def blocked(*args, **kwargs):
    raise AssertionError('Network used during planning')
socket.socket.connect = socket.getaddrinfo = blocked
from role_prompting_evals.cli import main
import sys
raise SystemExit(main(sys.argv[1:]))
"""
    run = subprocess.run([sys.executable, "-c", script, "sanity", "--dataset", str(DATA),
                          "--config", str(ROOT / "configs/sanity.yaml"),
                          "--results-dir", str(tmp_path / "absent"), "--run-id", "subprocess-dry"],
                         cwd=tmp_path, capture_output=True, text=True)
    assert run.returncode == 0, run.stderr
    assert json.loads(run.stdout)["inference_calls"] == 0
    assert not (tmp_path / "absent").exists()


def test_live_cli_requires_stable_run_id_before_dispatch(tmp_path, capsys):
    assert main(["sanity", "--allow-paid", "--results-dir", str(tmp_path / "absent")]) == 2
    assert "stable --run-id" in capsys.readouterr().err
    assert not (tmp_path / "absent").exists()


def test_json_only_mode_uses_same_metric_and_local_verdict_validation(setup_sanity):
    s = setup_sanity
    config = s.config.model_copy(update={"models": [j.model_copy(update={"response_mode": "json"}) for j in s.config.models]})
    path = s.config_path.parent / "json-mode.yaml"
    path.write_text(yaml.safe_dump(config.model_dump(mode="json")))
    manifest = build_sanity(DATA, config, path, "json-mode-suite")
    assert all("response_format" not in r.body for r in manifest.schedule)
    assert s.run(manifest, config, path)["ready"]
    assert len(s.calls) == 24


def test_sanity_records_are_rejected_by_generation_pairing_and_primary_analysis(setup_sanity):
    s = setup_sanity
    s.run()
    with pytest.raises(ValueError, match="generation manifest"):
        load_pairs(s.root, s.manifest.run_id, "benchmark")
    with pytest.raises(ValueError, match="evaluation manifest"):
        analyze(s.root, s.manifest.run_id)


def test_generation_and_sanity_share_one_ledger_and_prior_baseline(setup_sanity):
    s = setup_sanity
    data = load_config(ROOT / "configs/generation.yaml").model_dump(mode="python")
    data["models"] = data["models"][:1]
    data["models"][0]["endpoint_snapshot"] = str(ROOT / "configs" / data["models"][0]["endpoint_snapshot"])
    data["budget"]["stage_limit_usd"] = Decimal("5")
    from role_prompting_evals.schemas import ExperimentConfig
    config = ExperimentConfig.model_validate(data)
    path = s.config_path.parent / "generation.yaml"
    path.write_text(yaml.safe_dump(config.model_dump(mode="json")))
    dataset = ROOT / "datasets/benchmark.jsonl"
    schedule = build_schedule(load_tasks(dataset, "benchmark")[:1], config, path.parent, file_digest(dataset))
    manifest = make_manifest("generation-fixture", config, dataset, path, schedule)
    def factory(config, key):
        return OpenAI(api_key=key, base_url="https://openrouter.ai/api/v1", max_retries=0,
                      http_client=httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(
                          200, json=completion(json.loads(request.content), "fixture answer", cost=0.001)))))
    execute(s.root, manifest, config, dataset, path, allow_paid=True, client_factory=factory)
    assert s.run()["ready"]
    journal = Journal(s.root)
    assert len(journal.started) == 26 and journal.costs()["measured_usd"] == Decimal("0.002024")
    assert journal.costs(stage="sanity-development")["measured_usd"] == Decimal("0.000024")
