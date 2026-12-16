"""M3 transport proof only; this is not the M4 evaluator."""

import asyncio
import json

import httpx
import pytest
from pydantic import BaseModel, ConfigDict


class ProbeOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    answer: str


def probe(monkeypatch, replies, **kwargs):
    from deepeval.models import OpenRouterModel
    from openai import AsyncOpenAI

    calls = []

    def respond(request):
        calls.append(json.loads(request.content))
        status, content = replies[min(len(calls) - 1, len(replies) - 1)]
        return httpx.Response(status, json=content)

    client = AsyncOpenAI(
        api_key="offline-dummy", base_url="https://openrouter.ai/api/v1",
        max_retries=0, http_client=httpx.AsyncClient(transport=httpx.MockTransport(respond)),
    )
    model = OpenRouterModel(
        model="offline/probe", api_key="offline-dummy",
        generation_kwargs={"extra_body": {"provider": {
            "only": ["offline/endpoint"], "allow_fallbacks": False, "require_parameters": True,
        }}}, **kwargs,
    )
    monkeypatch.setattr(model, "load_model", lambda async_mode=False: client)
    return model, calls, client


def completion(text='{"answer":"known"}', cost=0.012):
    usage = {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}
    if cost is not None:
        usage["cost"] = cost
    return {"id": "offline-probe-id", "object": "chat.completion", "created": 1,
            "model": "offline/probe-returned", "provider": "Offline",
            "choices": [{"index": 0, "finish_reason": "stop", "message": {
                "role": "assistant", "content": text}}], "usage": usage}


def run(client, operation):
    async def wrapped():
        try:
            return await operation
        finally:
            await client.close()
    return asyncio.run(wrapped())


def test_native_schema_routing_default_temperature_and_cost(monkeypatch):
    model, calls, client = probe(monkeypatch, [(200, completion())])
    output, cost = run(client, model.a_generate("Neutral transport probe", schema=ProbeOutput))
    assert output.answer == "known"
    assert float(cost) == 0.012
    assert len(calls) == 1
    assert calls[0]["temperature"] == 0.0
    assert calls[0]["provider"] == {
        "only": ["offline/endpoint"], "allow_fallbacks": False, "require_parameters": True,
    }
    assert calls[0]["response_format"]["json_schema"]["strict"] is True
    assert calls[0]["response_format"]["json_schema"]["schema"]["additionalProperties"] is False
    # Public generate returns output/cost, not response ID/provider/raw usage.
    assert not hasattr(output, "usage")


def test_configured_prices_override_reported_cost(monkeypatch):
    model, _, client = probe(monkeypatch, [(200, completion())],
                             cost_per_input_token=0.1, cost_per_output_token=0.2)
    _, cost = run(client, model.a_generate("probe"))
    assert float(cost) == 2.0


def test_missing_gateway_cost_stays_unknown(monkeypatch):
    model, _, client = probe(monkeypatch, [(200, completion(cost=None))])
    _, cost = run(client, model.a_generate("probe"))
    assert cost is None


def test_schema_rejection_makes_unstructured_second_call(monkeypatch):
    model, calls, client = probe(monkeypatch, [
        (400, {"error": {"message": "response_format unsupported", "type": "bad_request"}}),
        (200, completion()),
    ])
    with pytest.warns(UserWarning, match="Falling back"):
        output, _ = run(client, model.a_generate("probe", schema=ProbeOutput))
    assert output.answer == "known"
    assert len(calls) == 2
    assert "response_format" not in calls[1]


def test_invalid_structured_content_also_causes_second_call(monkeypatch):
    model, calls, client = probe(monkeypatch, [
        (200, completion('{"wrong_field":"invalid"}', cost=0.01)),
        (200, completion(cost=0.02)),
    ])
    with pytest.warns(UserWarning, match="Falling back"):
        _, cost = run(client, model.a_generate("probe", schema=ProbeOutput))
    assert len(calls) == 2
    # Native return omits the first (potentially billed) attempt's cost.
    assert float(cost) == 0.02


def test_retry_setting_bounds_native_transport_calls(monkeypatch):
    from openai import InternalServerError

    model, calls, client = probe(monkeypatch, [
        (500, {"error": {"message": "offline transient", "type": "server_error"}}),
    ])
    with pytest.raises(InternalServerError):
        run(client, model.a_generate("probe"))
    assert len(calls) == 1


def test_native_client_disables_sdk_retries():
    from deepeval.models import OpenRouterModel

    model = OpenRouterModel(model="offline/probe", api_key="offline-dummy")
    client = model.load_model()
    try:
        assert client.max_retries == 0
        assert str(client.base_url) == "https://openrouter.ai/api/v1/"
    finally:
        client.close()
