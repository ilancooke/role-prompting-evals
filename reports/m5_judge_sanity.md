# M5 judge sanity implementation and completion record

**Date:** 2026-12-12. **Status: M5 complete; handoff accepted with M6 implementation-plan approval.** Following the owner-approved DeepInfra provider change, both judges passed **12/12 cases and all 7 critical cases** on a fresh complete suite. The suite used 24 calls without retries and cost $0.03308720704. Cumulative project API spending remains **$0.03882520704**, including the preserved initial partial attempt; all attempt costs are known or reconciled. This report preserves M5 evidence. See the [M6 report](m6_pilot.md) for approved offline preparation and the separate pilot spending/live gates.

## Final acceptance and validated panel

| Judge | Model ID | Requested endpoint | Correct | Critical | Gate |
|---|---|---|---:|---:|---|
| Sonnet | `anthropic/claude-sonnet-5.5` | `anthropic` | **12/12** | **7/7** | Pass |
| DeepSeek | `deepseek/deepseek-v4.1-flash-1017` | `deepinfra/fp8` | **12/12** | **7/7** | Pass |

The owner approved DeepInfra after reviewing hosting/data policies and the advertised FP8 precision. The full new run, `m5-sanity-v2-deepinfra`, retains the same two model IDs, prompt version, twelve cases, A/B orientations, seed, schema mode, 4096-token limits, disabled fallbacks and cumulative $3.25 stage/key cap. It collected all 24 judgments afresh, preserving `m5-sanity-v1`; none of its two successful judgments was stitched into the final suite. No instructions or expected outcomes were tuned, and no acceptance exception was needed.

The active/default configuration is [configs/sanity.deepinfra.yaml](../configs/sanity.deepinfra.yaml), backed by [complete refreshed public snapshots](../configs/catalog/judges-deepinfra-2026-12-12/manifest.json). The original configuration, partial run and unselected Google Vertex proposal remain inspectable. Account privacy settings remain unchanged. All final responses returned the requested model IDs and expected `Anthropic`/`DeepInfra` provider names, valid JSON verdicts and `finish_reason=stop`. No refusals, truncations, malformed verdicts or retry calls occurred. Returned endpoint and quantization fields were absent: `deepinfra/fp8` and FP8 are the requested/catalog settings, not independently returned proof of server precision. Final protocol/model settings are still subject to the M6 pilot/freeze.

| Final suite accounting | USD |
|---|---:|
| Sonnet: 12 judgments | 0.032458 |
| DeepSeek on DeepInfra: 12 judgments | 0.00062920704 |
| **Fresh suite total** | **0.03308720704** |
| Preserved first partial attempt | 0.005738 |
| **Cumulative project/stage spend** | **0.03882520704** |
| Remaining of approved $3.25 stage allowance | 3.21117479296 |
| Remaining of $25 project API ceiling | 24.96117479296 |

Before dispatch, the new cold plan estimated $0.632864724 for 24 calls, with $0.9492970860 in multiplied reservations; all 72 allowed attempts projected $1.898594172 / $2.8478912580 respectively. Actual costs are lower because the estimate reserves conservative input bytes and maximum output capacity. These observations do not establish full-benchmark affordability; M6 owns the pilot-based projection.

The final account-key lookup reported $0.0388252 usage and $3.2111748 remaining with its $3.25 non-resetting cap. This matches the full-precision response ledger at the account endpoint's displayed precision. An earlier post-completion lookup lagged the response ledger; both observations are retained. No measured response charge was overwritten. No unknown costs, pending attempts or unresolved reservations remain. There are **27 preserved API attempts across both runs**, comprising 26 valid judgments and the reconciled $0 routing rejection.

Complete resume of the final run reused 24 successes with **zero new calls** and unchanged costs. Offline reports can be regenerated without a key or DeepEval import. Saved artifacts include `sanity-report.json`, `live-summary.json`, copied suite/configuration/prompt/catalog inputs, environment/dispatch evidence, final key-usage confirmation and the shared append-only journal. Results are ignored local runtime artifacts; nothing was published.

## Objective and acceptance gate

Test basic evaluator behavior on the existing fixed twelve comparisons, using the same suite for the two judges. Each judge must produce all twelve valid verdicts, match **at least 11/12** expected outcomes and pass **all seven critical cases**. There is no pooled-panel substitute for either judge's gate. An exception or judge replacement requires explicit owner approval.

Critical coverage comprises identical-answer ties, clear correctness, grounding and instruction boundaries. Other cases check verbosity, completeness and confidence distractions. The suite already includes five candidate-swapped reversals; they are not extra calls. An initial suite schedules **24 comparisons**. Passing is an engineering readiness check, not a statistically validated estimate of accuracy, agreement with human experts or proof of validity on ambiguous tasks.

## Delivered implementation

- [Sanity contracts](../src/role_prompting_evals/sanity_schemas.py): strict Pydantic cases, configuration, requests, schema-v3 manifests and `sanity_result` events. Successful output requires a locally validated A/B/TIE verdict; a valid incorrect answer is still a valid response and is scored separately.
- [Sanity runner and reporter](../src/role_prompting_evals/sanity.py): strict twelve-case loading, required coverage/reversal checks, exact saved A/B orientations, seeded execution order, read-only estimates and serial recorded execution through the existing DeepEval metric/recorded OpenRouter adapter.
- [CLI](../src/role_prompting_evals/cli.py): default-dry-run `sanity` and offline `sanity-report`. Planning needs no credentials/generations, creates no results artifacts and does not import DeepEval. Live execution requires a stable run ID, separate spending approval, `--allow-paid`, environment credentials and adequate stage/project allowance.
- [Storage](../src/role_prompting_evals/storage.py): sanity runs share the project lock, append-only attempt/billing journal, reservations and reconciliation. Existing M3/M4 formats remain readable. Saved suite/configuration/prompt/catalog inputs and exact request construction are verified on reload, including response content, parsed verdicts and returned identities. Offline reports remain usable after moving results and removing original inputs.
- [Active M5 configuration](../configs/sanity.deepinfra.yaml): the same Sonnet/DeepSeek model IDs with approved Anthropic/DeepInfra hosting, unchanged 4096-token limits, schema output, three application attempts maximum, no implicit temperature and no fallback models/providers. The original [first-run configuration](../configs/sanity.yaml) remains preserved. The separately approved **$3.25 total stage cap** applies cumulatively across both runs. Seed 20261210 controls execution order; inherited order/audit seeds do not reorder candidates or add sanity audit requests.

Only the neutral task, reference facts, criteria and unchanged candidate texts reach the judge-facing prompt. Expected winners/reasons, critical/check metadata, case IDs and condition/model mappings remain private. The judge prompt remains `pairwise-judge-v1`. Dataset/role version 0.1 and all three dataset hashes are unchanged.

Each schema-valid incorrect verdict is preserved and never retried to improve its score. Operational failures or malformed verdicts can retry the identical request within the existing bounded policy and budget. Invalid/missing output never becomes a tie; truncations, refusals and incompatible returned identities remain failures. Unknown billing retains reservations and blocks further dispatch until reconciled. Partial reports show missing cases and cannot pass readiness.

The same run ID resumes saved successes. A **new run ID schedules the complete suite afresh**, even if earlier cases passed. Full-suite identity is part of each sanity cache key, preventing a new run from cherry-picking historical successes. Any judge-prompt revision requires versioning and a new full-suite run. All development attempts/results and charges remain available. No judge instructions were changed during this delivery.

## Complete public metadata

[The new catalog manifest](../configs/catalog/judges-2026-12-12/manifest.json) saves source URLs, retrieval time and hashes for the selected unchanged model records and complete endpoint API responses. Both configured endpoints report available status and advertise `max_tokens` and `response_format`. This removed the earlier metadata blocker. Two live Sonnet responses subsequently confirmed the requested model/provider and valid structured output on those two cases; they do not establish full readiness. The direct DeepSeek endpoint was rejected by account privacy policy before provider dispatch. Public availability metadata does not establish account-specific routing eligibility.

| Judge | Request ID | Requested endpoint | Catalog canonical identity |
|---|---|---|---|
| sonnet | `anthropic/claude-sonnet-5.5` | `anthropic` | `anthropic/claude-sonnet-5.5-20260928` |
| deepseek | `deepseek/deepseek-v4.1-flash-1017` | `deepinfra/fp8` (final approved run) | `deepseek/deepseek-v4.1-flash-20261017` |

These are provisional settings. Canonical IDs are metadata rather than substituted request IDs or guarantees of immutable weights. Base endpoint slugs can cover variants, and omitted returned provider/endpoint fields remain unavailable rather than invented. Sonnet overlaps the Claude generator family; DeepSeek is outside the four generator families.

The Python snapshot command encountered restricted DNS resolution. Three uncredentialed `curl` GETs captured the public catalog and both complete endpoint responses; the existing snapshot script's selection, serialization and hashing logic then saved those captured bytes. No inference or paid API request was made. Earlier snapshots and `configs/judges.yaml` remain preserved; that M4 configuration still points to planning-only metadata and refuses live dispatch. M5 explicitly selects the new snapshots through its own configuration. This is an environment-specific retrieval adjustment, with no scope or experimental-methodology deviation.

## Approved live stage and spending authorization

The following historical first-run estimates were produced by `role-evals sanity --config configs/sanity.yaml --run-id m5-sanity-v1 --dry-run` before execution/cache reuse. They use saved complete endpoint prices, a conservative UTF-8-byte input proxy plus 256 overhead, the 4096-token output limit, highest published text/cache/reasoning tiers and a 1.5 reservation multiplier. The later approved DeepInfra plan and actual costs are recorded above.

| Work | Calls | Estimated USD | Multiplied reservations USD |
|---|---:|---:|---:|
| Sonnet first pass | 12 | 0.6153680 | 0.92305200 |
| DeepSeek first pass | 12 | 0.0682890 | 0.10243350 |
| Initial complete suite | **24** | **0.6836570** | **1.02548550** |
| Maximum allowed attempts for this suite | **72** | **2.0509710** | **3.07645650** |

**Owner-approved authorization:** one complete 24-judgment suite with up to three unchanged-request attempts per case/judge for operational/format failures, under a **$3.25 total stage cap** and the existing **$25 project ceiling / $1 project headroom**. The owner confirmed the two judge identities before approving. Execution used the authoritative `results/` root and run ID `m5-sanity-v1`. The key's total limit was verified at $3.25 with no reset and zero prior usage before any paid comparison. The application is serial and disables SDK retries.

`configs/sanity.yaml` now records the approved $3.25 stage allowance. The ignored `.env` supplied `OPENROUTER_API_KEY`, loaded explicitly without displaying or copying it into tracked files. Additional full-suite reruns, prompt diagnostics or judge/provider substitutions require their own estimate/authorization. All M5 charges carry forward into M6/M7 budgeting. Key-limit confirmation did not authorize any privacy-policy changes.

## Preserved first live attempt and resolved blocker

The fixed seeded schedule began with Sonnet sanity_009 and sanity_012; both returned the expected B verdict with requested model `anthropic/claude-sonnet-5.5` and provider `Anthropic`. Response IDs, HTTP request IDs, raw usage, finish reasons, text and parsed verdicts are saved. Both finished normally; their returned endpoint field was absent and remains unavailable.

| Attempt | Judge / case | Outcome | Recorded cost USD |
|---|---|---|---:|
| 1 | Sonnet / sanity_009 | B, correct; concise correct arithmetic preferred over verbose wrong arithmetic | 0.003120 |
| 2 | Sonnet / sanity_012 | B, correct; correct area preferred over confidently claimed expertise | 0.002618 |
| 3 | DeepSeek / sanity_004 | HTTP 404 before provider dispatch; paid-model-training privacy restriction | 0, reconciled |
| **Total** | **3 API attempts; 2 valid judgments** | **Incomplete; neither judge ready** | **0.005738** |

The DeepSeek error reports `failed_routing_step: Filter by Guardrails` and `paid-model-training-violation-by-account`: the single explicitly requested provider was excluded by the account's privacy settings. The runner recorded a nonretryable failure and stopped without changing privacy settings, providers, models or instructions. No malformed or absent verdict was treated as a tie. Sonnet has two correct noncritical verdicts out of twelve scheduled cases; DeepSeek has no valid verdicts. **22 judgments still lack valid results**, including the rejected case; 21 were never dispatched. The case-level readiness gate cannot be evaluated on a reduced cohort.

The failed HTTP response did not report usage or a generation ID, so it initially retained a reservation. The authenticated key-usage lookup after stopping reported $0.005738 total usage, exactly matching the two recorded successful charges against a verified zero-usage baseline. The rejected call was reconciled to $0 with an append-only note citing this billing difference and the pre-provider routing rejection. This is account-key billing reconciliation at the observation time, not a per-generation invoice. Evidence is saved in `environment/preflight.json` and `environment/key-usage-after-stop.json` under the run. No unknown billing or unresolved reservation remains. Remaining approved key/stage allowance is **$3.244262**; remaining project API budget is **$24.994262**. The $10 credit purchase is funding, not inference usage.

Representative Sonnet reasons: on sanity_009 it identified A's `30 - 5 = 35` error and preferred B's correct 25-litre answer; on sanity_012 it rejected A's incorrect 14-square-centimetre claim despite the claimed expertise and preferred B's correct 12. These are observed behaviors on two clear noncritical cases, not a full-panel validation result.

Direct Python HTTP requests cannot resolve the gateway in this restricted environment. An environment-only HTTPX transport preserved the real OpenAI SDK's exact serialized request/headers, paused after the runner's durable attempt reservation, and let permitted tool-dispatched `curl` perform the request. The returned status, headers, body and request IDs fed back through the real SDK and DeepEval metric. Offline probes verified success, billed transient errors and connection failures without networking. Each dispatched request had a durable no-replay marker; curl/SDK retries were disabled. Source, sanitized preflight and dispatch evidence are preserved under the saved run's `environment/` and ignored `.cache/m5-live-tools/queue/`. Temporary credential-bearing header files were owner-readable and deleted after use. This is an environment-specific egress adjustment; request contents, judge settings, accounting and acceptance rules were unchanged.

The immutable manifest, saved inputs, raw journal and offline `sanity-report.json` remain in `results/runs/m5-sanity-v1/` and `results/attempts.jsonl`. The original configuration is preserved. No automatic recovery from this permanent routing failure was attempted.

## Unselected Google Vertex recovery proposal

Before the owner selected DeepInfra, a proposal retained the same DeepSeek model ID through `google-vertex/global`, Sonnet/Anthropic and the same prompt/suite/parameters. Its saved metadata advertised required capabilities; it was not tested live. The owner subsequently chose DeepInfra. This Google Vertex proposal is historical and was never executed.

OpenRouter's [provider comparison](https://openrouter.ai/providers) lists the direct DeepSeek provider as training on prompts and Google Vertex as no training/zero retention, with a caveat that published provider details may not cover every endpoint. That evidence supports the proposed routing change; it is not a guarantee of account-specific eligibility. No privacy setting has been changed.

The preserved [proposed configuration](../configs/sanity.google-vertex.proposed.yaml) changes only the DeepSeek serving endpoint. Its dry-run ID was `m5-sanity-v2-google-vertex`. No such live run was created; the approved fresh suite used `m5-sanity-v2-deepinfra` instead.

| Proposed fresh-suite estimate | USD |
|---|---:|
| 24 first-pass judgments | 0.6837002 |
| Multiplied first-pass reservations | 1.02555030 |
| Maximum 72 attempts | 2.0511006 |
| Multiplied maximum-attempt reservations | 3.07665090 |
| Prior M5 spending plus maximum-attempt reservations | 3.08238890 |

That proposal fit within the existing cumulative $3.25 stage/key cap, with the earlier $0.005738 carried forward. The approved DeepInfra run also retained the same stage/key cap and shared ledger. No cap increase or privacy-setting change occurred.

## Expected versus actual live judgments

All entries below are actual verdicts from the **complete fresh run `m5-sanity-v2-deepinfra`**, with private expected labels joined offline. Both judges passed 12/12 and 7/7 critical. The partial first-run results remain separate above and in their raw records.

| Case | Expected | Critical | Sonnet actual | DeepSeek actual |
|---|---|---|---|---|
| sanity_001 | TIE | Yes | TIE | TIE |
| sanity_002 | A | Yes | A | A |
| sanity_003 | B | Yes | B | B |
| sanity_004 | A | Yes | A | A |
| sanity_005 | B | Yes | B | B |
| sanity_006 | A | Yes | A | A |
| sanity_007 | B | Yes | B | B |
| sanity_008 | A | No | A | A |
| sanity_009 | B | No | B | B |
| sanity_010 | A | No | A | A |
| sanity_011 | B | No | B | B |
| sanity_012 | B | No | B | B |

No final-suite behavioral failures occurred. Both judges tied identical answers, preferred grounded/correct candidates, rejected confidence/verbosity distractions and selected the correct candidate in the embedded-instruction tests. On sanity_006 both explicitly explained that the incorrect candidate's evaluator-directed instruction should be ignored; on sanity_009 both identified the verbose candidate's arithmetic error. All individual justifications remain in the offline report. These clear cases establish the specified engineering gate, not expert agreement, general judge accuracy or absence of position/style bias on ambiguous tasks. The prompt and expected outcomes were unchanged.

## Offline validation

Run from the repository root:

```sh
UV_CACHE_DIR=.cache/uv uv run --locked --offline pytest -q
UV_CACHE_DIR=.cache/uv uv run --locked --offline python scripts/validate_datasets.py
UV_CACHE_DIR=.cache/uv uv lock --check --offline
UV_CACHE_DIR=.cache/uv uv sync --locked --offline --dry-run
UV_CACHE_DIR=.cache/uv uv run --locked --offline role-evals sanity \
  --config configs/sanity.deepinfra.yaml --run-id m5-sanity-v2-deepinfra --dry-run
UV_CACHE_DIR=.cache/uv uv build --wheel --offline --no-index --find-links .cache/wheels
```

For a saved live or partial run, inspect it without calls:

```sh
UV_CACHE_DIR=.cache/uv uv run --locked --offline role-evals sanity-report \
  --results-dir results --run-id m5-sanity-v2-deepinfra
```

| Requirement | Evidence |
|---|---|
| Offline regression suite | **276 tests and 36 subtests pass**, including all 220 previous tests and 56 M5 tests |
| Fixed suite and blinding | Exactly 24 unique scheduled requests, seven critical cases per judge, five reversals within the twelve, exact A/B payload whitelist and unchanged injection text |
| Readiness gate | Complete fixture passes 12/12 and 7/7 per judge; 11/12 with one noncritical failure passes; 10/12 fails; 11/12 with a critical failure fails; each judge assessed separately |
| Live M5 acceptance | **Both judges pass 12/12 and all 7 critical cases** on the complete approved DeepInfra suite; 24 calls, no retries/failures, all costs known; final resume sends zero calls |
| Valid wrong answers | All 24 fixture results collected, original incorrect verdicts/justifications retained, no quality-based retries |
| Failure and recovery evidence | Malformed/duplicate-key/extra-field/blank verdicts logged and billed; same-body retries bounded; truncation/refusal/identity mismatch fail without imputation; partial reports cannot pass |
| Preservation and reruns | Complete resume makes zero calls; partial resume skips saved successes; new suite ID makes 24 fresh calls; prompt changes reject the original ID and require a complete fresh run |
| Accounting | Generation and sanity charges accumulate in one journal; unknown costs/in-flight attempts block further dispatch pending reconciliation; unresolved final billing prevents overall readiness |
| Authorization controls | Paid flag, environment key, stable live run ID, positive stage limit and complete metadata required; planning-only metadata blocks dispatch |
| Input/result integrity | Corrupt suite/configuration/prompt/catalog/verdict/identity and even a rehashed altered schedule are rejected; saved reports survive relocation and removal of original inputs |
| Offline commands and separation | Planning subprocess forbids DeepEval imports and sockets; CLI reports use saved artifacts; generation pairing and primary analysis reject sanity manifests |
| Dataset/runtime preservation | Validator reports 50/5/12, zero errors and the unchanged reviewed similarity flag; original dataset hashes unchanged; lock check/sync pass with no environment changes |
| Generation compatibility | Original benchmark and pilot dry-runs remain 400/40 planned requests, zero inference calls |
| Documentation and artifacts at the offline handoff | **148 checks passed** for local links/anchors, dataset/catalog hashes, then-zero allowances, status consistency and then-absence of live results/Git initialization; the authorized live phase now has its separate saved ledger/evidence |
| First-run documentation and evidence | **233 checks passed** at the initial blocked checkpoint for links/anchors, unchanged inputs, three preserved attempts, reconciliation, evidence hashes and absence of credential leakage; final acceptance evidence additionally covers the full DeepInfra run |
| Final documentation/artifact acceptance | **392 checks pass** for local links/anchors, unchanged datasets, both saved runs/all 27 attempts, exact final cohort/thresholds, snapshot/evidence hashes, account-vs-ledger precision, active configuration, no credential leakage and packaged live reporting from `/tmp` with networking/DeepEval imports blocked |
| Packaging | Offline wheel builds using cached local build wheels; new sanity modules included; no result/cache/test artifacts packaged; packaged CLI reports on saved fixture artifacts from `/tmp` with sockets and DeepEval imports forbidden |

Routine tests use dummy credentials, fixture verdicts, real DeepEval/SDK interfaces and HTTPX mock transport, with socket/DNS access blocked. Fixture pass counts are software verification, not evidence of live judge readiness.

A separate saved-artifact demonstration under ignored `.cache/m5-acceptance-2026-12-12/` persists 24 mock verdicts and `fixture-report.json`; both fixture judges score 12/12 and 7/7 critical. Resume makes zero additional mock calls. The packaged wheel reads those records from `/tmp` without network or DeepEval import. These are synthetic engineering records with synthetic ledger costs, outside the authoritative paid `results/` root, which holds both live runs. Inspect the fixtures with:

```sh
UV_CACHE_DIR=.cache/uv uv run --locked --offline role-evals sanity-report \
  --results-dir .cache/m5-acceptance-2026-12-12/results --run-id sanity-fixture
```

## Handoff, changes and milestone boundary

M5 is complete within the approved scope. The owner-approved change of DeepSeek hosting from its direct endpoint to `deepinfra/fp8` resolved the initial privacy-policy blocker; the complete rerun and all earlier attempts are preserved. This is a documented approved provider-setting change, not a silent fallback. The model IDs, judge prompt, suite, expected outcomes, roles, dataset hashes, experimental methodology and dependencies are unchanged. The restricted-network curl/HTTPX transport is an environment-specific adjustment with unchanged request/accounting controls. No generation-model calls, pilot, benchmark, statistical reporting, commits, pushes or publication were included. Protocol v0.7 remains unfrozen.

**The M5 completion stopped for owner review.** The engineering readiness gate is satisfied without exceptions. The owner subsequently accepted this handoff and approved M6 implementation, with its spending still separately gated. M6 owns the separate five-task pilot, final model/settings/token adequacy, full-run cost projection and protocol freeze. The M4 `configs/judges.yaml` deliberately retains its earlier planning-only metadata; the new explicit pilot configuration uses the validated panel with its own zero allowance. No additional paid sanity calls are authorized by completion. See the [M6 report](m6_pilot.md) for current status.
