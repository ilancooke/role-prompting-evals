"""The environment bridge never dispatches; all responses here are local files."""

from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
import importlib
import json
from pathlib import Path
import time
from uuid import uuid4

import httpx
from openai import OpenAI
import pytest

from role_prompting_evals.data import canonical, strict_json
from role_prompting_evals.generation import call_once, save_inputs
from role_prompting_evals.pilot import pilot_report
from role_prompting_evals.schemas import Started
from role_prompting_evals.storage import Journal, project_prior
from test_pilot import completion, pilot


ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def bridge(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    return importlib.import_module("pilot_live")


def recorded_attempt(p):
    save_inputs(p.root, p.source, p.dataset, p.generation_path, p.generation)
    project_prior(p.root, Decimal("0"), create=True)
    item = p.source.schedule[0]
    start = Started(attempt_id=uuid4().hex, run_id=p.source.run_id, stage=p.generation.stage,
                    request_key=item.request_key, attempt_number=1, started_at="2026-12-12T00:00:00Z",
                    reservation_usd=item.reservation_usd)
    Journal(p.root).record(start)
    return item, start


def wait_pending(queue):
    for _ in range(300):
        if (queue / "pending.json").exists():
            return strict_json((queue / "pending.json").read_text())
        time.sleep(0.01)
    raise AssertionError("bridge did not expose its pending request")


@pytest.mark.parametrize("status,curl_exit", [(200, 0), (503, 0), (0, 7)])
def test_recorded_bridge_success_billed_error_connection_failure_and_no_replay(pilot, bridge, tmp_path, status, curl_exit):
    p = pilot
    item, start = recorded_attempt(p)
    queue = tmp_path / "queue"
    transport = bridge.CurlToolTransport(queue, wait_seconds=10)
    client = OpenAI(api_key="offline-m6-key", base_url="https://openrouter.ai/api/v1", max_retries=0,
                    http_client=httpx.Client(transport=transport))
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(call_once, client, item, start, "offline-m6-key")
        metadata = wait_pending(queue)
        directory = Path(metadata["directory"])
        assert (directory / "headers.cfg").stat().st_mode & 0o777 == 0o600
        original = (directory / "request.json").read_bytes()
        body = strict_json(original)
        body["model"] = "unapproved/substitution"
        (directory / "request.json").write_text(canonical(body))
        with pytest.raises(ValueError, match="differs from the recorded"):
            bridge.pending_dispatch(p.root, queue, p.source.run_id)
        assert not (directory / "dispatched.json").exists()
        (directory / "request.json").write_bytes(original)
        marker = bridge.pending_dispatch(p.root, queue, p.source.run_id)
        assert marker["attempt_id"] == start.attempt_id
        with pytest.raises(FileExistsError):
            bridge.pending_dispatch(p.root, queue, p.source.run_id)
        if status:
            raw = completion(strict_json(original), "bridge answer", "0.0007") if status == 200 else {
                "error": {"message": "fixture transient error"}, "usage": {"cost": 0.0007}}
            (directory / "response.json").write_text(json.dumps(raw))
            (directory / "response.headers").write_bytes(
                f"HTTP/1.1 200 Connection established\r\n\r\nHTTP/2 {status}\r\nx-request-id: bridge-fixture\r\n\r\n".encode())
        assert bridge.complete_dispatch(queue, metadata["sequence"], curl_exit)["released_sequence"] == 1
        with pytest.raises(ValueError, match="already exists"):
            bridge.complete_dispatch(queue, metadata["sequence"], curl_exit)
        result = future.result(timeout=5)
    client.close()
    assert not (directory / "headers.cfg").exists() and not (queue / "pending.json").exists()
    assert (directory / "dispatched.json").exists()
    Journal(p.root).record(result)
    assert result.status == ("success" if status == 200 else "error")
    assert result.actual_usd == (None if curl_exit else Decimal("0.0007"))
    assert result.retryable == (status != 200)
    if not curl_exit:
        assert result.http_request_id == "bridge-fixture"
    else:
        assert Journal(p.root).costs()["unknown_cost_attempts"] == [start.attempt_id]


def test_bridge_timeout_keeps_unknown_billing_and_cleans_headers(pilot, bridge, tmp_path):
    p = pilot
    item, start = recorded_attempt(p)
    queue = tmp_path / "queue"
    client = OpenAI(api_key="offline-m6-key", base_url="https://openrouter.ai/api/v1", max_retries=0,
                    http_client=httpx.Client(transport=bridge.CurlToolTransport(queue, wait_seconds=0)))
    result = call_once(client, item, start, "offline-m6-key")
    client.close()
    Journal(p.root).record(result)
    assert result.status == "error" and result.actual_usd is None
    assert not (queue / "pending.json").exists()
    assert not list(queue.rglob("headers.cfg")) and not list(queue.rglob("dispatched.json"))
    assert Journal(p.root).costs()["unknown_cost_attempts"] == [start.attempt_id]


def test_bridge_rejects_nonchat_urls_without_writing_credentials(bridge, tmp_path):
    queue = tmp_path / "queue"
    transport = bridge.CurlToolTransport(queue)
    with pytest.raises(ValueError, match="fixed OpenRouter"):
        transport.handle_request(httpx.Request("POST", "https://unapproved.example/chat"))
    assert list(queue.iterdir()) == []


def test_dispatch_requires_a_durable_attempt_and_completion_marker(bridge, tmp_path):
    queue = tmp_path / "queue"
    directory = queue / "request-001"
    directory.mkdir(parents=True)
    (queue / "pending.json").write_text(json.dumps({"sequence": 1, "directory": str(directory)}))
    with pytest.raises(ValueError, match="durably recorded"):
        bridge.pending_dispatch(tmp_path / "results", queue, "pilot-generation")
    with pytest.raises(ValueError, match="durable dispatch marker"):
        bridge.complete_dispatch(queue, 1, 0)


def test_live_script_checks_approval_flag_and_zero_budget_before_credentials(bridge, tmp_path, capsys):
    args = ["run", "--phase", "generate", "--run-id", "not-authorized", "--results-dir", str(tmp_path / "results")]
    assert bridge.main(args) == 2
    assert "separate owner spending approval" in capsys.readouterr().out
    import yaml
    from role_prompting_evals.data import load_config
    from role_prompting_evals.evaluation import load_judges
    paths = []
    for name, loader in (("generation", load_config), ("judges", load_judges)):
        config = loader(ROOT / f"configs/{name}.pilot.yaml").model_dump(mode="json")
        config["budget"]["stage_limit_usd"] = "0"
        path = tmp_path / f"{name}.yaml"
        path.write_text(yaml.safe_dump(config))
        paths.append(path)
    assert bridge.main([*args, "--allow-paid", "--env-file", str(tmp_path / "absent.env"),
                        "--generation-config", str(paths[0]), "--judge-config", str(paths[1])]) == 2
    assert "positive shared" in capsys.readouterr().out
    assert not (tmp_path / "results").exists()


def test_copied_context_makes_projection_portable_and_detects_changes(pilot, bridge):
    p = pilot
    report = p.complete()
    bridge.capture_context(p.root, p.source, p.benchmark)
    bridge.capture_context(p.root, p.state.evaluation, p.benchmark)
    assert pilot_report(p.root, p.state.evaluation.run_id) == report
    path = p.root / "runs" / p.source.run_id / "environment/benchmark.jsonl"
    path.write_text(path.read_text() + "\n")
    with pytest.raises(ValueError, match="context integrity"):
        pilot_report(p.root, p.state.evaluation.run_id)


@pytest.mark.parametrize("case", ["no_paid_flag", "zero_allowance", "wrong_stage"])
def test_final_sanity_runner_requires_explicit_opt_in_and_shared_m6_budget(bridge, tmp_path, capsys, case):
    module = importlib.import_module("run_m6_sanity")
    import yaml
    from role_prompting_evals.sanity import load_sanity_config
    data = load_sanity_config(ROOT / "configs/sanity.m6-final.proposed.yaml").model_dump(mode="json")
    if case == "zero_allowance":
        data["budget"]["stage_limit_usd"] = "0"
    elif case == "wrong_stage":
        data["stage"] = "not-m6"
    path = tmp_path / "sanity.yaml"
    path.write_text(yaml.safe_dump(data))
    args = ["--run-id", "not-authorized", "--config", str(path), "--results-dir", str(tmp_path / "absent")]
    if case != "no_paid_flag":
        args.append("--allow-paid")
    assert module.main(args) == 2
    output = capsys.readouterr().out
    assert ("separate owner approval" if case == "no_paid_flag" else "m6-pilot allowance") in output
    assert not (tmp_path / "absent").exists()
