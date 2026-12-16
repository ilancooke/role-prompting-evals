# M6 pilot, final profile and owner-review handoff

**Current revision complete:** Sol/Sonnet/Neon/Qwen generators and Opus/DeepSeek judges have completed separately approved sanity/pilot revalidation. See [the current M6 handoff](m6_model_revision.md). Results below describe the earlier panel; final protocol freeze and M7 authorization still require owner review.

**Date:** 2026-12-13. **Previous-panel status:** implementation, live pilot, sanity revalidation and offline analysis complete. **Current M6 status:** revised-panel revalidation is complete; final owner freeze review remains. The protocol is not frozen until that review, and M7 execution/spending remain unauthorized. No commits, pushes or publication.

The final cohort contains **40 valid generations, 20 response pairs, 40 base judgments and eight reversed judgments**, over the five separate pilot tasks. Final sanity run `m6-sanity-low-panel-v1` gives **both judges 12/12 correct and all 7 critical cases passed**. Generation, judging and sanity each resume with **zero new calls**. All paid records and prior development attempts remain in the authoritative `results/` journal.

## Final profile and reproducible commands

| Purpose | Configuration | Saved run |
|---|---|---|
| Generation | [generation.pilot-v5.yaml](../configs/generation.pilot-v5.yaml) | `m6-pilot-generation-v5` |
| Judging | [judges.pilot-v3.yaml](../configs/judges.pilot-v3.yaml) | `m6-pilot-evaluation-v7` |
| Final sanity | [sanity.m6-low.yaml](../configs/sanity.m6-low.yaml) | `m6-sanity-low-panel-v1` |

| Model role | Requested model | Pinned route | Reasoning setting | Token ceiling |
|---|---|---|---|---:|
| GPT generator | `openai/gpt-6-luna` | `openai` | medium | 16384 |
| Claude generator | `anthropic/claude-haiku-5.5` | `anthropic` | medium | 16384 |
| Gemini generator | `google/gemini-4-neon` | `google-vertex/global` | medium | 16384 |
| Qwen generator | `qwen/qwen4-35b-a3b` | `alibaba` | high | 16384 |
| Sonnet judge | `anthropic/claude-sonnet-5.5` | `anthropic` | omitted | 16384 |
| DeepSeek judge | `deepseek/deepseek-v4.1-flash-1017` | `deepinfra/fp8` | **explicit low** | 16384 |

The owner requested the higher common ceiling and separately approved DeepSeek low reasoning and complete sanity revalidation. DeepSeek's saved catalog advertises `max`, `high`, `low`, `none`, and default `high`; **medium is not advertised**. Low is an effort setting, not a fixed numeric reasoning budget. All other inference settings are unchanged, temperature remains omitted, and both conditions have identical settings within every pair. No model IDs, serving routes, prompts, datasets, roles or dependencies changed.

The [complete fresh snapshot](../configs/catalog/m6-2026-12-13/manifest.json) preserves all six catalog/endpoint records. The earlier DNS restriction cleared on December 13; selected model identities, route support and prices matched the preserved proposal. Requests pin the configured provider, disable fallbacks and require parameter support. All accepted responses returned compatible model/provider identities and normal stop reasons. Returned endpoint/precision fields were unavailable: FP8 remains an advertised/requested route restriction, not independently measured server precision. Alias/canonical-ID limitations remain disclosed.

Inspect the completed work without credentials or networking:

```sh
UV_CACHE_DIR=.cache/uv uv run --locked --offline role-evals pilot-report \
  --run-id m6-pilot-evaluation-v7

UV_CACHE_DIR=.cache/uv uv run --locked --offline role-evals analyze \
  --run-id m6-pilot-evaluation-v7

UV_CACHE_DIR=.cache/uv uv run --locked --offline role-evals sanity-report \
  --run-id m6-sanity-low-panel-v1

UV_CACHE_DIR=.cache/uv uv run --locked --offline role-evals pilot-plan \
  --generation-config configs/generation.pilot-v5.yaml \
  --judge-config configs/judges.pilot-v3.yaml \
  --generation-run-id m6-pilot-generation-v5
```

Saved artifacts include the final `pilot-report.json`, `analysis.json`, `live-summary.json`, raw/copy-verified manifests/inputs, all attempts/reconciliations, source/preflight/dispatch evidence and independent billing checks. The runner copies benchmark projection context so reporting survives relocation. The original CLI defaults and earlier configurations remain historical planning examples; use the explicit final versions above for this pilot. No additional paid calls or new suite IDs are authorized by completion.

## Implementation and integration evidence

[Planning/reporting](../src/role_prompting_evals/pilot.py) adds a combined read-only pilot plan, complete/partial saved-pilot diagnostics, exact decoded agreement, per-judge audit consistency, metadata/usage/length/latency summaries, cumulative costs and full-run projection. Neither command dispatches inference, loads credentials or imports DeepEval. Reports reconstruct generation and judge schedules from copied data/configuration/prompt/catalog inputs, reject altered schedules even after envelope rehashing, and require all scheduled results before aggregation. A reconciled interrupted reservation is labeled `reconciled_no_response`, rather than left misleadingly pending.

The existing custom **DeepEval `BaseArenaMetric` and narrow recorded `OpenRouterModel` adapter** remain the actual judging path. Every planned judgment makes one request; schema recovery and explanation rewriting are not hidden extra calls. Strict A/B/TIE JSON is requested and locally validated. Only neutral tasks, references, criteria and unchanged A/B responses reach the judge. Conditions, generator identity, private mappings, audit flags and sanity expected labels remain outside the judge-facing payload. Missing/malformed/truncated outputs are failures, never ties.

[The environment runner](../scripts/pilot_live.py), [transport](../scripts/pilot_transport.py) and [sanity wrapper](../scripts/run_m6_sanity.py) preserve real SDK serialization, durable reservations, actual raw responses and no-replay markers. They perform no networking themselves; each actual POST was tool-dispatched curl after an exact-body/current-budget check. SDK/curl retries are disabled; at most three unchanged-request application attempts remain possible, with known billing and adequate allowance. Temporary credential headers were mode 0600 and removed. No dispatch marker was replayed.

The pilot's nominal SDK timeout was 60 seconds, while the bridge owned delivery: generation/earlier curl calls used 120 seconds and final judging used 240 seconds, within a 300-second operator wait. The proposed benchmark SDK timeout is **240 seconds**, aligning future direct/bridge execution with observed long requests. This operational choice changes no inference body. Client latency includes operator orchestration and is not a pure provider processing benchmark.

## What the pilot discovered and how it was recovered

| Checkpoint | Observed failure | Approved response |
|---|---|---|
| Generation v1 | Haiku architecture control: 4096 completion/reasoning tokens, no answer | Haiku ceiling 16384; new configuration/run |
| Generation v2 | Qwen architecture role: 4096 completion tokens, partial answer | Qwen 16384; bounded generator adequacy policy |
| Generation v3 | Gemini architecture control: 4096 reasoning tokens, no answer | Apply the approved policy to Gemini |
| Generation v4 | Owner requested a common higher generation ceiling | Stop before the next network dispatch; standardize all four generators at 16384 in v5 |
| Judging v5 | DeepSeek/Gemini architecture pair: 4096 reasoning tokens, no verdict | Common 16384 judge ceiling; full 24-case revalidation |
| Judging v6 | Same comparison: 16378 reasoning tokens within 16384, still no verdict | Explicit DeepSeek low effort; fresh full 24-case revalidation and uniform final judge profile |

The final repaired comparison completed with **8741 completion tokens, including 8607 reasoning tokens**, and a valid verdict. The full final profile has no truncations or refusals; none of its accepted outputs reach 90% of the ceiling. The worst observed accepted completion is 13028 tokens for DeepSeek. A higher output ceiling alone did not resolve unrestricted high reasoning; the pilot exposed the need to declare the effort setting explicitly.

The generation and judge request hashes changed when their inference parameters changed. Successful responses were reused only when complete effective requests were identical. In particular, the final generation source reused 20 unchanged successes, while final judging reused eight unchanged Sonnet judgments and collected 40 new judgments. Earlier valid DeepSeek high-effort verdicts and earlier lower-limit generator outputs remain development observations and are excluded from the final cohort.

The v4 operator stop occurred **before curl dispatch** for request 041. There is no dispatch marker or usable response; SIGINT cleaned its credential file, and an explicit append-only reconciliation records $0 with saved cancellation evidence. It is not an unknown paid result. This and the zero-call resumes exercise live interruption/resume behavior; billed transient/format retries remain covered offline. No quality-based retry or selective failure tuning was performed.

Both new complete sanity suites passed 12/12 and all 7 critical cases per judge. The final low-effort gate is established by `m6-sanity-low-panel-v1`; earlier suites are retained separately, not stitched into it. Clear-case sanity success did not predict completion on a long, ambiguous architecture comparison, and it does not establish expert validity.

## Saved pilot diagnostics

The minimal offline path reports **five task clusters, 20 pairs, 40 base judgments and eight audit judgments**. It averages judges within pairs, generators within tasks, then equally weights tasks. Audits are excluded from primary preference. Every scheduled observation is present.

| Diagnostic | Result |
|---|---|
| Tie-adjusted pilot preference | 0.5625; difference from 0.5 is 0.0625 |
| DeepSeek base counts | 5 role / 3 control / 12 tie; denominator 20; preference 0.55 |
| Sonnet base counts | 9 role / 6 control / 5 tie; denominator 20; preference 0.575 |
| Exact decoded inter-judge agreement | 13/20 = 65% |
| DeepSeek reversal consistency | 4/4; role→role, control→control and two tie→tie |
| Sonnet reversal consistency | 3/4; one role→tie change preserved |

These are **pipeline diagnostics on five development tasks**, not benchmark findings, hypothesis tests or an effect claim. No arbitrary agreement/audit threshold was added. The Sonnet disagreement was retained without a retry. Reversal disagreement mixes order sensitivity and ordinary judge variability; agreement is reliability evidence, not correctness or human validity. Bootstrap intervals, t-tests, kappa, notebooks and research findings remain M8.

Representative decoded comparisons for the Gemini-generated pairs illustrate the saved explanations:

| Category | Sonnet | DeepSeek | Explanation theme |
|---|---|---|---|
| Architecture | Role | Tie | Both cover verification/ownership/cleanup races; Sonnet gives a small completeness edge, DeepSeek sees no material advantage |
| Math tutoring | Tie | Tie | Both explain two-dimensional unit conversion without giving the forbidden final area |
| Legal reasoning | Tie | Tie | Both count the supplied business days and cite the controlling fictional clauses |
| Data analysis | Tie | Tie | Both use exposure denominators and qualify causal interpretation |
| Code review | Control | Tie | Both find/fix pagination overlap; Sonnet favors the more explicit failing-example explanation |

Full A/B mappings, raw decisions and justifications remain in the saved report. The examples do not constitute additional manual annotation or expert grading.

## Observed usage, latency and cost

Accepted-cohort response costs below include cached successes once, not merely the last run's new calls. Completion counts include billed reasoning where reported.

| Model | Responses | Mean completion tokens | Maximum | Cohort response cost USD | Mean client latency seconds |
|---|---:|---:|---:|---:|---:|
| GPT | 10 | 708.1 | 3096 | 0.0036419 | 14.68 |
| Haiku | 10 | 2428.9 | 10278 | 0.0123035 | 22.99 |
| Gemini | 10 | 1926.0 | 5284 | 0.292947 | 30.90 |
| Qwen | 10 | 1838.6 | 4723 | 0.00669186 | 32.57 |
| Sonnet | 24 | 386.6 | 1436 | 0.230284 | 10.71 |
| DeepSeek low | 24 | 2090.0 | 13028 | 0.01823106936 | 20.72 |

Latency includes the bridge/operator and is reported for inspectability, not as a clean model-speed ranking. Optional reasoning/cache details and unavailable fields remain visible in individual observations.

| Accounting view | USD |
|---|---:|
| Accepted 88-response pilot cohort | **0.56409932936** |
| Other M6 development and sanity costs | 0.34086255984 |
| **All M6 response-ledger spending** | **0.90496188920** |
| Earlier M5 spending | 0.03882520704 |
| **Cumulative project response-ledger spending** | **0.94378709624** |
| Remaining $25 project ceiling | 24.05621290376 |

M6 used **182 network requests and one cancelled-before-dispatch reservation**: 60 generation requests, 34 partial-profile judgment requests, 48 sanity requests and 40 new final-profile judgment requests. Five network responses truncated; no final-profile network request needed an operational retry. The final accepted cohort still has exactly one successful generation per task/model/condition and both judges on every scheduled base/audit pair.

All 210 project reservations and 209 terminal responses are preserved, including the earlier 27 M5 network attempts. Two append-only reconciliations cover the earlier $0 routing rejection and the new $0 operator cancellation. No unknown billing or pending reservations remain. Every paid phase shared `results/` and the same M6 stage allowance; none reset earlier spending.

The owner approved the $10 combined M6 cap and personally set the existing non-resetting key total limit to $11. The owner later offered more spend if needed; **no further increase was needed or applied**. All monetary and other account-setting changes remain owner-only. An earlier attempted dashboard interaction was rejected by computer-use approval; the agent changed no account setting.

Independent final key usage is **$0.943787048**, versus the full-precision response sum $0.94378709624: a **$0.00000004824** precision difference. Two authenticated generation-billing lookups return response costs truncated at nine decimals; applying that observed precision separately to every known charge exactly reproduces account usage. Both views and raw evidence are retained; known response charges were not overwritten. Last verified account credit is $9.056212952, key allowance $10.056212952, with no reset. Credit funding is distinct from inference usage.

## Full-run projection and freeze proposal

The [full-run proposal](m6_full_run.proposed.json) retains 50 tasks, four generators, two conditions, two judges and the shared stratified audit: **400 generations + 400 base + 80 reversed judgments = 880 planned calls before retries**. Pilot/development/sanity observations are excluded. No benchmark inference was executed.

| Scenario | Additional full-run USD |
|---|---:|
| Category/model/condition pilot-based first pass | **7.752212251293** |
| Central estimate plus 25% contingency | **9.69026531411625** |
| Maximum observed output usage applied across tasks | 18.239494364822 |
| That stress scenario plus 25% contingency | 22.79936795602750 |

The central estimate plus contingency and existing spending gives **$10.63405241035625** cumulative project usage. The stress scenario plus existing spending and $1 headroom gives **$24.74315505226750**, below $25 but with little margin. These are transparent scenarios, not confidence intervals, guaranteed bounds or a promise that all worst-case retries fit. The three-attempt stress scenario is $54.718483094466 and cannot be authorized under the project ceiling. The five-task pilot cannot establish all future output lengths.

The ordinary CLI's cold maximum-capacity estimate is **$30.817965950 for generation alone**, because it assumes every one of 400 responses consumes the entire 16384-token ceiling at the highest published tier. That theoretical scenario cannot fit the $25 ceiling. The pilot-based forecast uses measured usage instead; completion within an initial stage allowance is not guaranteed. Per-dispatch reservations, actual charges, a fresh judging estimate after complete generations and the stop-for-review rule remain necessary.

Projection uses actual benchmark prompt lengths, category/model/condition pilot output usage, input-token/UTF-8-byte ratios, highest saved text/cache/reasoning prices, no assumed cache discounts, all 480 judge calls and retained observed-charge floors. It accounts for development spending already incurred exactly once. Generator component estimates are GPT $0.05584, Haiku $0.62431, Gemini $2.93325 and Qwen $0.06717; judge components are Sonnet $3.86689 and DeepSeek $0.20476. It should be updated from complete benchmark generations before any authorized judging phase.

A **$12 initial shared M7 stage cap** is proposed for owner review, not approved. Proposed benchmark configurations are [generation.benchmark.proposed.yaml](../configs/generation.benchmark.proposed.yaml) and [judges.benchmark.proposed.yaml](../configs/judges.benchmark.proposed.yaml), both on a separate `m7-benchmark` stage with **$0 configured allowance**. A $14 total key limit and at least $13 available account credit are proposed if that stage cap is authorized; the current funding does not cover the entire proposed stage allowance plus headroom. The owner must make any funding/key/account changes. No cap/funding change is requested or applied automatically during this M6 handoff.

The [freeze candidate](m6_freeze.proposed.json) binds final pilot/sanity identities, dataset/prompt/config/catalog/source/lock hashes, model settings, runtime, analysis defaults and the proposed full scope. It is **ready for owner review, not frozen**. [The initial offline candidate](m6_freeze.offline-v1.proposed.json), original [cold estimate](m6_pilot_budget.proposed.json), all recovery proposals/approvals and [authorization record](m6_authorization.json) remain preserved. Status `frozen` is supported by the schema but no active experimental configuration is declared frozen before owner approval.

Analysis defaults proposed for that review are 10,000 stratified whole-task bootstrap resamples using Python `random.Random`/MT19937 seed 20261213, percentile 95% bounds with linearly interpolated quantiles, the agreed two-sided task-level t-test at alpha .05, and explicit null/reason handling for zero-variance t statistics or undefined kappa. No practical-effect margin or new inferential pipeline was introduced. Proposed execution remains serial, max three unchanged-request attempts, no SDK retries, one-second retry delay, exact-request caching and completeness/accounting gates.

## Validation and milestone boundary

- **326 tests and 36 subtests pass**, including 50 M6 tests. New regression coverage verifies model-specific token-limit cache isolation, fresh judgments after limit changes, reuse only of the unchanged judge after effort changes, cumulative accounting and explicit sanity-runner opt-in/shared-stage guards.
- Dataset validation remains 50/5/12 with zero errors and the original reviewed similarity flag. All three dataset hashes, roles, judge prompt and dependencies are unchanged. Lock and environment checks pass.
- Real SDK/DeepEval mock tests cover complete pilot/benchmark schedules, bounded malformed/transient retries, unknown billing, interruptions, no-replay delivery, corruption, partial reports, relocation and zero-call reuse. Routine tests block sockets/DNS and use dummy credentials.
- Final live generation, judging and sanity resumes make zero calls; copied saved records reproduce offline. Packaging and artifact evidence are saved under ignored `.cache/m6-final-acceptance-2026-12-13/`. The older synthetic demonstration and its $0.136 dummy ledger remain outside authoritative paid storage.
- **776 documentation/artifact checks pass**, covering links/anchors, input/source/catalog hashes, every preserved manifest, all 182 dispatch markers, exact final cohort/thresholds, spending and independent billing precision, owner-only account changes and removal of temporary credentials.
- The built wheel runs actual relocated pilot analysis/reporting, final sanity reporting and preserved M5 reporting from `/tmp`, with the API key removed, sockets/DeepEval imports blocked and reads of the original project inputs prohibited. Its output exactly matches the saved final report; only package/distribution files are packaged.
- Offline analysis is limited to aggregation, denominators, agreement and audit diagnostics. There is no M8 statistical implementation or notebook, and no M9 publication.

The token/effort changes and additional sanity runs were explicitly approved during the unfrozen pilot. They are documented configuration finalization, not a silent experiment change. The environment bridge and timeout adjustment are operational adaptations. No model/provider, prompt, dataset, role, research hypothesis, weighting, audit design or acceptance-threshold deviation occurred.

**Stop at M6 for final owner review.** All engineering/live deliverables are complete. Remaining owner gates are approval of the final protocol/settings freeze and intended full-run scope/budget; M7 execution still requires separate authorization. The proposal must be amended rather than silently changed if the owner selects different settings. No further paid calls, commits, pushes or publication are authorized by this handoff.

## Owner-selected model revision

The [revision plan](m6_model_revision.md) supersedes the future panel/freeze/budget proposals above. Previous run identities, responses, charges and diagnostics are unchanged. The owner separately approved revised-panel revalidation, now complete; further paid work remains unauthorized.
