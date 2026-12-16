"""Strict input, configuration and generation record contracts (schema v1)."""

from decimal import Decimal, InvalidOperation
import re
from typing import Annotated, Any, Literal

from pydantic import (
    AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field, model_validator,
)


ROLES = {
    "software_architecture": "You are a senior software architect.",
    "math_tutoring": "You are an experienced math tutor.",
    "legal_reasoning": "You are a legal analyst.",
    "data_analysis": "You are a senior data scientist.",
    "code_review": "You are a senior software engineer.",
}
Category = Literal["software_architecture", "math_tutoring", "legal_reasoning", "data_analysis", "code_review"]
Variant = Literal["control", "role"]


def nonblank(value: str) -> str:
    if not value.strip():
        raise ValueError("must not be blank")
    return value


def decimal_value(value):
    if isinstance(value, bool) or not isinstance(value, (str, int, float, Decimal)):
        raise ValueError("expected a finite nonnegative dollar amount")
    try:
        result = Decimal(str(value))
    except InvalidOperation as exc:
        raise ValueError("invalid dollar amount") from exc
    if not result.is_finite() or result < 0:
        raise ValueError("expected a finite nonnegative dollar amount")
    return result


Text = Annotated[str, Field(min_length=1), AfterValidator(nonblank)]
Texts = Annotated[list[Text], Field(min_length=1)]
Money = Annotated[Decimal, BeforeValidator(decimal_value)]
Digest = Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
Identifier = Annotated[str, Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,79}$")]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class Task(StrictModel):
    test_case_id: Text
    category: Category
    role: Text
    prompt: Text
    reference_facts: Texts
    evaluation_criteria: Texts
    source: Text
    verification: Texts
    difficulty: Literal["easy", "medium", "hard"] | None = None

    @model_validator(mode="after")
    def consistent_task(self):
        if self.role != ROLES[self.category]:
            raise ValueError("role does not match category")
        if not re.fullmatch(rf"(?:pilot_)?{self.category}_[0-9]+", self.test_case_id):
            raise ValueError("task ID must match category and numeric suffix")
        if any(role.lower() in self.prompt.lower() for role in ROLES.values()):
            raise ValueError("neutral prompt contains an assigned role")
        if "difficulty" in self.model_fields_set and self.difficulty is None:
            raise ValueError("explicit difficulty must be easy, medium or hard")
        return self


class Parameters(StrictModel):
    max_tokens: Annotated[int, Field(ge=1)] = 4096
    temperature: Annotated[float, Field(ge=0, le=2, allow_inf_nan=False)] | None = None
    reasoning_effort: Literal["none", "minimal", "low", "medium", "high", "xhigh", "max"] | None = None


class ModelConfig(StrictModel):
    key: Identifier
    family: Literal["gpt", "claude", "gemini", "qwen"]
    model_id: Annotated[str, Field(pattern=r"^[a-zA-Z0-9_.-]+/[a-zA-Z0-9_.:-]+$")]
    endpoint: Annotated[str, Field(pattern=r"^[a-zA-Z0-9_./-]+$")]
    endpoint_snapshot: Text
    parameters: Parameters = Field(default_factory=Parameters)


class BudgetConfig(StrictModel):
    project_limit_usd: Money = Decimal("25")
    stage_limit_usd: Money = Decimal("0")
    prior_spend_usd: Money = Decimal("0")
    headroom_usd: Money = Decimal("1")
    reservation_multiplier: Annotated[float, Field(ge=1.0, allow_inf_nan=False)] = 1.5

    @model_validator(mode="after")
    def limits(self):
        if self.project_limit_usd > 25:
            raise ValueError("project limit cannot exceed the $25 roadmap ceiling")
        if self.stage_limit_usd > self.project_limit_usd:
            raise ValueError("stage limit cannot exceed project limit")
        return self


class ExperimentConfig(StrictModel):
    schema_version: Literal[1] = 1
    status: Literal["provisional", "frozen"] = "provisional"
    dataset_version: Text = "0.1"
    role_version: Text = "0.1"
    stage: Identifier = "generation-development"
    seed: int = 20261210
    max_attempts: Annotated[int, Field(ge=1, le=3)] = 3
    timeout_seconds: Annotated[float, Field(gt=0, le=300, allow_inf_nan=False)] = 60.0
    retry_delay_seconds: Annotated[float, Field(ge=0, le=30, allow_inf_nan=False)] = 1.0
    budget: BudgetConfig = Field(default_factory=BudgetConfig)
    models: Annotated[list[ModelConfig], Field(min_length=1)]

    @model_validator(mode="after")
    def unique_models(self):
        if len({m.key for m in self.models}) != len(self.models):
            raise ValueError("model keys must be unique")
        if len({(m.model_id, m.endpoint) for m in self.models}) != len(self.models):
            raise ValueError("duplicate model/endpoint")
        return self


class PlannedRequest(StrictModel):
    request_key: Digest
    task_id: Text
    category: Category
    variant: Variant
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


class Manifest(StrictModel):
    schema_version: Literal[1] = 1
    run_id: Identifier
    created_at: Text
    identity: Digest
    dataset_sha256: Digest
    config_sha256: Digest
    config: dict[str, Any]
    environment: dict[str, str]
    schedule: list[PlannedRequest]


class Started(StrictModel):
    event: Literal["started"] = "started"
    attempt_id: Text
    run_id: Identifier
    stage: Identifier
    request_key: Digest
    attempt_number: Annotated[int, Field(ge=1)]
    started_at: Text
    reservation_usd: Money


class Result(StrictModel):
    event: Literal["result"] = "result"
    attempt_id: Text
    run_id: Identifier
    request_key: Digest
    ended_at: Text
    latency_seconds: Annotated[float, Field(ge=0, allow_inf_nan=False)]
    status: Literal["success", "truncated", "refused", "invalid", "error"]
    retryable: bool
    response_id: str | None = None
    http_request_id: str | None = None
    returned_model: str | None = None
    returned_provider: str | None = None
    returned_endpoint: str | None = None
    text: str | None = None
    finish_reason: str | None = None
    usage: dict[str, Any] | None = None
    actual_usd: Money | None = None
    estimated_usd: Money
    raw_response: dict[str, Any] | None = None
    response_sha256: Digest | None = None
    error_type: str | None = None
    error_message: str | None = None
    http_status: int | None = None

    @model_validator(mode="after")
    def valid_success(self):
        if self.status == "success" and (
            not self.text or not self.text.strip() or self.finish_reason != "stop"
            or not self.raw_response or not self.response_sha256
        ):
            raise ValueError("success requires nonempty text, stop and a raw response hash")
        return self


class Reconciliation(StrictModel):
    event: Literal["reconciliation"] = "reconciliation"
    attempt_id: Text
    actual_usd: Money
    note: Text
    recorded_at: Text
    confirm_no_usable_response: bool = False
