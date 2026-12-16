"""One project journal, immutable manifests and an exclusive local runner lock."""

from contextlib import contextmanager
from decimal import Decimal
import fcntl
import json
import os
from pathlib import Path
from typing import Annotated

from pydantic import Field, TypeAdapter

from .data import canonical, digest, file_digest, strict_json
from .schemas import Manifest, Reconciliation, Result, Started
from .evaluation_schemas import EvaluationManifest, JudgmentResult
from .sanity_schemas import SanityManifest, SanityResult


Event = Annotated[Started | Result | JudgmentResult | SanityResult | Reconciliation, Field(discriminator="event")]
EVENT = TypeAdapter(Event)


def manifest_identity(dataset_hash, config_hash, schedule, config, environment, context=None):
    payload = {"dataset_sha256": dataset_hash, "config_sha256": config_hash,
                   "schedule": [r.model_dump(mode="json") for r in schedule],
                   "config": config, "environment": environment}
    if context is not None:
        payload["evaluation"] = context
    return digest(payload)


def evaluation_context(manifest):
    return {key: getattr(manifest, key) for key in (
        "source_run_id", "source_identity", "kind", "prompt_sha256",
    )}


def read_manifest(path: Path) -> Manifest | EvaluationManifest | SanityManifest:
    data = strict_json(path.read_text(encoding="utf-8"))
    model = {1: Manifest, 2: EvaluationManifest, 3: SanityManifest}.get(data.get("schema_version"))
    if model is None:
        raise ValueError("unsupported manifest schema version")
    manifest = model.model_validate_json(canonical(data))
    context = evaluation_context(manifest) if isinstance(manifest, EvaluationManifest) else None
    if isinstance(manifest, SanityManifest):
        from .sanity import sanity_context
        context = sanity_context(manifest)
    expected = manifest_identity(manifest.dataset_sha256, manifest.config_sha256, manifest.schedule,
                                 manifest.config, manifest.environment, context)
    if manifest.identity != expected:
        raise ValueError(f"manifest integrity check failed: {path}")
    if manifest.run_id != path.parent.name:
        raise ValueError("manifest run ID differs from its directory")
    if len({r.request_key for r in manifest.schedule}) != len(manifest.schedule):
        raise ValueError("duplicate scheduled request keys")
    inputs = path.parent / "inputs"
    for name, expected in (("dataset.jsonl", manifest.dataset_sha256), ("config.yaml", manifest.config_sha256)):
        if file_digest(inputs / name) != expected:
            raise ValueError(f"saved input integrity check failed: {name}")
    snapshots = list((inputs / "catalog").glob("*.json"))
    for snapshot in snapshots:
        if file_digest(snapshot) != snapshot.name[:64]:
            raise ValueError(f"saved catalog integrity check failed: {snapshot.name}")
    fingerprints = {
        digest({"endpoint": endpoint.name[:64], "catalog": catalog.name[:64]})
        for endpoint in snapshots if endpoint.name.endswith("-endpoints.json")
        for catalog in snapshots if catalog.name.endswith("-models.json")
    }
    if any(r.snapshot_sha256 not in fingerprints for r in manifest.schedule):
        raise ValueError("saved catalog integrity check failed: required snapshot missing")
    if isinstance(manifest, (EvaluationManifest, SanityManifest)):
        if file_digest(inputs / "judge_prompt.txt") != manifest.prompt_sha256:
            raise ValueError("saved judge prompt integrity check failed")
    if isinstance(manifest, SanityManifest):
        from .sanity import validate_saved_sanity
        validate_saved_sanity(manifest, inputs)
    if isinstance(manifest, EvaluationManifest):
        if manifest.source_run_id == manifest.run_id:
            raise ValueError("evaluation cannot be its own generation source")
        source = read_manifest(path.parent.parent / manifest.source_run_id / "manifest.json")
        if not isinstance(source, Manifest) or source.identity != manifest.source_identity:
            raise ValueError("evaluation generation source integrity check failed")
        if source.dataset_sha256 != manifest.dataset_sha256:
            raise ValueError("evaluation dataset differs from generation source")
    return manifest


def write_new(path: Path, contents: bytes):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(contents)
        stream.flush()
        os.fsync(stream.fileno())


@contextmanager
def project_lock(root: Path):
    root.mkdir(parents=True, exist_ok=True)
    with (root / ".runner.lock").open("a") as stream:
        try:
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ValueError("another runner holds this project's lock") from exc
        try:
            yield
        finally:
            fcntl.flock(stream, fcntl.LOCK_UN)


def append_event(root: Path, event):
    payload = event.model_dump(mode="json")
    envelope = {"record": payload, "sha256": digest(payload)}
    with (root / "attempts.jsonl").open("a", encoding="utf-8") as stream:
        stream.write(canonical(envelope) + "\n")
        stream.flush()
        os.fsync(stream.fileno())


class Journal:
    def __init__(self, root: Path):
        self.root = root
        self.started: dict[str, Started] = {}
        self.results: dict[str, Result] = {}
        self.reconciled: dict[str, Reconciliation] = {}
        self.manifests: dict[str, Manifest | EvaluationManifest | SanityManifest] = {}
        path = root / "attempts.jsonl"
        if path.exists():
            contents = path.read_text(encoding="utf-8")
            if contents and not contents.endswith("\n"):
                raise ValueError("incomplete journal line; inspect before resuming")
            for number, line in enumerate(contents.split("\n")[:-1], 1):
                try:
                    envelope = strict_json(line)
                    if set(envelope) != {"record", "sha256"} or digest(envelope["record"]) != envelope["sha256"]:
                        raise ValueError("journal integrity check failed")
                    self.apply(EVENT.validate_json(canonical(envelope["record"])))
                except (ValueError, TypeError, KeyError) as exc:
                    raise ValueError(f"{path}:{number}: {exc}") from exc

    def apply(self, event):
        if isinstance(event, Started):
            if event.attempt_id in self.started:
                raise ValueError("duplicate attempt start")
            if event.run_id not in self.manifests:
                path = self.root / "runs" / event.run_id / "manifest.json"
                self.manifests[event.run_id] = read_manifest(path)
            manifest = self.manifests[event.run_id]
            item = next((r for r in manifest.schedule if r.request_key == event.request_key), None)
            if item is None or event.stage != manifest.config["stage"]:
                raise ValueError("attempt does not belong to its saved schedule/stage")
            if event.reservation_usd != item.reservation_usd:
                raise ValueError("attempt reservation differs from saved schedule")
            if event.attempt_number != self.attempt_count(event.request_key) + 1:
                raise ValueError("attempt numbers must be consecutive")
            self.started[event.attempt_id] = event
        elif isinstance(event, Result):
            start = self.started.get(event.attempt_id)
            if not start or (start.run_id, start.request_key) != (event.run_id, event.request_key):
                raise ValueError("result has no matching attempt start")
            if event.attempt_id in self.results or event.attempt_id in self.reconciled:
                raise ValueError("duplicate or already reconciled result")
            if event.raw_response is not None and digest(event.raw_response) != event.response_sha256:
                raise ValueError("raw response integrity check failed")
            if event.status == "success":
                choices = event.raw_response.get("choices") or []
                if (len(choices) != 1 or choices[0].get("message", {}).get("content") != event.text
                        or choices[0].get("finish_reason") != event.finish_reason):
                    raise ValueError("saved response text/finish integrity check failed")
            manifest = self.manifests[start.run_id]
            expected_type = (SanityResult if isinstance(manifest, SanityManifest) else
                             JudgmentResult if isinstance(manifest, EvaluationManifest) else Result)
            if type(event) is not expected_type:
                raise ValueError("result type differs from its manifest")
            if isinstance(event, SanityResult) and event.status == "success":
                from .evaluation_schemas import Verdict
                if Verdict.model_validate(strict_json(event.text)) != event.verdict:
                    raise ValueError("sanity verdict integrity check failed")
                item = next(r for r in manifest.schedule if r.request_key == event.request_key)
                raw = event.raw_response
                message = raw["choices"][0].get("message", {})
                if (event.finish_reason != "stop" or message.get("tool_calls") or message.get("refusal")
                        or raw.get("model") not in {item.requested_model, item.canonical_model}
                        or (raw.get("provider") and raw["provider"] != item.expected_provider)
                        or (raw.get("provider_endpoint") and raw["provider_endpoint"] != item.endpoint)):
                    raise ValueError("sanity response identity/status integrity check failed")
            if isinstance(event, JudgmentResult) and event.status == "success":
                from .evaluation import decode
                from .evaluation_schemas import Verdict
                item = next(r for r in manifest.schedule if r.request_key == event.request_key)
                parsed = Verdict.model_validate(strict_json(event.text))
                if parsed != event.verdict or decode(parsed.winner, item.a_variant) != (event.decoded, event.preference):
                    raise ValueError("judgment decoding integrity check failed")
            self.results[event.attempt_id] = event
        else:
            start = self.started.get(event.attempt_id)
            if not start or event.attempt_id in self.reconciled:
                raise ValueError("reconciliation requires one existing unreconciled attempt")
            result = self.results.get(event.attempt_id)
            if result and result.actual_usd is not None:
                raise ValueError("attempt already has a measured cost")
            if result is None and not event.confirm_no_usable_response:
                raise ValueError("pending attempt requires confirmation that no usable response was recovered")
            self.reconciled[event.attempt_id] = event

    def record(self, event):
        self.apply(event)
        append_event(self.root, event)

    def attempt_count(self, key):
        return sum(s.request_key == key for s in self.started.values())

    def latest_result(self, key):
        matches = [r for r in self.results.values() if r.request_key == key]
        return matches[-1] if matches else None

    def success(self, key):
        return next((r for r in self.results.values() if r.request_key == key and r.status == "success"), None)

    def costs(self, prior=Decimal("0"), stage=None):
        measured, reserved = Decimal("0"), Decimal("0")
        unknown, pending = [], []
        for start in self.started.values():
            if stage is not None and start.stage != stage:
                continue
            result = self.results.get(start.attempt_id)
            reconciled = self.reconciled.get(start.attempt_id)
            cost = reconciled.actual_usd if reconciled else (result.actual_usd if result else None)
            if cost is None:
                unknown.append(start.attempt_id)
                reserved += start.reservation_usd
            else:
                measured += cost
            if result is None and reconciled is None:
                pending.append(start.attempt_id)
        return {
            "measured_usd": measured, "prior_spend_usd": prior,
            "unresolved_reserved_usd": reserved, "accounted_usd": prior + measured + reserved,
            "unknown_cost_attempts": unknown, "pending_attempts": pending,
        }


def project_prior(root: Path, configured=None, create=False):
    path = root / "project.json"
    if path.exists():
        data = strict_json(path.read_text(encoding="utf-8"))
        if set(data) != {"schema_version", "prior_spend_usd"} or data["schema_version"] != 1:
            raise ValueError("invalid project budget baseline")
        from .schemas import decimal_value
        prior = decimal_value(data["prior_spend_usd"])
        if configured is not None and configured != prior:
            raise ValueError("prior spending differs from the saved project baseline")
        return prior
    if (root / "attempts.jsonl").exists():
        raise ValueError("project journal exists without its budget baseline")
    prior = configured if configured is not None else Decimal("0")
    if create:
        write_new(path, (canonical({"schema_version": 1, "prior_spend_usd": str(prior)}) + "\n").encode())
    return prior
