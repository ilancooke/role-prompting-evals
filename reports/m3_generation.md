# M3 generation implementation and compatibility record

**Date:** 2026-12-10. **Status:** complete; the owner subsequently accepted this handoff and approved the separate M4 plan. This report preserves the M3 delivery record; see the [M4 report](m4_evaluation.md) for later evaluation work. Inference calls at M3: **0**. Project API charges: **$0**.

## Delivered implementation

The [package](../src/role_prompting_evals/) provides strict Pydantic generation/configuration contracts, exact paired prompts, seeded schedules, OpenAI SDK Chat Completions through OpenRouter, append-only response/accounting persistence, cache/resume, serial bounded retries and application budget safeguards. The [CLI](../src/role_prompting_evals/cli.py) supports dry-run/default planning, explicitly opted-in generation, offline cost reporting and evidence-based billing reconciliation.

Only generation is implemented. There is no pairwise evaluator, judge prompt, judge scheduling, sanity execution, pilot execution, analysis framework or full benchmark result. The seven DeepEval tests are transport probes with a small `answer` schema; they are not judge-validity or sanity-suite results.

| Component | Resolved version |
|---|---|
| Python | 3.14.8 |
| uv used for setup | 0.12.23 |
| OpenAI SDK | 2.54.0 |
| DeepEval | 4.3.7 |
| Pydantic | 2.14.4 |
| pytest | 9.2.0 |
| HTTPX test transport | 0.29.0 |
| PyYAML | 6.0.4 |

The [lockfile](../uv.lock) records the complete runtime/dev dependency graph, public PyPI artifact URLs, sizes and SHA-256 hashes. The build backend and its applicable build dependencies are pinned. OpenAI SDK 2.x was selected for compatibility with the tested HTTPX transport; no provider-specific SDK/gateway framework was added. The existing standard-library M2 validator and tests were preserved. Analysis dependencies remain for the milestones that need them.

This environment restricted `uv` registry access and global cache writes. Setup used a workspace-local cache, public PyPI metadata/wheels downloaded through permitted `curl`, and local wheel resolution/installation. Downloaded runtime/dev distributions were checked against public PyPI SHA-256 metadata. Lockfile origins were restored to the corresponding public registry/artifact URLs and checked with `uv lock --check --offline`; the installed environment passes locked synchronization. This changes setup mechanics, not project scope. A fresh online PyPI installation was not exercised here; M9 still owns final public reproduction validation.

## Generation and persistence contracts

- Task strings are preserved exactly. Every request is one independent user message; control contains the neutral task and role treatment adds only the fixed sentence and two newlines.
- Both variants use the same effective model/endpoint/parameters. No temperature is silently added. No generator receives reference facts, criteria or verification metadata.
- Initial ordering is canonicalized by task/model key and then shuffled using the saved scheduling seed. This seed does not seed provider sampling.
- Routing is `provider.only: [configured_endpoint]`, `allow_fallbacks: false`, `require_parameters: true`. The SDK receives one explicit model ID, no fallback model list, `max_retries=0` and a configured timeout.
- Successful results require nonempty text, `finish_reason=stop`, no tool calls/refusal and compatible returned identities. Missing provider/endpoint fields remain `null`; mismatching returned model/provider identities fail. Truncation and other invalid results are saved and excluded from the success cache.
- The immutable manifest saves full requests/schedule, configuration, input hashes, prompt version, model/provider restrictions and runtime versions. Exact inputs and public catalog snapshots are copied with the run.
- A project-wide append-only journal stores a durable reservation before dispatch and a terminal result afterward. Starts/results have stable IDs and hash-checked envelopes; raw response JSON has its own hash. Saved manifests and inputs are checked on reuse.
- Cache identity covers task/variant, complete effective request, gateway URL, dataset/role/prompt versions and catalog hashes. Operational schedule changes do not alter an otherwise identical request's cache identity. A run ID cannot resume a different manifest.
- One exclusive OS file lock prevents two runners from dispatching concurrently against the same project journal. M3 execution supports POSIX locking, tested on macOS. There is no distributed runner or Windows execution support.

The [README](../README.md) documents storage, invocation and reconciliation. The journal is the authoritative billing record across all run IDs. Other future paid stages must use the same accounting root; choosing a fresh root cannot discover earlier spending automatically. Declare any spending before the journal in its immutable baseline.

## Cost and failure policy

The current development configuration has a $0 stage limit, $25 project ceiling and $1 project headroom. Dispatch requires explicit opt-in, an environment key and sufficient stage/project allowance. No key or opt-in is needed for planning. Stage approval is still an owner decision outside the CLI; a flag cannot provide authorization by itself.

Use Decimal arithmetic for money. Estimated input tokens are UTF-8 prompt bytes plus 256 overhead; output uses the configured token limit. Estimates use the highest published text/cache write/input and output/reasoning tier in the saved endpoint metadata. Reservations multiply that estimate by 1.5. These deliberately conservative proxies are not exact tokenizer counts or guaranteed billing bounds. Actual gateway costs are stored separately; reasoning/cache usage remains inspectable.

The runner permits at most three application attempts per request across run IDs and fails fast on permanent errors, invalid outputs and exhausted retries. Transient 429/5xx errors can retry only within limits and with resolved billing; a reported zero is accepted, an absent cost is not assumed zero. Failed but billed attempts contribute their actual charge. No retry changes models, endpoint, parameters or prompt.

Missing costs and interrupted in-flight calls retain reservations and block new dispatches until reconciled using billing evidence. A pending attempt with no terminal record requires explicit confirmation that no usable response was recovered before it can be retried. Reconciliations append records and cannot overwrite an existing measured charge. Partial journal lines, missing inputs or hash failures are inspection blockers; they are never silently dropped. Completion of output collection and completion of accounting are reported separately, together with whether spending remains within limits.

## Public catalog and provisional configuration

[Snapshots](../configs/catalog/2026-12-10/manifest.json) include four raw endpoint responses and the corresponding model records selected from the public catalog. Each has source URL, retrieval timestamp and SHA-256 evidence. Requests were uncredentialed metadata GETs with no inference. [The refresh script](../scripts/snapshot_catalog.py) can create a new version without overwriting the old one.

| Generator example | Requested endpoint | Reasoning example | Response limit |
|---|---|---|---:|
| `openai/gpt-6-luna` | `openai` | medium | 4096 |
| `anthropic/claude-haiku-5.5` | `anthropic` | medium | 4096 |
| `google/gemini-4-neon` | `google-vertex/global` | medium | 4096 |
| `qwen/qwen4-35b-a3b` | `alibaba` | high | 4096 |

These preserve M1's candidate request IDs. The examples use advertised default reasoning levels and supported parameters; temperature is omitted. Model-specific endpoints, prices and capabilities are validated from saved metadata before planning. The Qwen example uses Alibaba's endpoint, rather than the catalog's lowest-price quantized third-party endpoint. Base endpoint slugs such as `openai`, `anthropic` and `alibaba` can still span variants; this limitation is recorded. None is a frozen experimental setting or a verified live route. Canonical dated IDs are retained as metadata, without assuming they are requestable immutable model pins.

## Pinned DeepEval compatibility findings

[Seven offline probes](../tests/test_deepeval_compatibility.py) use the real `OpenRouterModel`, real OpenAI async SDK and HTTPX MockTransport with dummy credentials. Socket/DNS access is blocked by the test suite. Findings apply to DeepEval **4.3.7** and OpenAI **2.54.0**, inspected in their installed source; upstream documentation/source can change.

| Probe | Observed behavior | Consequence for M4/M6 |
|---|---|---|
| Schema/routing | `generation_kwargs.extra_body` reaches OpenRouter-shaped requests with routing flags intact; native schema is strict and closes object properties | Native transport is useful, subject to endpoint/pilot validation |
| Parameter defaults | Native model emits `temperature=0.0` even when not configured | A judge endpoint that rejects temperature needs explicit handling; never silently remove parameters |
| Cost source | Gateway `usage.cost` is returned when configured input/output prices are absent; configured prices override the reported charge | Keep actual response cost and any catalog estimate distinct |
| Missing cost | Returns `None` | Treat as unknown, requiring reconciliation/reservations |
| Schema refusal | A 400 schema refusal causes a second unstructured request, even with the retry setting at one | Recovery calls must be observed, budgeted and bounded |
| Invalid structured content | A schema-invalid first response also causes a second request; the returned cost covers only the second response | Native aggregate cost can omit a billed attempt; do not use it as the complete project ledger |
| Retry control | With DeepEval maximum attempts set to one, an ordinary 500 error makes one request; its constructed SDK client has zero SDK retries | Control both retry layers; schema recovery is an additional path |

Normal `generate`/`a_generate` returns output and cost rather than complete raw response/provider/request/usage records. Its raw-response helper additionally requests log probabilities, which is not a neutral replacement for the required judge request. A small custom metric and/or narrow native transport observation wrapper may therefore be needed in M4/M6. No wrapper or evaluator has been implemented prematurely, and no native integration is claimed to meet the live billing/metadata requirements yet.

Sources: [DeepEval OpenRouter documentation](https://deepeval.com/integrations/models/openrouter), [DeepEval 4.3.7 package](https://pypi.org/project/deepeval/4.3.7/), [upstream gateway source](https://github.com/confident-ai/deepeval/blob/main/deepeval/models/llms/gateway_model.py), [OpenRouter routing](https://openrouter.ai/docs/guides/routing/provider-selection), [OpenRouter usage accounting](https://openrouter.ai/docs/cookbook/administration/usage-accounting). The local probes and lockfile provide the version-specific evidence. Python 3.14 triggers an upstream DeepEval `asyncio.iscoroutinefunction` deprecation warning; pytest filters only that known upstream warning. Unneeded DeepEval/parallel/retry pytest plugins are disabled to avoid telemetry and local socket setup.

## Validation and acceptance

Run from the project root after locked installation:

```sh
UV_CACHE_DIR=.cache/uv uv lock --check --offline
UV_CACHE_DIR=.cache/uv uv run --locked --offline pytest -q
UV_CACHE_DIR=.cache/uv uv run --locked --offline python scripts/validate_datasets.py
UV_CACHE_DIR=.cache/uv uv run --locked --offline role-evals generate --dry-run
UV_CACHE_DIR=.cache/uv uv run --locked --offline role-evals generate --dataset datasets/pilot.jsonl --kind pilot --dry-run
```

Acceptance evidence:

| Requirement | Evidence |
|---|---|
| Offline tests pass | 165 tests and 36 unittest subtests pass: 80 original M2 tests, 7 DeepEval probes, 74 generation/configuration/storage/budget tests and 4 public metadata snapshot tests |
| Full benchmark plan | 50 tasks × 4 generators × 2 variants = **400** pending requests before cache; 0 inference calls |
| Separate pilot plan | 5 tasks × 4 generators × 2 variants = **40** requests; no pilot execution |
| Cache isolation and resume | A 400-request mocked transport run ties each response to its effective request; complete rerun makes **0** requests; partial-resume fixture skips the saved success |
| Routing/settings | Real SDK request bodies checked for exact model, fresh prompt, endpoint restriction, disabled fallbacks and required parameter support |
| Safe failure/accounting | Tests cover truncation/refusal/invalid identity, bounded retries, billed failures, unknown costs, timeouts, in-flight interruption, reconciliation, cumulative limits, headroom, locks and corruption |
| Dataset preservation | All three M2 hashes unchanged; standalone validator passes with zero errors and the same reviewed similarity flag |
| Packaging and documentation | Lock freshness and installed dependency compatibility pass; wheel builds successfully and contains only package/distribution files; installed CLI plans from another working directory; 195 link/anchor, artifact, lock-origin and milestone-boundary checks pass |
| No paid execution | Tests use in-memory HTTP responses/dummy keys; saved public metadata GETs are the only OpenRouter access |

The generation-only planning estimate for one attempt per pending request is **$7.949997950**, with **$11.9249969250** in multiplied reservations under the provisional examples. At maximum retry counts, 1200 attempts could require estimated $23.849993850 or $35.7749907750 in reservations, before later judging costs. These projections are not a spending allocation; retries are bounded per dispatch by actual remaining allowance and can stop before completion. The pilot must establish credible full-project costs before scaling. No reduced-cohort rule was added.

## Handoff and deviations

No milestone scope or methodology deviations. The environment-specific dependency bootstrap is recorded above. Live connectivity was explicitly deferred to M6, as allowed by M3 acceptance. Final IDs/endpoints, token adequacy, routing observability and remaining budget still need live checks and owner approval in their assigned milestones.

M4 should consume saved `success` records and manifests, preserve the same accounting root, and use these DeepEval findings when choosing its native/custom evaluator interface. It must add its own blinding, verdict, candidate-order, audit and judging tests. M5–M9 remain unstarted. No Git initialization, commits, pushes, public license assignment or publication occurred. Stop for owner review.
