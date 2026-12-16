# M6 revised-panel validation and accepted handoff

**Status:** The owner accepted M6 on 2026-12-13. Protocol/settings/analysis specification are frozen at version 1.0. Separate M7 scope/spending/execution approval remains pending. No further paid calls, account changes, commits, pushes or publication are authorized.

## Validated model panel

| Role | Model | Provider | Reasoning effort |
|---|---|---|---|
| Generator | GPT-6.2 Sol | OpenAI | medium |
| Generator | Claude Sonnet 5.5 | Anthropic | medium |
| Generator | Gemini 4 Neon | Google Vertex global | medium |
| Generator | Qwen4 35B A3B | Alibaba | high |
| Judge | Claude Opus 5.5 | Anthropic | medium |
| Judge | DeepSeek V4.1 Flash 1017 | DeepInfra FP8 | low |

All use **max_tokens=16384**, omitted temperature, pinned providers, disabled fallbacks/tools and independent paired user requests. Sol uses exact ID `openai/gpt-6.2-sol`. The first three generators target balanced capability; Qwen remains the smaller/budget contrast. Opus is a frontier judge but shares the Claude family with Sonnet; style/family preference remains a limitation. Both candidates in a comparison share a generator and DeepSeek supplies an outside-family view. No change to the research question, datasets, roles, rubrics, judge prompt, audit design, acceptance thresholds or proposed statistical analysis was made.

Fresh public [catalog metadata](../configs/catalog/m6-2026-12-13-balanced/manifest.json) supports the selected settings. Unchanged Gemini/Qwen/DeepSeek requests retain their earlier catalog bindings for exact cache identity, after fresh selected-provider prices/capabilities were checked to match. Returned providers/models match; optional returned endpoint/precision remain unavailable, so advertised/requested FP8 is not claimed as independently observed precision.

## Complete recorded runs

| Purpose | Configuration | Run | New calls / cache hits |
|---|---|---|---:|
| Generation | [balanced approved](../configs/generation.pilot-balanced.approved.yaml) | `m6-balanced-generation-v1` | 20 / 20 |
| Judging | [frontier approved](../configs/judges.pilot-frontier.approved.yaml) | `m6-balanced-evaluation-v1` | 36 / 12 |
| Fresh sanity | [frontier approved](../configs/sanity.m6-frontier.approved.yaml) | `m6-sanity-frontier-v1` | 24 / 0 |

The revised pilot has **40 valid answers, 20 pairs, 40 base judgments and 8 reversed judgments** on the unchanged five separate pilot tasks. All **80 approved new calls** completed with normal stops, no truncations and no operational retries. Exact cache reuse covers 20 Gemini/Qwen answers and 12 unchanged DeepSeek judgments. Cached responses are not charged twice. Both judges independently passed **12/12 sanity cases and all 7 critical cases** in the complete fresh suite. All three runs resume with **zero new calls**; the resume verification blocked networking and rejected SDK client construction.

The custom recorded DeepEval/SDK runner remained authoritative. The existing environment-only HTTPX/curl bridge delivered each request only after its journal reservation and exclusive dispatch marker; SDK/curl retries were disabled, with max three same-request application attempts available but unused. SDK and effective curl timeout were 240 seconds, bridge wait 300. Raw responses, copied inputs, scripts and accounting evidence are preserved in ignored `results/`. Latencies include operator/bridge orchestration.

## Pilot diagnostics, not benchmark findings

Judge agreement is **16/20 (80%)**. Reversal consistency is **DeepSeek 4/4**, **Opus 3/4**, retaining one role-to-tie change without retry. DeepSeek base counts are 8 role / 1 control / 11 tie; Opus counts are 12 / 1 / 7. Tie-adjusted pilot preference is 0.725 across five task clusters; audits are excluded. These are development diagnostics, not statistical evidence for the research question. All pilot/sanity/development observations stay excluded from the benchmark analysis. M8 statistical implementation remains unstarted.

## Spending and billing

| Accounting view | USD |
|---|---:|
| Fresh full sanity suite | 0.06142107504 |
| 20 replacement-generator responses | 0.120828 |
| 36 new pilot judgments | 0.45155787768 |
| **Additional revision spending** | **0.63380695272** |
| Approved additional cap | 3 |
| Final 88-response pilot cohort, including exact cached responses once | 0.88125135536 |
| **All M6 spending, including every earlier attempt** | **1.53876884192** |
| **Cumulative project spending** | **1.57759404896** |

No unknown bills or pending reservations remain. Key usage is **1.577593986**; truncating each known request charge to nine decimals exactly reproduces that total. Preserve the full response-ledger sum and its $0.00000006296 precision difference. The key remains **$11, no reset**; available credit is **$8.422406014**. The owner changed no account setting for this revision and the agent made no account/funding change.

The [approved record](m6_model_revision.approved.json) binds the $3 incremental allowance to the existing cumulative `m6-pilot` ledger, using a $3.90496188920 application stage limit. The unused portion is not permission for extra calls. The [original proposal](m6_model_revision.proposed.md), proxy estimates, zero-budget proposals and all previous profiles/raw responses remain preserved. Completing this approved validation did not freeze the protocol or authorize M7.

## Measured full-benchmark forecast and review

Scope stays **50 tasks, 400 answers, 200 pairs, 400 base judgments and 80 reversal judgments: 880 planned calls before retries**.

| Scenario | Additional benchmark USD |
|---|---:|
| Measured revised-pilot first pass | **11.991611700645** |
| Central estimate plus 25% contingency | **14.98951462580625** |
| Maximum observed output scenario | 21.433744722173 |
| That stress scenario plus 25% contingency | 26.79218090271625 |

Central plus contingency and existing spending totals **$16.56710867476625**. The stress scenario exceeds the unchanged **$25 project ceiling**; completion is not guaranteed. The cold CLI maximum-capacity estimate is **$67.039732450 for generation alone**, also exceeding that ceiling. These are scenarios, not confidence bounds. Re-estimate judging from saved complete benchmark answers, reserve each request and pause for owner review if the authorized full cohort cannot fit; do not reduce scope or silently change settings.

The [full-run proposal](m6_full_run.proposed.json) suggests an initial **$17 shared M7 cap**, a **$20 non-resetting total key limit** and **at least $18 available account credit**, all **unapproved**. Current credit does not fund the full proposed allowance/headroom. The owner must handle any later funding/account change. [Benchmark generation](../configs/generation.benchmark-balanced.proposed.yaml) and [judging](../configs/judges.benchmark-frontier.proposed.yaml) retain the validated inference settings on a separate `m7-benchmark` stage with **$0 configured allowance**. No M7 account change is requested or made automatically.

The [approved freeze](m6_freeze.approved.json) binds final run identities, request settings, input/source/catalog hashes, runtime and analysis defaults. It is **owner-approved and frozen at protocol 1.0**. The [reviewed proposal](m6_freeze.proposed.json) and [acceptance record](m6_acceptance.json) preserve the review history. Frozen analysis defaults remain 10,000 stratified whole-task bootstrap resamples, seed 20261213/MT19937, percentile 95% intervals with linear quantiles, the agreed two-sided task-level t-test, explicit undefined-statistic handling and separate audit diagnostics. No new inferential method is introduced.

## Validation and milestone boundary

**326 tests and 36 subtests pass**. Dataset validation reports 50/5/12, zero errors and the same reviewed similarity flag. Source, datasets, role sentences, judge prompt, dependencies and lock are unchanged. The wheel builds offline; actual relocated saved-pilot reporting/analysis, cached planning and final sanity reproduce using the built wheel from `/tmp`, with the API key removed, network and DeepEval imports blocked, and reads of original project inputs prohibited. All three completed runs resume without SDK construction or new calls. New source tests were unnecessary because this revision changed configuration/evidence/documentation, while existing regression tests cover the affected behavior.

**1,266 artifact/document checks pass**, covering every preserved manifest, exact caches, request/body/provider mappings, all 80 new exclusive dispatch markers, normal finishes, raw usage/costs, complete cohorts, audit exclusion, account reconciliation, removal of credential files, original ledger prefix/input versions and zero M7 allowances. Validation evidence is saved under `.cache/m6-frontier-acceptance-2026-12-13/` and the final runs' environment directories.

**M6 is accepted; stop at its boundary.** The model substitutions and medium reasoning settings were explicitly approved before this paid revision. No unapproved methodology/scope changes, benchmark requests, M8/M9 work, commits, pushes, publication or account-setting changes occurred. Further paid work requires new authorization.

## Owner acceptance

The owner stated “M6 is approved.” The [acceptance record](m6_acceptance.json) records M6 completion and final protocol freeze. Current benchmark freeze profiles are [generation](../configs/generation.benchmark.frozen.yaml) and [judging](../configs/judges.benchmark.frozen.yaml), with inference identical to the reviewed proposal and $0 M7 allowance. M7 and the proposed funding/key/stage limits remain unapproved. No new paid calls or account changes accompanied this acceptance.
