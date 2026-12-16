"""Pure paired prompts, catalog screening and seeded generation schedules."""

from decimal import Decimal
from pathlib import Path
import random

from .data import digest, file_digest, strict_json
from .schemas import ExperimentConfig, ModelConfig, PlannedRequest, Task


BASE_URL = "https://openrouter.ai/api/v1"
PROMPT_VERSION = "paired-user-v1"


def user_prompt(task: Task, variant: str) -> str:
    if variant == "control":
        return task.prompt
    if variant == "role":
        return task.role + "\n\n" + task.prompt
    raise ValueError("unknown generation variant")


def endpoint_metadata(model: ModelConfig, config_dir: Path):
    path = config_dir / model.endpoint_snapshot
    snapshot_manifest = strict_json((path.parent / "manifest.json").read_text(encoding="utf-8"))
    for artifact in (path, path.parent / "models.json"):
        recorded = snapshot_manifest["files"].get(artifact.name, {}).get("sha256")
        if recorded != file_digest(artifact):
            raise ValueError(f"catalog snapshot integrity check failed: {artifact}")
    data = strict_json(path.read_text(encoding="utf-8"))["data"]
    catalog_path = path.parent / "models.json"
    catalog = strict_json(catalog_path.read_text(encoding="utf-8"))["data"]
    endpoint, canonical_model = screen_endpoint(model, data, catalog)
    metadata_hash = digest({"endpoint": file_digest(path), "catalog": file_digest(catalog_path)})
    return endpoint, canonical_model, metadata_hash


def screen_endpoint(model, data, catalog):
    """Apply the same capability checks to original and saved catalog inputs."""
    if data["id"] != model.model_id:
        raise ValueError(f"snapshot model mismatch: {model.key}")
    matches = [e for e in data["endpoints"] if e["tag"] == model.endpoint]
    if len(matches) != 1 or matches[0].get("status") != 0:
        raise ValueError(f"endpoint unavailable or ambiguous: {model.endpoint}")
    endpoint = matches[0]
    requested = set(model.parameters.model_dump(exclude_none=True))
    unsupported = requested - set(endpoint["supported_parameters"])
    if unsupported:
        raise ValueError(f"unsupported parameters for {model.key}: {sorted(unsupported)}")
    if model.parameters.max_tokens > (endpoint.get("max_completion_tokens") or endpoint["context_length"]):
        raise ValueError(f"max_tokens exceeds endpoint limit: {model.key}")
    if model.parameters.max_tokens >= endpoint["context_length"]:
        raise ValueError(f"max_tokens leaves no input context: {model.key}")
    if "->text" not in data["architecture"]["modality"]:
        raise ValueError("generation endpoint must produce text")
    # Date-stamped canonical identity is metadata, not a substituted request ID.
    catalog_model = next((m for m in catalog if m["id"] == model.model_id), None)
    if catalog_model is None:
        raise ValueError(f"model missing from catalog subset: {model.model_id}")
    if "text" not in catalog_model["architecture"]["output_modalities"]:
        raise ValueError("catalog does not advertise text output")
    effort = model.parameters.reasoning_effort
    if effort and effort not in catalog_model.get("reasoning", {}).get("supported_efforts", []):
        raise ValueError(f"unsupported reasoning effort: {model.key}/{effort}")
    return endpoint, catalog_model["canonical_slug"]


def saved_endpoint_metadata(model, inputs, fingerprint):
    """Resolve copied snapshots by content, without relying on original paths."""
    snapshots = list((inputs / "catalog").glob("*.json"))
    for endpoint in snapshots:
        if not endpoint.name.endswith("-endpoints.json"):
            continue
        for catalog in snapshots:
            if not catalog.name.endswith("-models.json"):
                continue
            if digest({"endpoint": file_digest(endpoint), "catalog": file_digest(catalog)}) != fingerprint:
                continue
            data = strict_json(endpoint.read_text(encoding="utf-8"))["data"]
            models = strict_json(catalog.read_text(encoding="utf-8"))["data"]
            selected, canonical_model = screen_endpoint(model, data, models)
            return selected, canonical_model, fingerprint
    raise ValueError("required saved endpoint/catalog snapshot is missing")


def prices(endpoint):
    """Use maximum published text/cache/reasoning tier for conservative planning."""
    pricing = endpoint["pricing"]
    tiers = [pricing, *pricing.get("overrides", [])]
    inputs, outputs = [], []
    for tier in tiers:
        for field in ("prompt", "input_cache_read", "input_cache_write", "input_cache_write_1h"):
            if field in tier:
                inputs.append(Decimal(str(tier[field])))
        for field in ("completion", "internal_reasoning"):
            if field in tier:
                outputs.append(Decimal(str(tier[field])))
    if not inputs or not outputs or any(not x.is_finite() or x < 0 for x in inputs + outputs):
        raise ValueError("missing or invalid endpoint token prices")
    return max(inputs), max(outputs)


def build_schedule(tasks: list[Task], config: ExperimentConfig, config_dir: Path,
                   dataset_sha256: str, *, metadata_loader=None) -> list[PlannedRequest]:
    requests = []
    # Canonical starting order means input-file or config-list order is not a hidden seed.
    for model in sorted(config.models, key=lambda m: m.key):
        endpoint, canonical_model, snapshot_hash = (metadata_loader(model) if metadata_loader
                                                    else endpoint_metadata(model, config_dir))
        input_price, output_price = prices(endpoint)
        for task in sorted(tasks, key=lambda t: t.test_case_id):
            for variant in ("control", "role"):
                prompt = user_prompt(task, variant)
                # A deliberately conservative byte proxy, not measured provider tokenization.
                input_bound = len(prompt.encode("utf-8")) + 256
                if input_bound + model.parameters.max_tokens > endpoint["context_length"]:
                    raise ValueError(f"estimated input/output exceeds context: {task.test_case_id}")
                if endpoint.get("max_prompt_tokens") and input_bound > endpoint["max_prompt_tokens"]:
                    raise ValueError(f"estimated input exceeds provider prompt limit: {task.test_case_id}")
                body = {
                    "model": model.model_id,
                    "messages": [{"role": "user", "content": prompt}],
                    **model.parameters.model_dump(exclude_none=True),
                    "extra_body": {"provider": {
                        "only": [model.endpoint], "allow_fallbacks": False,
                        "require_parameters": True,
                    }},
                }
                estimate = input_bound * input_price + model.parameters.max_tokens * output_price
                reservation = estimate * Decimal(str(config.budget.reservation_multiplier))
                identity = {
                    "schema_version": 1, "base_url": BASE_URL, "body": body,
                    "task_id": task.test_case_id, "variant": variant,
                    "dataset_sha256": dataset_sha256, "dataset_version": config.dataset_version,
                    "role_version": config.role_version, "prompt_version": PROMPT_VERSION,
                    "snapshot_sha256": snapshot_hash,
                }
                requests.append(PlannedRequest(
                    request_key=digest(identity), task_id=task.test_case_id, category=task.category,
                    variant=variant, model_key=model.key, requested_model=model.model_id,
                    canonical_model=canonical_model, endpoint=model.endpoint,
                    expected_provider=endpoint["provider_name"], body=body,
                    prompt_sha256=digest(prompt), snapshot_sha256=snapshot_hash,
                    estimated_usd=estimate, reservation_usd=reservation,
                ))
    random.Random(config.seed).shuffle(requests)
    return requests
