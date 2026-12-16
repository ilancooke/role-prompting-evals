"""M4 pairwise contracts; generation v1 records remain readable unchanged."""

from typing import Annotated, Any, Literal

from pydantic import Field, model_validator

from .schemas import (
    Category, Digest, ExperimentConfig, Identifier, ModelConfig, Money, Result,
    StrictModel, Text,
)


class Verdict(StrictModel):
    winner: Literal["A", "B", "TIE"]
    justification: Text


class JudgeConfig(ModelConfig):
    family: Identifier
    response_mode: Literal["schema", "json"] = "schema"


class EvaluationConfig(ExperimentConfig):
    stage: Identifier = "evaluation-development"
    models: Annotated[list[JudgeConfig], Field(min_length=2, max_length=2)]
    prompt_path: Text = "../prompts/pairwise_judge.txt"
    prompt_version: Text = "pairwise-judge-v1"
    order_seed: int = 20261211
    audit_seed: int = 20261212

    @model_validator(mode="after")
    def distinct_families(self):
        if len({m.family for m in self.models}) != 2:
            raise ValueError("the fixed two judges must have different families")
        return self


class JudgmentRequest(StrictModel):
    request_key: Digest
    pair_id: Digest
    task_id: Text
    category: Category
    generator_key: Identifier
    model_key: Identifier  # Judge, never the generator.
    requested_model: Text
    canonical_model: Text
    endpoint: Text
    expected_provider: Text
    audit: bool
    a_variant: Literal["control", "role"]
    control_request_key: Digest
    role_request_key: Digest
    control_response_sha256: Digest
    role_response_sha256: Digest
    body: dict[str, Any]
    prompt_sha256: Digest
    snapshot_sha256: Digest
    estimated_usd: Money
    reservation_usd: Money


class EvaluationManifest(StrictModel):
    schema_version: Literal[2] = 2
    run_id: Identifier
    created_at: Text
    identity: Digest
    dataset_sha256: Digest
    config_sha256: Digest
    config: dict[str, Any]
    environment: dict[str, str]
    source_run_id: Identifier
    source_identity: Digest
    kind: Literal["benchmark", "pilot"]
    prompt_sha256: Digest
    schedule: list[JudgmentRequest]


class JudgmentResult(Result):
    event: Literal["judgment_result"] = "judgment_result"
    verdict: Verdict | None = None
    decoded: Literal["role", "control", "tie"] | None = None
    preference: Literal[0.0, 0.5, 1.0] | None = None

    @model_validator(mode="after")
    def valid_verdict(self):
        if self.status == "success":
            if self.verdict is None or self.decoded is None or self.preference is None:
                raise ValueError("successful judgment requires a validated and decoded verdict")
        elif any(v is not None for v in (self.verdict, self.decoded, self.preference)):
            raise ValueError("failed judgments cannot contain decoded verdicts")
        return self
