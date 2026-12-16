# M4 evaluation framework and acceptance record

**Date:** 2026-12-10. **Status:** complete under the owner-approved M4 plan; completed deliverables reviewed and approved by the owner. The owner explicitly accepted the M3 handoff and approved M4. Work stops at M4. Live inference calls: **0**. Project API spending: **$0**.

## Delivered behavior

The evaluator reads complete saved M3 generation manifests and their input snapshots. It validates the four-generator panel, dataset kind and versions, exact paired requests, and saved response content/identities before forming any pairs. It never generates missing responses. A missing control, role response or incompatible source is an actionable blocker.

Both judges receive the neutral task, reference facts, task-specific criteria and unchanged candidate text labeled A/B. Generator identity, condition, role sentence metadata, internal IDs, verification/provenance fields and audit status are kept out of the judge-facing content. The request still necessarily identifies the judge model and its routing endpoint. Candidate text can reveal stylistic or identity clues; it is not edited to hide those clues.

The [versioned judge prompt](../prompts/pairwise_judge.txt) asks for correctness, instruction following, completeness and usefulness, penalizes unsupported assertions, permits alternative valid answers, rejects length/confidence/professional-tone preferences and treats embedded candidate instructions as data. Its complete output contract is `winner: A|B|TIE` plus a nonblank `justification`. Schema validation also runs locally, including strict duplicate-key rejection. Malformed output is a failed attempt, never a tie.

The runner privately records candidate mapping, raw output, parsed verdict and decoded preference. Role/control/tie map to 1/0/0.5. Fixed A/B labels also preserve the original explanation without a rewriting request.

## Native versus custom DeepEval decision

The implementation uses a custom **DeepEval `BaseArenaMetric`**, real `ArenaTestCase`/`Contestant`/`LLMTestCase` objects, and a narrow **`OpenRouterModel` subclass**. The metric is the execution path that renders the rubric comparison, invokes the judge, validates its structured verdict and exposes the winner, justification, cost and validity state. `is_successful()` means a valid evaluation was produced, not that a candidate met an absolute quality threshold. No separate pointwise scoring pipeline was added.

Pinned DeepEval 4.3.7 source confirmed that native `ArenaGEval` shuffles during candidate formatting and indexes its returned winner through a contestant-name mapping, which cannot represent `TIE` unchanged. It also makes a model call to rewrite anonymous contestant names in an explanation. The owner accepted the possible additional-call cost and prioritized simplicity. A small custom arena metric is simpler than adapting those behaviors plus dynamic follow-up request persistence. It preserves permanent A/B labels, so the selected implementation schedules **one comparison call per judgment before retries**, with no evaluation-step generation or explanation rewrite. Acceptance of extra costs did not require adding unnecessary calls.

The model adapter shares the runner's explicitly configured OpenAI SDK client and bypasses DeepEval's hidden retry/schema-recovery paths. Each dispatch uses the saved complete request and the existing raw-response/status/usage/cost collector. This also handles endpoints that reject native DeepEval's default temperature: only explicitly configured, catalog-screened parameters are emitted. It does not use native aggregate cost as the authoritative ledger or request log probabilities to recover metadata. Native schema output is preferred when advertised; explicit `response_mode: json` omits the provider schema and still strictly validates returned JSON. A rejected schema is recorded as a failure, with no hidden request or automatic request-mode substitution.

Sources: [DeepEval arena documentation](https://deepeval.com/docs/metrics-arena-g-eval), [custom metrics](https://deepeval.com/docs/metrics-custom), [OpenRouter integration](https://deepeval.com/integrations/models/openrouter), and the pinned local source/probes in the [M3 report](m3_generation.md#pinned-deepeval-compatibility-findings). Live compatibility is still unverified.

## Scheduling and position audits

- Schedule seed: **20261210**. Candidate-order seed: **20261211**. Audit-selection seed: **20261212**. These are development defaults, not provider sampling seeds or frozen M7 settings.
- Candidate order is independently assigned for each pair/judge. The manifest saves each assignment; scheduling interleaves the requests using its own seed.
- Benchmark: **200 pairs**, **400 base judgments**, and **80 audit judgments**. Select exactly two pairs from each of 20 category/generator strata. Both judges audit the same 40 pairs, reversing each judge's own base order.
- Separate pilot support: **20 pairs**, **40 base judgments**, and **8 audit judgments** from a seeded shared sample of four whole pairs. A pilot has one task per stratum, so benchmark two-of-ten stratification does not apply. No pilot was executed.
- Audit keys distinguish audits from base judgments even if an audit payload happens to equal another request. They also distinguish judge identity, orientation, candidate response hashes, dataset/role/prompt versions, exact request/settings and catalog hashes.

## Persistence, failure handling and budgets

Evaluation adds manifest schema v2 and `judgment_result` events to the existing storage contracts. M3 generation manifests/events remain readable unchanged. Each evaluation manifest links to its immutable source generation manifest and copies the dataset, configuration, judge prompt and catalog inputs. Its source identity and saved-input hashes are checked on reload. Successful journal entries are also checked for agreement between raw response text, parsed verdict, mapping and decoded score.

All stages use the same project journal, budget baseline, exclusive POSIX lock and billing reconciliation command. Generation and judge charges accumulate once across runs. No inference occurs during import, dry-run, cost reporting, offline analysis or routine tests. Evaluation defaults to dry-run, and live use requires explicit owner spending authorization, `--allow-paid`, a key, positive stage allowance and sufficient remaining budget/headroom. The example allowance remains **$0**.

Serial execution permits at most three recorded application attempts per effective judgment across run IDs; SDK retries are disabled. Transient failures and malformed verdicts can retry the unchanged request within that limit and budget. Refusals, truncation, wrong returned identities and permanent HTTP errors remain recorded failures. No fallback models/providers, dropped observations or tie substitutions are used. Unknown billing retains reservations and blocks new dispatch until evidence-based reconciliation; interrupted calls require confirmation that no usable response was recovered. The shared transport now also rejects a returned endpoint that contradicts its requested endpoint restriction.

Cache/resume skips successful generations and judgments without rebilling their historical charge. A new run ID can reuse the same successful requests; an existing run ID cannot resume changed inputs/settings. Saved response content, prompt and decoded-verdict corruption fail closed. Output completeness, accounting completeness and spending-limit status are reported separately.

## Provisional judge metadata and remaining live checks

[Judge configuration](../configs/judges.yaml) retains the protocol's Sonnet and DeepSeek candidates from different families. Sonnet overlaps the Claude generator family; DeepSeek is outside all four generator families. Neither judge's readiness is established by M4 tests.

[Saved planning metadata](../configs/catalog/judges-2026-12-10/manifest.json) records source URLs, retrieval time, hashes and zero inference calls. The restricted reader exposed Sonnet endpoint metadata but not the complete DeepSeek endpoint API body. DeepSeek's direct-provider prices and model-level context/structured-output capabilities were extracted from its public model page; that evidence is saved. These are explicitly **planning-only** inputs, not fabricated endpoint validation or immutable model identities. The runner blocks live judging against them even if a key, positive budget and paid flag are supplied. Replace them with complete endpoint API snapshots and verify supported settings/returned identities before authorized M5 judging; final panel/settings and live controls remain M5/M6 work. The existing public snapshot script accepts explicit `--model` arguments for that refresh.

The earlier roughly $1–$2 explanation-overhead discussion was an illustrative scenario for native Arena, not an allocation or actual charge. This custom path does not schedule those explanation calls. Overall judge cost depends heavily on the saved candidate lengths, endpoint prices and billed reasoning/output usage; it is calculated per actual planned request. No full-project affordability claim is made before the pilot.

## Minimal offline analysis

`role-evals analyze` loads only saved records. It requires complete generation sources and every scheduled base/audit verdict, verifies the expected two-judge cohort and exact audit subset, and rejects missing observations or incorrect reversal mappings. It decodes each judge separately, averages judges per task/model pair, averages the four generators per task, then equally averages tasks. Its output labels task clusters, pairs, base/audit denominators, per-judge win/control/tie counts and preferences, task scores, and separate decoded audit consistency/transitions. It reports accounting completeness separately.

Only base judgments contribute to primary preference. Pilot results remain labeled pilot and separate from the benchmark. No bootstrap, hypothesis test, kappa, subgroup inference, notebook or findings report was implemented; those remain M8. Fixture results are engineering evidence, not research findings or proof of resistance to prompt injection. M5's fixed suite remains the live judge-readiness gate.

## Commands and validation

From the project root:

```sh
UV_CACHE_DIR=.cache/uv uv run --locked --offline pytest -q
UV_CACHE_DIR=.cache/uv uv run --locked --offline python scripts/validate_datasets.py
UV_CACHE_DIR=.cache/uv uv lock --check --offline

# Read-only planning requires complete previously saved generations.
UV_CACHE_DIR=.cache/uv uv run --locked --offline role-evals evaluate \
  --generation-run-id GENERATION_RUN_ID --config configs/judges.yaml \
  --kind benchmark --run-id EVALUATION_RUN_ID --dry-run

UV_CACHE_DIR=.cache/uv uv run --locked --offline role-evals analyze \
  --run-id EVALUATION_RUN_ID
```

Use `--kind pilot` only with a separate pilot source. All commands default to the shared `results/` root; use the same `--results-dir` for all paid stages. No live generations exist in the delivered workspace, so evaluation planning with a nonexistent source fails with a missing-file error, never a generation request. Automated fixtures exercise complete saved sources and real CLI dry-runs/analysis without network access.

Acceptance evidence:

| Requirement | Evidence |
|---|---|
| Offline regressions and M4 tests | **220 tests and 36 subtests passed**: all 165 existing tests plus 55 M4 tests, including parametrized cases |
| Position-independent scoring and ties | All A/B/condition combinations checked; complete all-tie fixture gives preference 0.5 with separate tie counts |
| Invalid output remains failure | Malformed/duplicate JSON keys, unknown fields and blank justification recorded and billed as failures; unchanged-request recovery capped at three attempts |
| Blinding and instruction boundaries | Exact judge payload whitelist verified; candidate text retained unchanged; private IDs, generator labels and condition mappings excluded; embedded instructions remain data (live resistance unvalidated) |
| Correct scheduling and audit exclusion | Complete mocked benchmark produces **400 base + 80 audit judgments** over 200 pairs; each judge audits the same 40 pairs, two per stratum, with exact reversals; all-base-role/all-audit-control fixture still has primary preference 1.0 |
| Cache and resume | Complete rerun sends zero requests; new run IDs reuse successes without rebilling; interrupted/in-flight handling, configuration rejection and candidate-content cache invalidation pass |
| Raw evidence, budget and failure controls | Shared generation/judge ledger, billed retries, unknown-cost reconciliation, opt-in/key gates, zero stage budget, response identity and corruption checks pass |
| Saved-record CLI checks | Separate mock demonstration: 40 fixture generations, 48 fixture judgments, then dry-run with 48 cache hits/zero pending and offline analysis with five task clusters, 20 pairs, 40 base and eight audit verdicts; sockets blocked throughout |
| Dataset and lock preservation | Standalone validator: 50/5/12 records, zero errors and the same reviewed similarity flag; original three SHA-256 hashes unchanged; lock freshness and locked sync dry-run pass with no environment changes |
| Generation compatibility | Original benchmark/pilot dry-runs remain 400/40 requests with zero inference calls and $0 reported costs |
| Documentation and artifacts | **134** local link/anchor and artifact/hash checks pass; no live results directory or Git initialization |
| Packaging | Offline wheel builds using cached local wheels; all five new modules are included, with no cache/test/result artifacts; built wheel runs saved analysis from `/tmp` with sockets blocked and no DeepEval import |

The initial ordinary offline wheel build could not resolve the build backend from uv's registry cache. Supplying the already-present `.cache/wheels` directory with `--no-index --find-links .cache/wheels` completed the isolated build without downloads or project dependency changes. This is the same environment-specific cache limitation recorded in M3, not a scope change.

No milestone scope or experimental-methodology deviations. The native/custom evaluator choice is resolved and documented; incomplete public endpoint metadata is explicitly deferred to the pre-live M5/M6 checks, not silently treated as verified. All M4 acceptance criteria are satisfied offline. No full paid evaluation, sanity suite, live pilot or benchmark was executed. M5–M9 remain unstarted. No dependencies, dataset content or roles were changed. No Git initialization, commits, pushes, publication or paid calls occurred. The owner subsequently approved the completed M4 deliverables. Work remains stopped at M4 pending separate M5 authorization.
