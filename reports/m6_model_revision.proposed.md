# M6 model selection revision

**Status:** Owner approved the model choices on 2026-12-13. Public metadata and offline configuration checks pass. Paid revalidation, final protocol freeze and M7 execution are **not authorized**. Earlier pilot evidence is preserved and does not validate the replacement models.

## Selected panel

| Role | Model | Pinned provider | Reasoning setting proposed for validation |
|---|---|---|---|
| Generator | GPT-6.2 Sol | OpenAI | medium |
| Generator | Claude Sonnet 5.5 | Anthropic | medium |
| Generator | Gemini 4 Neon | Google Vertex global | medium, unchanged |
| Generator | Qwen4 35B A3B | Alibaba | high, unchanged |
| Judge | Claude Opus 5.5 | Anthropic | medium |
| Judge | DeepSeek V4.1 Flash 1017 | DeepInfra FP8 | low, unchanged |

The first three generators target balanced capability; Qwen remains the smaller/budget contrast. Sol is selected over Terra for the benchmark's reasoning/coding mix. The exact proposed OpenAI ID is `openai/gpt-6.2-sol`, rather than the older `openai/gpt-6-sol` used in an earlier price illustration. All models retain the 16,384-token ceiling, omitted temperature, fresh independent requests and disabled tools/fallbacks. The selected providers advertise the proposed effort and output controls; metadata is compatibility evidence, not live validation.

Opus is a frontier judge and DeepSeek supplies an outside-generator-family judge. Both judge every pair under the existing blinded rubric and reversed-order audit. Opus shares a family with Sonnet, which remains a possible style/family-preference limitation. The two candidates in any pair come from the same generator. No claim of judge correctness follows from capability labels or agreement.

New public metadata is saved in [the balanced-panel catalog](../configs/catalog/m6-2026-12-13-balanced/manifest.json). Unchanged Gemini/Qwen/DeepSeek configurations retain their earlier catalog bindings to preserve exact request-cache identities; the new public records were checked against those bindings for selected provider identity, prices, supported parameters, context and completion limits. New Sol/Sonnet/Opus requests bind the new snapshot. Earlier snapshots and runs remain intact.

## Concrete revalidation plan

1. After separate paid authorization, run a **complete fresh 24-case sanity suite** for Opus medium and DeepSeek low. Each must pass at least 11/12 and all 7 critical cases. New suite ID: `m6-sanity-frontier-v1`.
2. Build `m6-balanced-generation-v1` with all 40 generation requests. Reuse the 20 exact Gemini/Qwen requests and collect 20 new Sol/Sonnet answers. Preserve all old responses and charges.
3. Replan judging from the actual saved answers before dispatch. Build `m6-balanced-evaluation-v1` with 40 base plus 8 reversal judgments. The unchanged DeepSeek/Gemini-Qwen requests provide **12 exact cache hits**; collect 24 Opus and 12 changed-candidate DeepSeek judgments. Any reuse still requires the exact effective request identity.
4. Verify completeness, normal finishes, routing, accounting, mappings, all audit pairs and zero-call resume. Report agreement and reversal diagnostics without adding thresholds or retrying undesired verdicts.
5. Recalculate the benchmark estimate using measured replacement-model usage. Update the protocol/freeze proposal and stop at M6 for review. No M7 inference or M8 statistical implementation follows automatically.

This schedules **80 new calls before retries: 24 sanity + 20 generations + 36 pilot judgments**. Read-only planning does not write synthetic responses to the paid ledger. The source code, datasets, judge prompt, roles, audit seeds, primary question, aggregation and statistical plan are unchanged.

## Spending proposal

| Indicative additional M6 cost | USD |
|---|---:|
| Replacement generators | 0.360535 |
| Replacement-panel pilot judging | 0.744852476 |
| Fresh full sanity suite | 0.106270072 |
| **Total using earlier models' token usage as a proxy** | **1.211657548** |

These estimates reprice historical output/input usage; they do not predict the replacement models' reasoning lengths or future judge inputs. The cold maximum-capacity plans are preserved in [pilot-plan JSON](m6_model_revision.pilot-plan.json) and [sanity-plan JSON](m6_model_revision.sanity-plan.json). They can exceed this proposal; neither a proxy estimate nor a capacity scenario guarantees completion.

**Proposed authorization: up to $3 in additional M6 API spending**, including all attempts, on the existing authoritative `results/` ledger. All new configurations currently have a **$0 stage allowance**. If separately approved, prepare positive-budget execution copies whose cumulative M6 limit is the current $0.90496188920 plus $3, below the previously used $10 cap. A prospective per-request reservation must fit before dispatch; stop for review if it does not. No account-setting change is currently proposed or made. Read-only account/funding verification must precede any authorized dispatch; any necessary account change belongs to the owner.

Stop on a failed sanity gate, truncation at 16,384, unsupported routing/parameters, unresolved billing or insufficient reservation allowance. Preserve attempts; do not change settings, selectively retry for quality, reduce the cohort, or increase the cap automatically. Same-request operational retries remain bounded at three and count toward the same allowance.

The provisional **880-call benchmark** estimate is **$14.570981600442**, or **$18.21372700055250 with 25% contingency**, using previous models' outputs as a proxy. It excludes this future revalidation and is not a new spending authorization. The maximum-observed-output proxy scenario plus contingency is $45.99555776746250 and exceeds the $25 project ceiling. The earlier $12 M7/$14 key proposal is superseded; determine a new full-run allowance and owner-handled funding plan only after measured revalidation. The $25 project ceiling remains unchanged and is not spending permission.

Machine-readable choices, settings, counts, estimates and acceptance gates: [revision proposal](m6_model_revision.proposed.json). Current [freeze proposal](m6_freeze.proposed.json) explicitly awaits this validation. Previous-panel [freeze](m6_freeze.original-panel.proposed.json) and [full-run estimate](m6_full_run.original-panel.proposed.json) remain historical evidence.

## Offline preparation validation

All **326 tests and 36 subtests pass**. Dataset validation reports 50 benchmark / 5 pilot / 12 sanity records, zero errors and the same previously reviewed similarity flag. **226 artifact/link checks pass**, including original freeze input versions, source/data/prompt/dependency hashes, catalog integrity, proposed parameter support, 400-request benchmark construction, cache reuse and zero configured revised allowances. Generation and fresh-sanity dry-runs make no inference calls. Their `budget_within_limits: false` is expected: the proposed $0 M6 allowance deliberately blocks paid dispatch despite existing historical M6 charges. See [validation evidence](m6_model_revision.validation.json). No replacement run has been dispatched; project response-ledger cost remains $0.94378709624.
