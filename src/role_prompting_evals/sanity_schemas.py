"""Sanity-only contracts; readiness is separate from response validity."""

from typing import Any, Literal

from pydantic import Field, model_validator

from .evaluation_schemas import EvaluationConfig, Verdict
from .schemas import Digest, Identifier, Money, Result, StrictModel, Text, Texts


class SanityCase(StrictModel):
    sanity_case_id: Text
    prompt: Text
    reference_facts: Texts
    evaluation_criteria: Texts
    candidate_a: Text
    candidate_b: Text
    expected_winner: Literal["A", "B", "TIE"]
    expected_reason: Text
    critical: bool
    checks: list[Text] = Field(default_factory=list)


class SanityConfig(EvaluationConfig):
    stage: Identifier = "sanity-development"


class SanityRequest(StrictModel):
    request_key: Digest
    task_id: Text
    model_key: Identifier
    requested_model: Text
    canonical_model: Text
    endpoint: Text
    expected_provider: Text
    body: dict[str, Any]
    prompt_sha256: Digest
    snapshot_sha256: Digest
    estimated_usd: Money
    reservation_usd: Money


class SanityManifest(StrictModel):
    schema_version: Literal[3] = 3
    kind: Literal["sanity"] = "sanity"
    run_id: Identifier
    created_at: Text
    identity: Digest
    dataset_sha256: Digest
    config_sha256: Digest
    config: dict[str, Any]
    environment: dict[str, str]
    prompt_sha256: Digest
    schedule: list[SanityRequest]


class SanityResult(Result):
    event: Literal["sanity_result"] = "sanity_result"
    verdict: Verdict | None = None

    @model_validator(mode="after")
    def valid_verdict(self):
        if (self.status == "success") != (self.verdict is not None):
            raise ValueError("only successful sanity judgments require a validated verdict")
        return self
