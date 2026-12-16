"""Serial OpenAI SDK generation with one logged application retry policy."""

from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import importlib.metadata
import os
from pathlib import Path
import time
from uuid import uuid4

from openai import APIConnectionError, APIStatusError, OpenAI

from .budget import check_budget
from .data import canonical, digest, file_digest
from .planning import BASE_URL
from .schemas import Manifest, PlannedRequest, Reconciliation, Result, Started
from .storage import (
    Journal, manifest_identity, project_lock, project_prior, read_manifest, write_new,
)


def now():
    return datetime.now(timezone.utc).isoformat()


def api_client(config, api_key):
    return OpenAI(api_key=api_key, base_url=BASE_URL, max_retries=0, timeout=config.timeout_seconds)


def reported_cost(raw):
    usage = raw.get("usage")
    for candidate in (usage.get("cost") if isinstance(usage, dict) else None, raw.get("cost")):
        if candidate is not None and not isinstance(candidate, bool):
            try:
                cost = Decimal(str(candidate))
                if cost.is_finite() and cost >= 0:
                    return cost
            except InvalidOperation:
                pass
    return None


def redact(value, secret):
    if isinstance(value, str):
        return value.replace(secret, "[REDACTED]") if secret else value
    if isinstance(value, dict):
        return {key: redact(item, secret) for key, item in value.items()}
    if isinstance(value, list):
        return [redact(item, secret) for item in value]
    return value


def call_once(client, item: PlannedRequest, start: Started, secret="") -> Result:
    began = time.monotonic()
    values = {"attempt_id": start.attempt_id, "run_id": start.run_id,
              "request_key": item.request_key, "estimated_usd": item.estimated_usd}
    raw = None
    try:
        response = client.chat.completions.create(**item.body)
        raw = redact(response.model_dump(mode="json"), secret)
        valid_metadata = all(raw.get(key) is None or isinstance(raw[key], str)
                             for key in ("id", "model", "provider", "provider_endpoint"))
        values.update(
            response_id=raw.get("id") if isinstance(raw.get("id"), str) else None,
            returned_model=raw.get("model") if isinstance(raw.get("model"), str) else None,
            returned_provider=raw.get("provider") if isinstance(raw.get("provider"), str) else None,
            returned_endpoint=raw.get("provider_endpoint") if isinstance(raw.get("provider_endpoint"), str) else None,
            http_request_id=getattr(response, "_request_id", None),
            usage=raw.get("usage") if isinstance(raw.get("usage"), dict) else None,
        )
        choices = raw.get("choices") or []
        choice = choices[0] if len(choices) == 1 else {}
        message = choice.get("message") or {}
        text, reason = message.get("content"), choice.get("finish_reason")
        values.update(text=text if isinstance(text, str) else None,
                      finish_reason=reason if isinstance(reason, str) else None)
        status = "invalid"
        if reason == "length":
            status = "truncated"
        elif reason == "content_filter" or message.get("refusal"):
            status = "refused"
        elif reason == "stop" and isinstance(text, str) and text.strip() and not message.get("tool_calls"):
            status = "success"
        if not valid_metadata or values["returned_model"] not in {item.requested_model, item.canonical_model}:
            status = "invalid"
            values["error_message"] = "returned model does not match configured/catalog identity"
        if raw.get("provider") and raw["provider"] != item.expected_provider:
            status = "invalid"
            values["error_message"] = "returned provider does not match configured endpoint provider"
        if raw.get("provider_endpoint") and raw["provider_endpoint"] != item.endpoint:
            status = "invalid"
            values["error_message"] = "returned endpoint does not match configured endpoint restriction"
        values.update(status=status, retryable=False)
    except APIStatusError as exc:
        # SDK exceptions unwrap `error`, which can discard top-level billed usage.
        try:
            raw_body = exc.response.json()
        except ValueError:
            raw_body = exc.body
        raw = redact(raw_body if isinstance(raw_body, dict) else {"body": str(raw_body)}, secret)
        values.update(status="error", retryable=exc.status_code == 429 or exc.status_code >= 500,
                      error_type=type(exc).__name__, error_message=redact(str(exc), secret),
                      http_status=exc.status_code, http_request_id=exc.request_id,
                      response_id=raw.get("id") if isinstance(raw.get("id"), str) else None,
                      usage=raw.get("usage") if isinstance(raw.get("usage"), dict) else None)
        error_code = (raw.get("error") or {}).get("code") if isinstance(raw.get("error"), dict) else None
        if error_code in {"insufficient_quota", "insufficient_credits", "invalid_api_key"}:
            values["retryable"] = False
    except APIConnectionError as exc:
        values.update(status="error", retryable=True, error_type=type(exc).__name__,
                      error_message=redact(str(exc), secret))
    except Exception as exc:
        # Unknown SDK/parsing failures are preserved, never silently retried.
        values.update(status="error", retryable=False, error_type=type(exc).__name__,
                      error_message=redact(str(exc), secret))
    values.update(ended_at=now(), latency_seconds=time.monotonic() - began,
                  raw_response=raw, response_sha256=digest(raw) if raw is not None else None,
                  actual_usd=reported_cost(raw) if raw else None)
    return Result(**values)


def make_manifest(run_id, config, dataset_path, config_path, schedule):
    dataset_hash, config_hash = file_digest(dataset_path), file_digest(config_path)
    environment = {name: importlib.metadata.version(name) for name in ("openai", "pydantic", "deepeval")}
    environment["python"] = __import__("platform").python_version()
    config_data = config.model_dump(mode="json")
    return Manifest(
        run_id=run_id, created_at=now(),
        identity=manifest_identity(dataset_hash, config_hash, schedule, config_data, environment),
        dataset_sha256=dataset_hash, config_sha256=config_hash,
        config=config_data, schedule=schedule, environment=environment,
    )


def save_inputs(root, manifest, dataset_path, config_path, config):
    directory = root / "runs" / manifest.run_id
    if (directory / "manifest.json").exists():
        previous = read_manifest(directory / "manifest.json")
        if previous.identity != manifest.identity:
            raise ValueError("run ID already exists with a different dataset/configuration/schedule")
        return
    inputs = directory / "inputs"
    def save(path, content):
        if path.exists():
            if path.read_bytes() != content:
                raise ValueError("partial run inputs differ; inspect before resuming")
        else:
            write_new(path, content)
    save(inputs / "dataset.jsonl", dataset_path.read_bytes())
    save(inputs / "config.yaml", config_path.read_bytes())
    snapshots = set()
    for model in config.models:
        path = config_path.parent / model.endpoint_snapshot
        snapshots.update((path, path.parent / "models.json", path.parent / "manifest.json"))
    for path in sorted(snapshots):
        if path.exists():
            target = inputs / "catalog" / f"{file_digest(path)}-{path.name}"
            save(target, path.read_bytes())
    write_new(directory / "manifest.json", (canonical(manifest.model_dump(mode="json")) + "\n").encode())


def plan_report(schedule, journal, config):
    cached = sum(journal.success(item.request_key) is not None for item in schedule)
    pending = [item for item in schedule if journal.success(item.request_key) is None]
    prior = project_prior(journal.root, config.budget.prior_spend_usd)
    project_costs = journal.costs(prior)
    stage_costs = journal.costs(stage=config.stage)
    return {
        "scheduled_requests": len(schedule), "cached_successes": cached,
        "pending_requests": len(pending),
        "maximum_additional_attempts": sum(max(0, config.max_attempts - journal.attempt_count(r.request_key)) for r in pending),
        "estimated_pending_usd": str(sum((r.estimated_usd for r in pending), Decimal("0"))),
        "reserved_pending_usd": str(sum((r.reservation_usd for r in pending), Decimal("0"))),
        "estimated_maximum_attempts_usd": str(sum((r.estimated_usd * max(
            0, config.max_attempts - journal.attempt_count(r.request_key)) for r in pending), Decimal("0"))),
        "reserved_maximum_attempts_usd": str(sum((r.reservation_usd * max(
            0, config.max_attempts - journal.attempt_count(r.request_key)) for r in pending), Decimal("0"))),
        "estimate_method": "UTF-8 bytes + 256 input-token proxy; max output tokens; highest published text/cache tier",
        "project_costs": stringify_costs(project_costs),
        "stage_costs": stringify_costs(stage_costs),
        "budget_within_limits": (project_costs["accounted_usd"] <= config.budget.project_limit_usd
                                 and stage_costs["accounted_usd"] <= config.budget.stage_limit_usd),
        "stage_limit_usd": str(config.budget.stage_limit_usd),
        "project_limit_usd": str(config.budget.project_limit_usd),
        "inference_calls": 0,
    }


def stringify_costs(costs):
    return {key: str(value) if isinstance(value, Decimal) else value for key, value in costs.items()}


def execute(root: Path, manifest: Manifest, config, dataset_path, config_path,
            *, allow_paid=False, client_factory=api_client, sleeper=time.sleep, result_validator=None):
    if not allow_paid:
        raise ValueError("live generation requires explicit --allow-paid opt-in and owner spending authorization")
    api_key = os.environ.get("OPENROUTER_API_KEY", "")
    if not api_key.strip():
        raise ValueError("OPENROUTER_API_KEY is required only for live execution")
    expected = make_manifest(manifest.run_id, config, dataset_path, config_path, manifest.schedule)
    if expected.identity != manifest.identity:
        raise ValueError("manifest has a different dataset/configuration/environment")
    with project_lock(root):
        journal = Journal(root)
        project_prior(root, config.budget.prior_spend_usd, create=True)
        # Check manifest compatibility even when the cache contains every result.
        save_inputs(root, manifest, dataset_path, config_path, config)
        before = plan_report(manifest.schedule, journal, config)
        calls = 0
        client = None
        try:
            for item in manifest.schedule:
                if journal.success(item.request_key):
                    continue
                previous = journal.latest_result(item.request_key)
                if previous and not previous.retryable:
                    break
                while journal.attempt_count(item.request_key) < config.max_attempts:
                    check_budget(journal, config, item.reservation_usd)
                    if client is None:
                        client = client_factory(config, api_key)
                    start = Started(
                        attempt_id=uuid4().hex, run_id=manifest.run_id, stage=config.stage,
                        request_key=item.request_key, attempt_number=journal.attempt_count(item.request_key) + 1,
                        started_at=now(), reservation_usd=item.reservation_usd,
                    )
                    journal.record(start)  # Durable reservation precedes dispatch.
                    result = call_once(client, item, start, api_key)
                    calls += 1
                    journal.record(result)
                    if result_validator is not None:
                        result_validator(item, result)
                    if result.status == "success" or not result.retryable:
                        break
                    if journal.attempt_count(item.request_key) < config.max_attempts:
                        check_budget(journal, config, item.reservation_usd)
                        sleeper(config.retry_delay_seconds)
                if not journal.success(item.request_key):
                    break
        finally:
            if client is not None:
                client.close()
        after = plan_report(manifest.schedule, journal, config)
        after.update(inference_calls=calls, cached_before_run=before["cached_successes"],
                     complete=after["pending_requests"] == 0,
                     accounting_complete=not after["project_costs"]["unknown_cost_attempts"])
        return after


def reconcile(root, attempt_id, actual_usd, note, confirm_no_usable_response=False):
    with project_lock(root):
        journal = Journal(root)
        project_prior(root)
        journal.record(Reconciliation(
            attempt_id=attempt_id, actual_usd=actual_usd, note=note, recorded_at=now(),
            confirm_no_usable_response=confirm_no_usable_response,
        ))
        return stringify_costs(journal.costs(project_prior(root)))
