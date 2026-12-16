# M7 benchmark execution and review record

**Status:** **M7 complete and owner accepted. M8 must not start.** All 400 valid answers, 200 pairs, 400 base judgments and 80 reversed audits are saved, validated and frozen. M7 spend **$9.09235078896**, project **$10.66994483792**; no unknown bills/pending attempts. All 346 tests and 36 subtests pass, both actual runs resume with zero calls, relocated built-wheel reproduction passes, and all 4,872 frozen hashes verify. M8/M9 remain unstarted and unauthorized; stop at M7.

The [authorization](m7_authorization.approved.json) approves the complete frozen cohort: 50 tasks, four generators, two conditions, 400 answers, 200 pairs, two judges on every pair, and both judges' reversed audits on the same 40 stratified pairs. Total planned calls are 880 before retries. The shared `m7-benchmark` application allowance is **$17**, project ceiling **$25**, headroom **$1**. Funding was changed by the owner; read-only preflight confirms a **$50 non-resetting key limit** and **$28.422406014 available credit**. No agent account/funding changes occurred.

## Frozen experiment and implementation

The [accepted protocol](experimental_protocol.md), [M6 freeze](m6_freeze.approved.json), original frozen configurations, data, roles, judge prompt and dependency lock remain unchanged. Separately approved [generation](../configs/generation.benchmark.approved.yaml) and [judging](../configs/judges.benchmark.approved.yaml) profiles differ only by activating the $17 application allowance. All six models retain max_tokens=16384, pinned providers, disabled fallbacks and their frozen reasoning settings.

Supplemental [public metadata](../configs/catalog/m7-2026-12-13-preflight/manifest.json) verifies unchanged selected provider capabilities/prices and canonical identities. Python networking cannot resolve DNS in this environment; metadata GETs use tool-dispatched curl, preserving source bodies and hashes. Original catalog bindings stay unchanged. All prior records remain in the authoritative `results/` ledger; its pre-M7 prefix and every freeze input were copied into `results/m7-evidence/` before changes.

The [benchmark module](../src/role_prompting_evals/benchmark.py) adds frozen-input validation, shared-budget checks, saved-answer judging projections, partial/complete offline reports and artifact freezing. The [delivery wrapper](../scripts/benchmark_live.py) uses the existing recorded SDK generation and custom DeepEval pairwise evaluator. Only an optional post-record metadata validator was added to the existing runners; a missing required provider/token field pauses before another request. Successful cached results are rechecked before resume. Optional returned endpoint/precision remain explicitly unavailable where omitted.

## Execution and stop rules

Stable run IDs are `m7-benchmark-generation-v1` and `m7-benchmark-evaluation-v1`. Serial generation follows the frozen seed. Judging cannot be scheduled until all 400 valid answers are saved; its measured-output forecast is recomputed from exact saved benchmark candidate inputs and pilot judge output usage, including all 480 judgments and 25% contingency. This forecast is separate from full-capacity reservations and is not a billing guarantee.

The environment wrapper performs no networking. For authorized execution, explicitly load only `OPENROUTER_API_KEY` from the ignored `.env` without displaying it, then invoke:

```sh
UV_CACHE_DIR=.cache/uv uv run --locked --offline python scripts/benchmark_live.py run \
  --phase generate --run-id m7-benchmark-generation-v1 --allow-paid --env-file .env

UV_CACHE_DIR=.cache/uv uv run --locked --offline python scripts/benchmark_live.py run \
  --phase evaluate --run-id m7-benchmark-evaluation-v1 --allow-paid --env-file .env
```

The operator uses the wrapper's `pending` command to verify the durable reservation, exact SDK body and current project/stage budget, creating an exclusive marker before curl delivery. Use no curl retries, max-time 240, and the generated mode-0600 header configuration; never display credentials. Save response body/headers then call `complete` with the actual curl exit status. Bridge wait is 300 seconds; SDK retries are disabled; application attempts remain capped at three unchanged requests. Never replay an existing dispatch marker. Interrupted or unknown-billing attempts require evidence-based reconciliation, not assumed zero billing.

Pause for review on truncation, permanent/identity failure, exhausted invalid-verdict recovery, missing required metadata, unknown billing or insufficient complete-cohort funding. Do not reduce scope, substitute settings/providers, retry for quality, impute ties, increase limits or advance to M8. Latency includes orchestration.

## Validation and acceptance

Baseline: 326 tests and 36 subtests passed. New M7 checks exercise full mocked benchmark scheduling, all 880 calls, audit exclusion, zero-call resumes, partial/invalid/unbilled results, metadata stops, interrupted reservations, authorization and freeze mismatches, exact-body/no-replay markers, offline relocation, judging forecasts and frozen-artifact integrity. Synthetic ledgers are confined to pytest temporary directories.

M7 acceptance requires 400 valid answers, 400 valid base verdicts, 80 valid reversed audits, exact 50-task/200-pair denominators, no unknown bills/pending attempts, preserved raw/parsed evidence, cost/latency/failure reporting and offline reproduction. Only after all gates pass will the cumulative journal and linked runs be copied under `results/frozen/m7-benchmark-evaluation-v1/` with a hash inventory. The live ledger baseline will not be reset. Statistical calculations/notebook remain M8. Current paid-run counts, spending and final validation will be recorded below.

## Live checkpoints and resumption

At the first durable checkpoint, 126/400 generation responses are valid, with no failures/retries and $1.27608984 measured M7 spending. Generation is still active; judging has not started. [Current status](m7_status.json) is updated during delivery. [Resume handoff](m7_resume.md) explains preservation, quota-reset resumption and no-replay/billing recovery. These checkpoints do not replace per-attempt durable journaling.

## Owner-requested pause

The owner requested that generation stop after the current batch to close the laptop. Delivery stopped at exactly **226 valid generation calls**, with **174 generations and all 480 judgments remaining**. There were no paid failures, truncations or HTTP retries. Measured M7 spending is **$2.38484932**; cumulative project spending is **$3.96244336896**. All completed responses have required metadata and known costs. No unknown bills or pending attempts remain.

The serial runner had durably reserved sequence 227 before delivery paused, but no curl command, dispatch marker or HTTP response existed. A saved, explicitly labeled local cancellation sentinel released the waiting bridge; its resulting local transport error was reconciled to **$0** with no-dispatch/no-usable-response evidence. This is an undispatched canceled reservation, not a paid model failure or HTTP retry. The live runner exited, the project lock is free, the pending queue file is absent and every temporary credential file is removed. Existing dispatch markers and all attempts remain preserved; the original ledger prefix is unchanged.

[Current state](m7_status.json) and [resume instructions](m7_resume.md) record exact counts, costs, run IDs and the cancellation. A ledger snapshot, cancellation evidence and owner-pause status are in `results/m7-evidence/`; the partial offline report is saved under the generation run. Resume only after the owner asks. The same remaining cohort retains its existing $17 authorization, frozen settings and $25 project ceiling; no renewed budget approval is needed unless scope/settings/limits change. M7 acceptance and final raw-artifact freeze remain pending full completion. M8/M9, commits, pushes and publication remain unstarted and unauthorized.

## Generation resumption and timeout stop — 2026-12-13

The owner requested continuation of generation from the previous pause. The same run reused all 226 saved successes and completed 172 new valid answers under unchanged settings. There are now 398 valid answers and two missing generations; judging remains unstarted. There were 173 newly dispatched generation calls, including one timeout, and no HTTP retries. The earlier undispatched canceled reservation is preserved separately. All saved successes pass metadata validation and the original ledger prefix remains unchanged.

Delivery 400, Gemini task `legal_reasoning_008`, timed out with curl exit 28 and no response body, header bytes or generation ID. Its durable attempt `322ef9e220054d868a349c7a2022b300` has unknown billing; the runner stopped before another reservation. Known M7 spend is $4.11967684 and project spend $5.69727088896. The unknown attempt retains its $0.3722805 reservation, giving conservatively accounted project cost $6.06955138896. Read-only account usage $5.713863826 exceeds known charges at nine-decimal per-charge precision ($5.697270826) by $0.016593000; attribution is not confirmed and no fabricated charge or zero reconciliation was added. Account activity API access returned 403; browser recovery was unavailable. Owner was asked for request-specific generation ID and billing evidence.

No new inference is authorized to bypass unresolved-billing guards. The runner exited, lock is free, queue is clear and temporary credential files are removed. [State](m7_status.json), [handoff](m7_resume.md), the updated offline partial report and `results/m7-evidence/timeout-request-400/` preserve evidence. No source, frozen experimental settings, dependencies or account permissions changed during continuation. Judging projection awaits all 400 valid saved answers. Stop here until billing is resolved.

## Timeout resolution and completed generation — 2026-12-13

The owner supplied generation ID `gen-1797209086-AxrI5f9oUV5cenfG4GIo`. Authenticated metadata matched the timed-out Gemini model and request start within 0.669173 seconds. Its $0.016593 charge exactly explained the previously unattributed account usage; content retrieval returned 404. Evidence in `results/m7-evidence/timeout-request-400/resolution.json` supports append-only reconciliation as a billed transport failure with no usable saved answer. A single bounded retry used a new delivery directory, identical frozen request, and succeeded. Delivery 400 was never replayed. Final generation totals: **400 valid responses, 200 complete pairs, 401 actual HTTP calls, one paid timeout and one HTTP retry**, plus the separate historical undispatched cancellation at 227. All 226 pre-pause successes were reused; this continuation added 174 valid answers.

M7 measured spend is **$4.16048484**, cumulative project **$5.73807888896**. Key usage **$5.738078826** exactly matches per-charge nine-decimal truncation, preserving the full response-ledger precision. Read-only available credit is **$24.261921174**. There are no unknown bills, pending attempts or unresolved reservations. All successful responses pass required metadata checks; the original ledger prefix is unchanged. Runner exited, lock free, queue clear and temporary credential files removed. Actual generation resume with client construction, sockets and DNS blocked makes zero calls and leaves journal/markers unchanged (`results/m7-evidence/generation-zero-call-resume.json`). Source/settings/dependencies unchanged; existing 346 tests/36 subtests remain the implementation validation baseline.

Offline saved-answer judging planning covers all 480 judgments: central **$7.969423652128572463062142753**, central plus 25% contingency **$9.961779565160715578827678441**, maximum-pilot-output **$10.16664668042392652122938142**. It fits remaining authorized application/project allowance, without guaranteeing completion cost. The exact projection is saved in `results/m7-evidence/complete-generation-judging-plan.json`. **Judging was not started** during this generation-only continuation. Next delivery sequence is 403. Current state/handoff supersede the earlier pause/blocker records; M7 final acceptance/freeze still awaits complete judging. M8/M9 remain unstarted.

## M7 completion — 2026-12-13

The owner requested proceeding with judging. All **480 judgment calls succeeded**, with no judging failures, retries or truncations. The final frozen design contains 50 task clusters, 200 pairs, 400 valid answers, 400 base verdicts and 80 reversed audits. Both judges audit exactly the same 40 pairs, two in each of 20 category/generator strata; every audit reverses its own base order and preserves candidate hashes. Saved-source/schedule reconstruction and metadata validation pass. No observation was omitted/imputed and no model/provider/prompt/settings change occurred.

| Acceptance item | Verified result |
|---|---|
| Complete cohort | 400 generation responses +400 base verdicts +80 audits |
| Actual HTTP calls | 881: 401 generation, 480 judging |
| Failures/recovery | One billed Gemini timeout; one unchanged bounded retry; separate historical undispatched $0 cancellation |
| M7 spending | $9.09235078896 ($4.16048484 generation +$4.93186594896 judging), within $17 |
| Project spending | $10.66994483792, within $25 |
| Independent key usage | $10.669944622, exactly matching known charges individually truncated to nine decimals |
| Final available credit | $19.330055378; read-only account checks, no agent setting changes |
| Accounting | No unknown bills, pending attempts or unresolved reservations; initial account-read lag resolved on recheck |
| Offline tests | 346 tests and 36 subtests passed |
| Datasets | 50 benchmark/5 pilot/12 sanity; zero contract errors; unchanged previously reviewed similarity flag |
| Cached-run execution | Both actual complete runs: zero calls with client construction/network blocked; journal/markers unchanged |
| Packaged reproduction | Actual built wheel matches source and relocated complete paid report; original input/source reads, network and DeepEval imports blocked; no API key |
| Raw freeze | 4,872 file hashes verified, no unlisted files, frozen/live reports equal, authoritative ledger unchanged |

Frozen raw artifact: `results/frozen/m7-benchmark-evaluation-v1/`. Inventory SHA256: `9dc7067f425e387000360997170e5cee4d7c785844bb0e5f0f48a68a249d7f75`. It preserves the cumulative journal/baseline and all linked historical runs, copied request inputs/source, billing/validation evidence and full credential-free delivery queue. The original pre-M7 ledger prefix is unchanged. Post-freeze verification/completion records remain alongside the immutable snapshot in `results/m7-evidence/`; the snapshot is not subsequently mutated.

The final saved-output judging bill, **$4.93186594896**, is below the measured-input planning forecast; forecasts were never billing guarantees. All requests retained full reservations and validity/accounting gates. No new source/settings/data/prompts/dependency changes were needed during execution. The only execution deviation was the documented paid generation transport timeout and its allowed recovery, plus the owner pause's undispatched cancellation. Optional returned endpoint/precision fields may remain unavailable; Sonnet/Opus family overlap and latency including orchestration remain disclosed. These do not remove the required provider/token/billing checks.

[Current status](m7_status.json), [completion record](m7_completion.json) and [handoff](m7_resume.md) supersede historical checkpoint/pause/blocker sections above. **M7 is complete and owner accepted; M8 remains unstarted.** No M8 statistical code/notebook, M9, additional paid work, account changes, commits, pushes or publication. Remain stopped at the accepted M7 boundary as instructed by the owner.

## Owner acceptance

The owner explicitly accepted M7 and instructed that M8 must not start. [Acceptance record](m7_acceptance.json) preserves that instruction. Current status/completion/handoff reflect acceptance; earlier review-pending descriptions are historical. No M8 planning or implementation, inference calls, account changes, commits, pushes or publication occurred with acceptance. The frozen artifact and authoritative ledger remain unchanged.
