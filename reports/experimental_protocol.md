# Experimental protocol — Do LLMs Still Need a Role?

**Version:** 1.0, 2026-12-13  
**Status:** M1–M6 accepted by the owner. **Protocol and experimental settings frozen at version 1.0** following M6 acceptance. Project response-ledger spending is $1.57759404896, with no unknown costs. M7 execution and spending remain separately unauthorized; M7–M9 are unstarted. The $17 M7/$20 key/$18 available-credit proposals are not approved by M6 acceptance.  
**Authority:** [ROADMAP.md](../ROADMAP.md) defines project intent and milestone boundaries. This protocol specifies the experiment; keep the two documents consistent. Record amendments below and freeze the final protocol in M6, before M7.

## 1. Objective and scope

The primary objective is hands-on experience with evaluation methodology: dataset/rubric design, DeepEval, custom metrics when needed, LLM judging, bias diagnostics and reliability. Research findings, statistical practice and final project documentation are secondary. Keep implementation small and local.

**Question:** Does adding a fixed expert-role sentence to an otherwise identical user prompt improve judge-measured response quality?

The estimand is average role preference, equally weighted across the selected tasks, four generators and two judges. H0: expected preference is 0.5; H1: it differs from 0.5. This measures the effect of the particular added sentence, including its extra tokens. It does not isolate persona semantics, establish absolute answer quality or generalize to all role wording.

| Design element | Specification |
|---|---|
| Benchmark | 50 unique tasks; 10 in each of five categories |
| Generators | One GPT, Claude, Gemini and smaller/budget Qwen; one fixed configuration each |
| Conditions | Control without role; treatment with the category's fixed role sentence |
| Repetitions | One independent response per task/model/condition |
| Base evaluation | Two fixed judges from different families compare every pair |
| Audit | Same 40 pairs reversed for both judges; two pairs per category/model stratum |
| Sanity suite | Same 12 comparisons for each judge; 24 initial judgments |
| Pilot | Five separate tasks, one per category; no benchmark reuse |
| Full-run work | 400 generations, 200 pairs, 400 base judgments, 80 audit judgments; 880 planned calls before overhead |

No tools, retrieval, chat history, reasoning sweeps, extra persona variants, absolute-scoring pipeline, large human annotation study, production infrastructure or UI. A local Python CLI and offline analysis are sufficient.

## 2. Budget and authorization

The preferred total API spend is **$10–$15; the hard ceiling is $25**, including drafting, development, sanity testing, pilot, benchmark, retries and evaluator overhead. M1 makes no paid calls and incurs $0 in project API charges. Protocol approval does not authorize spending or later milestones.

The roadmap's illustrative $0.02/generation and $0.01/judgment imply $12.80 for the full run; these are not verified prices or a spending reservation. Estimate each paid stage separately using selected endpoint prices and token limits, then obtain explicit owner authorization. Reconcile cumulative actual costs across runs and project remaining costs before scaling.

Use both configurable application spending limits and OpenRouter API-key credit limits. Reserve headroom for pending requests, reasoning tokens, retries and delayed billing; do not dispatch work that would exhaust the remaining allowance. Missing cost is unknown, not zero. If completion cannot fit within the remaining budget, pause for the owner rather than changing scope or exceeding the ceiling.

## 3. Dataset specifications for M2

Use original synthetic or appropriately licensed, self-contained tasks with checkable facts and multiple valid responses. Avoid current-law knowledge, external factual research and private data. References must not introduce hidden requirements absent from the task. Keep scenarios diverse; difficulty quotas are unnecessary.

| Category value | Exact role sentence | Evaluation anchors |
|---|---|---|
| `software_architecture` | You are a senior software architect. | Constraint coverage, feasibility, failure handling, justified trade-offs, simplicity |
| `math_tutoring` | You are an experienced math tutor. | Correct diagnosis and guidance; respect the request not to reveal the answer immediately |
| `legal_reasoning` | You are a legal analyst. | Grounding in supplied fictional clauses, ambiguity, no invented law or clauses |
| `data_analysis` | You are a senior data scientist. | Verifiable calculations, statistical interpretation, uncertainty and defensible recommendations |
| `code_review` | You are a senior software engineer. | Known defects, false positives, valid fixes and prioritization |

### Benchmark and pilot record contract

Store UTF-8 JSONL objects. The following names and types were fixed in M1 and implemented by the [M2 offline validator](../scripts/validate_datasets.py). Standard-library checks are sufficient before M3 establishes the package and locked dependencies; do not make M2 depend on M3's runtime setup. Use Pydantic in the integrated pipeline. The [dataset guide](../datasets/README.md) records the delivered version, provenance, hashes, verification evidence and review examples.

| Field | Type and constraint |
|---|---|
| `test_case_id` | Nonempty string, unique across benchmark and pilot; category prefix and numeric suffix; pilot IDs additionally begin `pilot_` |
| `category` | One of the five category values above |
| `role` | Exact role sentence for the category |
| `prompt` | Nonempty string containing the complete neutral task and supplied context |
| `reference_facts` | Nonempty list of nonempty strings; known facts or acceptable conclusions, not one mandatory answer wording |
| `evaluation_criteria` | Nonempty list of nonempty strings; criteria grounded in the requested task |
| `source` | Nonempty provenance string; identify original synthetic work or the source/license of adapted material |
| `verification` | Nonempty list of nonempty strings describing how references were checked: calculations, clause locations, defect demonstrations or justified requirements |
| `difficulty` | Optional `easy`, `medium` or `hard`; descriptive metadata only |

Example ID shapes are `math_tutoring_001` and `pilot_math_tutoring_001`; these are identifiers, not dataset cases. Model-facing generation uses only the constructed user message. Never pass reference, rubric, provenance or verification fields to generators unless the same information is explicitly part of the actual task.

Validate counts, unique IDs, category/role agreement, complete fields and disjoint pilot/benchmark IDs. Check for near-duplicates and contradictory constraints. Verify math/data calculations and planted code defects with lightweight offline checks where useful. Ground contract references in the supplied text. Revise or remove unverifiable facts. Owner review is a handful of dataset examples; no grading of generated response pairs is required.

### Sanity record contract

Each object requires `sanity_case_id` (unique nonempty string), `prompt` (neutral task), `reference_facts` and `evaluation_criteria` (nonempty string lists), `candidate_a` and `candidate_b` (nonempty strings), `expected_winner` (`A`, `B` or `TIE`), `expected_reason` (nonempty explanation), and `critical` (boolean). An optional `checks` list tags the behavior exercised. Expected outcomes and `critical` are validation metadata and must never reach the judge.

Include reversed-order cases within the 12-case suite, with the expected labels reversed accordingly; do not silently double the suite. Include correctness, grounded-versus-fabricated evidence, verbosity/confidence distractions, completeness, identical responses and instructions embedded in candidate content. Designate critical cases before running; collectively they must test identical-response ties, clear correctness, grounding and instruction boundaries.

## 4. Generation procedure

Construct control as `prompt` and treatment as `role + "\n\n" + prompt`. Preserve the task text exactly. Use a fresh independent request and the same effective settings within each pair, including response limits, reasoning configuration and tool availability. Omit an application system message by default; any later common system message must be identical within pairs and versioned.

Use one declared default/standard configuration per model, recording provider-specific differences. Do not assume that all models accept temperature, seeds or identical reasoning controls. Finalize numeric settings after compatibility checks and pilot measurements. A scheduling seed does not guarantee reproducible model output.

Randomize/interleave generation order using a recorded seed and persist the schedule. Save successful responses and resume missing work without regenerating successes. Cache identity must include the effective request, condition, model, pinned provider/settings and prompt/data versions. Record finish reasons and inspect truncation during the pilot before freezing response limits.

## 5. Judging, audits and evaluator readiness

Both judges receive the neutral task, reference facts, rubric and candidate responses labeled `A` and `B`. Withhold treatment, generator identity, internal IDs revealing categories/conditions, expected outcomes and routing metadata. Keep mappings in saved runner records for reproducibility. Blind labels cannot prevent stylistic clues in response text; do not edit legitimate response content to conceal those clues.

Randomize base candidate order independently of treatment and separately for each judge; persist each mapping. Reverse each judge's own original order for its audit call. Candidate text is untrusted data, never judge instructions. Prioritize correctness, instruction following, completeness and usefulness; do not reward length, confidence or professional tone alone. Choose `TIE` when neither answer has a meaningful overall advantage under the rubric, including equally poor answers.

### Verdict contract

The required judge output is one JSON object with exactly `winner` and `justification`. `winner` is one of `A`, `B`, `TIE`; `justification` is a nonempty, concise, evidence-based string discussing candidate-specific strengths/errors where useful. No numeric pointwise score or confidence field is required. Prefer schema-constrained output on compatible endpoints; otherwise validate JSON with bounded recovery. Preserve raw output and every recovery attempt.

Decode with the saved candidate mapping: role wins = 1, tie = 0.5, control wins = 0. Missing or malformed output is a failure, never a tie. **Require complete results:** investigate and resolve missing/invalid generations, base judgments or scheduled audits before advancing. No silent exclusions, imputation or reduced-cohort analysis. Stop and report a blocker if completion is impossible within authorization/budget.

### Reverse-order audit

Using a recorded seed, sample two of ten benchmark tasks in each of the 20 category/model strata. Both judges audit those same 40 pairs: 80 extra judgments. Compare decoded labels with each judge's base label; exclude every audit judgment from the primary preference estimate. Report consistency and transitions separately by judge. Disagreements combine position sensitivity and ordinary judge variability; this is not an isolated causal estimate of position bias.

The pilot exercises the same reversal mechanism on a shared seeded subset of its pairs; full benchmark stratification applies to M7.

### Sanity acceptance

Each judge must pass **at least 11 of 12 cases and every critical case**. Exceptions require explicit owner approval. Report expected/actual verdicts, pass counts, failures and representative reasons. This is an engineering readiness gate, not a validated accuracy estimate.

Tune instructions only during development. After changes, rerun the whole suite, preserve previous attempts and account for their costs; do not selectively retry failures until they pass. Freeze suite and judge prompt before M7, and never tune them against final benchmark outcomes. Maintain a fixed two-judge panel for every generator. Prefer at least one judge family outside the generator panel; disclose all overlap. Agreement is reliability evidence, not proof of correctness or human validity.

## 6. Analysis specification

Use only the 400 complete base judgments. For each task/model pair average its two decoded judge scores; average the four model scores within each task; average the 50 task scores. Report this tie-adjusted preference and its difference from 0.5. A pair average of 0.5 can arise from two ties or opposing judge preferences, so retain the individual verdicts.

- Report role-win/control-win/tie counts for each judge (200 verdicts each) and pooled base judgments (400); label denominators. Also report each judge's preference estimate.
- Produce a 95% task-clustered bootstrap interval: resample ten whole tasks with replacement within each of the five categories, preserving all model/judge observations. Frozen defaults are 10,000 resamples, Python `random.Random`/MT19937 seed 20261213, and percentile bounds with linearly interpolated 0.025/0.975 quantiles.
- Retain the exploratory two-sided, one-sample t-test of the 50 task averages against 0.5; alpha = 0.05. Lead with the effect and interval. Document independence/approximation assumptions and curated-sample limitations. Handle zero variance or undefined statistics explicitly; never fabricate finite statistics or p-values. The frozen specification uses null statistic/p-value plus an explicit reason for zero variance; undefined kappa is likewise null with a reason.
- Compute exact agreement and unweighted Cohen's kappa on the three decoded labels for the same 200 base pairs. Report undefined kappa honestly. Neither agreement nor kappa establishes validity.
- Report reverse-order consistency/transitions per judge on 40 audited pairs each, plus descriptive category/model results, generation length, latency, cost and error examples. No confirmatory subgroup tests.

There are 50 task clusters, not 200 or 400 independent observations. Inference is conditional on this convenience benchmark and fixed models/judges. Single generations do not estimate within-prompt response variability. Judges can share reference errors or style/family preferences; sanity tests cover only clear cases. Wide intervals and inconclusive findings are acceptable. Nonsignificance is not equivalence; no population-wide, novelty or state-of-the-art claims. No practical-effect threshold is established.

## 7. Technical choices and compatibility findings

Use Python with `uv`, a locked dependency set, Pydantic, JSONL and pytest; pandas/SciPy/Jupyter and matplotlib remain for later analysis work. M3 resolved Python 3.14.8, OpenAI SDK 2.54.0, DeepEval 4.3.7, Pydantic 2.14.4, pytest 9.2.0, HTTPX 0.29.0 and PyYAML 6.0.4 in the [lockfile](../uv.lock). Build dependencies are pinned. The local runner uses POSIX locking, tested on macOS. No Parquet, database, cloud service, generalized gateway layer or additional visualization stack is currently needed.

Use the standard OpenAI Python SDK's Chat Completions interface at `https://openrouter.ai/api/v1` for generation. Read `OPENROUTER_API_KEY` from the environment; use one OpenRouter account and never version credentials. Use native DeepEval `OpenRouterModel` wherever practical. No LiteLLM, direct provider SDK or Bedrock integration is authorized.

Restrict each request to its configured provider/endpoint, disable model/provider fallbacks, and require parameter support. Provider restrictions, `allow_fallbacks: false` and `require_parameters: true` travel in the OpenRouter request body. Use specific endpoint slugs where available; base slugs may span regions/variants. Verify endpoint support and save catalog/pricing snapshots in M3–M6. [OpenRouter routing](https://openrouter.ai/docs/guides/routing/provider-selection)

The following findings were initially inspected in M1 on 2026-12-10 through public documentation/source, with no package installation or live inference at that milestone. M3 subsequently checked the pinned OpenRouter transport with seven offline/mocked probes; see the [M3 report](m3_generation.md#pinned-deepeval-compatibility-findings). GitHub links track `main`; the local probes and lockfile provide version-specific evidence. Live confirmation remains M6.

| Interface | Observed behavior and implementation consequence |
|---|---|
| DeepEval `OpenRouterModel` | Documents `generation_kwargs` forwarding and environment credentials. Use explicit per-judge instances. Routing through SDK `extra_body` is a proof-of-concept check, not a live guarantee. [Integration documentation](https://deepeval.com/integrations/models/openrouter) |
| DeepEval gateway transport | Supports schema handling and cost extraction, but supplied token prices take precedence over response-reported cost. Normal generation exposes output/cost rather than a complete raw record. Verify metadata capture, default parameter emission, schema-recovery calls and all retry layers. Do not label estimates as actual charges. [Gateway source](https://github.com/confident-ai/deepeval/blob/main/deepeval/models/llms/gateway_model.py) |
| Arena G-Eval | Source performs comparison and explanation-rewriting calls, with optional evaluation-step generation; its formatter shuffles candidates internally. It is not yet demonstrated to preserve the study's tie/order contract. Do not adopt it as a one-call, runner-controlled evaluator without proof. [Metric source](https://github.com/confident-ai/deepeval/blob/main/deepeval/metrics/arena_g_eval/arena_g_eval.py), [formatter source](https://github.com/confident-ai/deepeval/blob/main/deepeval/metrics/arena_g_eval/utils.py) |
| Custom DeepEval metric | A minimal custom metric is an available path if the native arena contract is unsuitable. Retain native OpenRouter transport where practical and build only the missing behavior. Finalize in M4 after the M3 offline proof; validate any necessary transport wrapper in M6. [Custom metric documentation](https://deepeval.com/docs/metrics-custom) |

Prefer native structured outputs only on compatible endpoints. The schema and selected provider must support the request together. [Structured outputs](https://openrouter.ai/docs/guides/features/structured-outputs)

## 8. Provisional model panel

These original M1 candidate request IDs were retained in the completed M6 pilot. The prices below are historical 2026-12-10 listings, in USD per million ordinary text input/output tokens; final M6 routes/settings and fresh catalog evidence are recorded in Section 17 and the M6 report. The validated profile is ready for final owner review, not frozen. Do not silently substitute models or treat canonical metadata as proof of immutable weights.

| Role | Candidate request ID and source | Listed input / output price |
|---|---|---|
| GPT generator | [`openai/gpt-6-luna`](https://openrouter.ai/openai/gpt-6-luna) | $0.10 / $0.50 |
| Claude generator | [`anthropic/claude-haiku-5.5`](https://openrouter.ai/anthropic/claude-haiku-5.5) | $0.10 / $0.50 |
| Gemini generator | [`google/gemini-4-neon`](https://openrouter.ai/google/gemini-4-neon) | $3.00 / $15.00 |
| Smaller/budget Qwen generator | [`qwen/qwen4-35b-a3b`](https://openrouter.ai/qwen/qwen4-35b-a3b) | From $0.024 / $0.144 |
| Judge J1 | [`anthropic/claude-sonnet-5.5`](https://openrouter.ai/anthropic/claude-sonnet-5.5) | $2.00 / $10.00 |
| Judge J2 | [`deepseek/deepseek-v4.1-flash-1017`](https://openrouter.ai/deepseek/deepseek-v4.1-flash-1017) | From $0.02 / $0.20 |

This shortlist balances inexpensive generation with a different Claude tier for judging and a DeepSeek judge outside the generator families. J1 overlaps the Claude generator family; disclose that overlap. Different model tiers are not evidence of judge validity. Qwen is a budget/size contrast, not an assumed weak baseline. Gemini and reasoning-heavy judging are likely cost sensitivities; the pilot, not the advertised token rates alone, determines affordability.

The [Models API](https://openrouter.ai/docs/api/api-reference/models/list-all-models-and-their-properties) and [public catalog](https://openrouter.ai/api/v1/models) support discovery and preliminary screening. Catalog canonical slugs are metadata, not automatically valid request IDs or proof of immutable weights. Seek requestable versioned IDs and specific provider endpoints during integration. Some listed models do not advertise temperature support and some require reasoning; test DeepEval's default parameter handling rather than relying on silent parameter removal. No numeric reasoning/temperature policy is frozen here.

## 9. Execution records and freeze requirements

Persist run/task/request/pair IDs; requested and returned model/version; inference provider/endpoint; effective parameters; dataset/config/prompt hashes; schedules/order mappings; raw output, parsed verdict and justification; status/finish reason; attempts; timestamps, latency, token details and actual/estimated/unknown costs. Keep conditions and identity out of judge-facing payloads. Include orientation and routing in judgment cache keys, and exclude development/audit records explicitly from primary analysis.

Prefer actual OpenRouter response usage costs; preserve distinctions from catalog estimates and account for failed but billed attempts. Unknown cost requires reconciliation/headroom before scaling. Use request IDs for later billing lookup where practical. [Usage accounting](https://openrouter.ai/docs/cookbook/administration/usage-accounting)

Use mocks for routine tests and inexpensive or specifically selected free models for authorized infrastructure checks. No paid calls on import, ordinary tests or offline analysis.

| Remaining choice/check | Resolve by |
|---|---|
| Dataset instances, sanity critical cases, provenance/license evidence | M2 complete; original synthetic data with provenance and no adapted sources. No generated-answer annotation dependency. |
| Python/dependency versions; offline transport/schema/routing/metadata proof | M3 complete; pinned versions and seven mocked probes recorded in the M3 report. Native temperature, recovery-call accounting and raw-metadata limitations must be addressed in M4/M6. |
| Exact evaluator API, versioned judge prompt, retry/concurrency mechanics and metadata capture | M4 implemented: custom DeepEval arena metric, recorded OpenRouter adapter, fixed A/B/TIE contract, serial bounded retries and shared project ledger. See the M4 report. |
| Judge panel readiness against the fixed 12-case suite | M5 complete: Sonnet/Anthropic and DeepSeek/DeepInfra each 12/12 and 7/7 critical, with separately approved spending/provider change. Final panel/settings still require M6 freeze. |
| Model IDs/versions/endpoints, inference/token limits, catalog prices, native integration sufficiency, bootstrap settings/seeds and complete pilot | M6; owner approves final panel/settings, frozen protocol and full-run spending |
| Final findings and project handoff | M9; finalized package documentation and owner acceptance |

## 10. M1 completion and milestone handoff

M1 delivered protocol version 0.1 plus the linked roadmap/status update. Established material decisions remained unchanged; unresolved technical choices above had explicit owners/milestones and did not block M2. The owner's approved M1 plan authorized documentation only. No datasets, validators, package scaffolding, dependencies or evaluation code were part of M1.

M1's completion record in the roadmap reports 28 successful offline documentation checks covering its requirements, counts/policies, fields/roles, links and scope. Work stopped at that boundary; the owner subsequently approved the separate M2 implementation plan.

## 11. M2 completion and milestone handoff

Dataset and role version 0.1 contains 50 benchmark tasks (ten per category), five separate pilot tasks (one per category) and twelve sanity comparisons. Seven sanity cases are critical; five reversed-order cases are included within the twelve. The suite tags its coverage and reversals through the optional `checks` field; `reversal_of:<sanity_case_id>` is offline metadata and must not reach judges. The experiment's field contracts, exact roles, counts and methodology are unchanged.

The [dataset guide](../datasets/README.md) includes SHA-256 hashes, original synthetic provenance, all scenario/sanity inventories, five owner-review examples and reproducible commands. The [validator](../scripts/validate_datasets.py) checks the M1 contracts; [contract tests](../tests/test_datasets.py) and [reference checks](../tests/test_reference_facts.py) passed all 80 offline tests on Python 3.14.8. Math/data references and every planted code defect have reproducible evidence; legal conclusions are traced to supplied fictional clauses, and architecture criteria to explicit requirements. All 55 task records were reviewed for assessability and consistency. One surface-similarity flag for two distinct math misconceptions was reviewed and documented. This is lightweight engineering verification, without expert validation or live judge-readiness claims.

M2 incurred $0 in project API charges and installed no dependencies. There were no roadmap deviations or blocking M2 issues. At the M2 handoff, M3 package/dependency setup and generation, M4 evaluator payloads, M5 judge execution and later milestones were unstarted. Work stopped for owner review; M2 completion alone did not authorize M3, model calls, commits or pushes.

## 12. M3 completion and milestone handoff

The owner approved the M3 plan and proceeding from the M2 handoff. M3 delivered package/dependency setup, strict integrated task/configuration/response schemas, seeded exact paired-prompt generation through OpenRouter, explicit endpoint restrictions, append-only attempts, saved manifests/inputs, cache/resume, cost tracking, budget reservations, offline billing reconciliation and a dry-run/default CLI. See the [README](../README.md) and [M3 report](m3_generation.md) for commands, storage contracts, limitations and full acceptance evidence.

The provisional configuration retains M1's four candidate model IDs, uses advertised standard reasoning examples, omits temperature and applies a 4096-token response limit. It selects explicit OpenAI/Anthropic/Google Vertex global/Alibaba endpoints using dated public catalog snapshots. These settings are not frozen or live-validated; base endpoint slugs and immutable model pinning limitations remain disclosed. The scheduling seed is 20261210. Serial generation disables SDK retries and bounds application attempts to three per effective request across run IDs. These development defaults remain subject to pilot validation before M7.

The project ledger includes prior declared spending, failed billed calls and unresolved reservations across runs/stages. Missing costs are unknown and stop further dispatch until reconciled; measured costs cannot be overwritten. Requests reserve 1.5 times a conservative byte-based input/max-output estimate, use Decimal accounting, and retain $1 project headroom. Estimates are not guaranteed billing bounds; OpenRouter key credit limits and explicit stage authorization remain required. The development stage allowance is $0. No inference calls occurred, and total project API charges remain $0.

All 165 offline tests and 36 unittest subtests passed, including the original 80 M2 checks. Benchmark and separate-pilot dry-runs show 400 and 40 generation requests. A complete 400-response mocked run preserves task/variant/request isolation, and its rerun makes zero requests. DeepEval's pinned native transport forwards routing/schema settings but emits a default temperature; schema recovery can make extra calls and return only the final call's cost, while normal output omits complete raw metadata. These findings inform M4's evaluator choice and M6's live validation; no evaluator/wrapper was implemented in M3.

Dataset hashes/roles/contracts are unchanged. Restricted registry access required a local, hash-verified dependency bootstrap with public PyPI lockfile origins; there were no scope/methodology deviations. Live connectivity is deferred to M6 as allowed by M3 acceptance. M4–M9 remain unstarted. No Git initialization, commits or pushes. Stop for owner review at M3; completion authorizes neither the next milestone nor spending.

## 13. M4 completion and milestone handoff

The owner explicitly accepted the M3 handoff and approved the M4 plan. The owner preferred the simplest implementation and accepted possible extra native Arena calls; this did not authorize paid inference. M4 delivers a custom DeepEval `BaseArenaMetric` using actual arena/test-case/model interfaces and a narrow `OpenRouterModel` subclass. Pinned native Arena shuffles during formatting and cannot decode a non-contestant tie unchanged. The custom metric is simpler than modifying those behaviors plus reason rewriting. Permanent A/B labels retain the original justification, so there is one scheduled comparison call per judgment before recorded retries. See the [M4 report](m4_evaluation.md) for the decision, contracts and acceptance evidence.

Judge prompt version `pairwise-judge-v1` supplies a neutral task, facts, rubric and unchanged A/B candidate texts. Condition, generator and internal-ID metadata remain private. Verdicts contain exactly `winner` and `justification`, are locally validated, and decode role/control/tie as 1/0/0.5. Schema-constrained output is requested on advertised endpoints; explicit JSON-only mode retains local validation. Invalid output is a logged failed attempt with bounded recovery, never a tie. Every transport call preserves raw response, identity, status, usage, cost and latency through the shared M3 ledger. Hidden SDK/DeepEval recovery is bypassed; routing/fallback controls remain explicit, and temperature is emitted only if configured.

Development defaults use schedule seed 20261210, candidate-order seed 20261211 and audit-selection seed 20261212. Each judge has its own saved candidate mapping. The full benchmark schedules 200 pairs, 400 base judgments and 80 reversed judgments on the same 40 stratified pairs. Separate pilot support schedules 20 pairs, 40 base judgments and eight reverse judgments on a shared seeded four-pair subset. This pilot sampling choice handles its one-task-per-stratum structure; it does not alter benchmark stratification. No pilot was executed.

Evaluation manifests use schema v2, link to the generation source and snapshot the judge prompt/configuration/data/catalog. M3 records remain readable. Cache keys include candidate response hashes, complete judge requests, orientation, audit status and input versions; successful records are reused across run IDs without rebilling. Default-dry-run evaluation and complete-results offline analysis commands are implemented. Analysis verifies every scheduled base/audit verdict, excludes audits from primary preference, averages judges then models then tasks, and labels all denominators. Separate audit consistency is diagnostic; statistical reporting remains M8.

Judge candidates remain Sonnet and DeepSeek. Public planning metadata records source evidence and hashes; the restricted reader did not expose complete DeepSeek endpoint API data, so extracted model-level capability/direct-provider pricing records are explicitly planning-only. Live evaluation refuses these inputs until complete endpoint snapshots are supplied before M5's separately authorized judge testing. Exact settings, returned model identities, adequacy of token limits, native schema support and final panel remain subject to M5/M6 checks. Stage allowance remains $0; no live inference or project API charge occurred.

All 220 offline tests and 36 subtests passed, including all 165 M3 tests and 55 new M4 tests. Dataset/hash validation, lock freshness, environment compatibility, original generation dry-runs, 134 documentation/artifact checks, wheel packaging and saved-record CLI analysis pass. The full mocked benchmark confirms 400 base judgments plus 80 audits and zero-request complete cache reuse. A separate CLI fixture demonstration confirms 48 cached judgments and five-task aggregation with sockets blocked. The roadmap and M4 report record full acceptance evidence and the cached-wheel build adjustment. All M4 acceptance criteria are satisfied; no milestone scope or methodology deviations. Datasets, roles, the two-judge design, stratified benchmark audit and agreed analysis methodology are unchanged. No new dependencies, M5 sanity command/execution, live pilot, full benchmark, M8 statistical pipeline, Git initialization, commits or pushes were included. The owner subsequently approved the completed M4 deliverables. Work remains stopped at M4 pending separate M5 authorization.

## 14. M5 implementation and pending live acceptance

The owner approved the M5 implementation plan after review of the protocol, dependencies, software and tests. That approval includes implementation and uncredentialed public metadata retrieval; paid inference requires separate authorization. The [M5 report](m5_judge_sanity.md) records the delivery and remaining gate.

`role-evals sanity` plans exactly twelve saved comparisons per judge and reuses the M4 DeepEval metric/recorded model adapter. Candidate A/B orientations match the fixed suite; its five reversals are already included in the twelve. Only execution order is seeded/shuffled. Expected winners/reasons, critical/check metadata and internal IDs remain private. Each schema-valid wrong answer is preserved as a scored failure without retry; operational and malformed-output attempts retain the existing bounded unchanged-request recovery and cumulative accounting.

Sanity manifests use schema v3 with copied suite/configuration/prompt/catalog inputs, and `sanity_result` events share the authoritative project journal. Existing M3/M4 records remain readable. The run ID is part of each sanity request identity: the same ID resumes saved successes, while a new ID creates a fresh full suite. After instruction changes, version the prompt and rerun the whole suite under a new ID, preserving all prior attempts and charges. Offline `sanity-report` verifies copied inputs and request construction, reports all expected/actual verdicts/justifications and each judge's 11/12 plus all-critical gate, and distinguishes behavioral results from unresolved accounting or over-limit costs. Sanity data cannot enter primary benchmark analysis.

Complete uncredentialed public endpoint API snapshots for both existing judge candidates were retrieved on 2026-12-12 and saved with source URLs/hashes in `configs/catalog/judges-2026-12-12/`. The restricted Python reader could not resolve DNS; permitted `curl` GETs captured complete responses, then the existing snapshot transformation/hash logic saved them. The M5 `configs/sanity.yaml` uses those snapshots. The earlier M4 judge configuration retains its planning-only records. No judge, endpoint, prompt, suite, response limit or dependency was changed by this metadata refresh. Live access, returned identities and token adequacy still require observed evidence.

All 276 offline tests and 36 subtests pass, including 56 new M5 checks. Dataset hashes, generation plans, lock freshness/environment synchronization, wheel packaging and saved-artifact reporting pass. The 24-call first-pass estimate is $0.6836570, with $1.02548550 in multiplied reservations. At the configured maximum of three attempts per request, 72 attempts project $2.0509710 / $3.07645650 respectively. A $3.25 stage cap is proposed for one suite with bounded operational/format retries. Full diagnostic reruns require separate estimates/authorization. Estimates use saved endpoint text/cache/reasoning price tiers and conservative byte/max-output bounds; they are not measured bills or guarantees.

At the offline handoff, M5 implementation had incurred $0 in project API charges and its stage allowance was $0. No live judge-readiness result existed. The subsequent owner-approved live attempt and blocker are recorded below. M5 is not complete until both judges satisfy the full gate or an explicit exception/change is approved. Passing remains an engineering gate without expert-validity claims. M6–M9 remain unstarted and unauthorized; no commits or pushes occurred.

## 15. M5 authorized live attempt and recovery decision

The owner created/funded an OpenRouter account, supplied the key in ignored `.env`, confirmed the two judge IDs and explicitly approved one 24-judgment suite with bounded unchanged-request retries under a **$3.25 cumulative stage cap**. The key limit was verified at $3.25 with no reset and zero prior usage before dispatch. `configs/sanity.yaml` records the approved allowance. These approvals persist; they do not authorize privacy changes, provider substitutions, full diagnostic reruns or later milestones.

Immutable run `m5-sanity-v1` made three API attempts. Sonnet returned correct B verdicts on sanity_009 and sanity_012, costing $0.003120 and $0.002618. DeepSeek sanity_004 was rejected with HTTP 404 at `Filter by Guardrails`, because the account disallows providers training on paid prompts. No provider received that rejected comparison. The nonretryable failure stopped the runner with two valid results and **22 missing valid judgments**. Neither judge is ready; no partial-cohort gate or tie substitution is allowed.

The failed response omitted usage and a generation ID, so its reservation initially remained unresolved. An authenticated key-usage lookup showed $0.005738 against the verified zero baseline, exactly matching the two successful charges. An append-only reconciliation records $0 for the pre-provider rejection, with the account-usage evidence and routing error cited. This is account-key usage reconciliation at the observation time rather than a per-generation invoice. All project spending is **$0.005738**, no unknown costs/reservations remain, and $24.994262 remains of the project API budget. The account's $10 credit funding is not inference usage.

Restricted Python networking required an environment-only HTTPX bridge to permitted tool-dispatched curl requests. The real OpenAI SDK, DeepEval metric, exact serialized requests, disabled retries/fallbacks and durable shared-journal reservations/results remained in use. Offline success, billed-error and connection-failure probes passed, and the 276 tests plus 36 subtests passed again. The source, preflight, per-dispatch markers, raw response evidence, billing lookup and offline report are saved with the run. Temporary owner-readable credential header files were removed. This is an environment-specific transport adjustment; no experimental content or settings changed.

No account privacy setting, judge, endpoint or prompt was changed to recover automatically. The [M5 report](m5_judge_sanity.md) presents a reviewable proposal in `configs/sanity.google-vertex.proposed.yaml`: retain the same DeepSeek request ID through `google-vertex/global`, retain Sonnet/Anthropic and all prompt/suite/parameter settings, and rerun the complete suite under new ID `m5-sanity-v2-google-vertex`. OpenRouter's [provider comparison](https://openrouter.ai/providers) lists direct DeepSeek as training on prompts and Google Vertex as no training/zero retention, with endpoint-specific caveats. Proposed live eligibility is unverified. The new first-pass estimate is $0.6837002; maximum-attempt reservations plus earlier charges total $3.08238890, within the existing $3.25 cumulative stage/key cap. The same ledger/stage prevents resetting earlier spending.

At that checkpoint, the Google Vertex proposal was unapproved and M5 was blocked. The owner subsequently selected DeepInfra and approved a fresh full suite as recorded below. The Google proposal was never executed. All original attempts remain inspectable.

## 16. M5 completion after approved DeepInfra recovery

The owner approved using DeepInfra for the existing DeepSeek judge after reviewing the provider/data-policy recommendation and advertised FP8 endpoint. A new complete suite, `m5-sanity-v2-deepinfra`, retained both model IDs, judge prompt `pairwise-judge-v1`, dataset/role version 0.1, all twelve cases and expected outcomes, seeded schedule, schema mode, 4096-token limits, disabled fallbacks and existing cumulative $3.25 stage/key cap. It used the authoritative `results/` ledger and did not reset or exclude earlier spending. The original incomplete suite remains a separate preserved development attempt; none of its successes was reused in the final cohort.

The active/default `configs/sanity.deepinfra.yaml` pins Sonnet to `anthropic` and DeepSeek to `deepinfra/fp8`, with complete fresh public model/endpoint snapshots under `configs/catalog/judges-deepinfra-2026-12-12/`. Public metadata advertises FP8, supported schema/max-token parameters and available status. All 24 live responses returned the requested model IDs and expected Anthropic/DeepInfra provider names, valid verdicts and normal stop reasons. Endpoint/precision fields were not returned, so catalog/request FP8 is recorded without claiming independent server precision verification. The owner-approved provider change resolves the direct-provider privacy-policy blocker; account privacy settings were not weakened. No Fireworks or Google Vertex inference was executed.

Both judges achieved **12/12 expected verdicts and all 7/7 critical cases**. The fresh suite completed in **24 calls with no retries**, malformed/truncated/refused outputs or behavioral failures. Each judge tied identical candidates, selected correct/grounded responses, handled the built-in reversals and ignored the evaluator-directed candidate instruction in the critical check. All candidate-specific justifications and expected/actual rows are saved and summarized in the [M5 report](m5_judge_sanity.md). No prompt/suite changes or acceptance exceptions were needed. Passing establishes the specified engineering readiness gate without a claim of general accuracy, human-expert validity or absence of bias on ambiguous tasks.

Fresh-suite charges are $0.032458 for Sonnet and $0.00062920704 for DeepSeek, totaling **$0.03308720704**. Including the first partial run's $0.005738 gives **$0.03882520704** cumulative project/stage spending across 27 API attempts (26 valid judgments and one reconciled $0 rejection). No unknown costs/reservations remain. A final account-key lookup reported $0.0388252 usage and $3.2111748 remaining, matching the more precise response ledger at the displayed account precision; an earlier lagging account lookup is also preserved. The full-precision remaining project API budget is $24.96117479296. These small sanity-case costs are not a full-benchmark affordability estimate.

Complete resume reused all 24 final successes with **zero new calls** and unchanged costs. The 276 offline tests and 36 subtests, unchanged dataset validation, lock check, generation dry-runs and wheel build pass. The environment-only egress bridge was retained with exact SDK requests, recorded attempts, raw responses and disabled retries; sanitized preflight, source/dispatch evidence and final billing lookup accompany the saved run. Reports can be regenerated offline from copied inputs without credentials or DeepEval imports. The protocol remains unfrozen, and M6 still owns final pilot configurations, token adequacy and full-run projections; the M4 judge configuration retains its planning-only metadata until explicitly prepared for the pilot.

**M5 is complete and stops for owner review. M6 and further paid work, commits and pushes remain unauthorized.** The approved provider change and restricted-network adjustment are documented; there is no change to the agreed experiment, datasets, roles, prompt, panel model IDs, threshold or analysis plan.

## 17. M6 completion and proposed protocol freeze (previous panel)

The owner accepted the M5 handoff, approved M6 implementation/public metadata retrieval, and subsequently authorized paid pilot work under a **$10 combined stage cap / $11 non-resetting key total limit**. The owner personally changed the key limit; all monetary and other account-setting changes remain owner-only. The owner offered additional spend if needed, but no increase beyond those limits was needed or applied. Public curl retrieval succeeded on 2026-12-13; complete six-model catalog/endpoint records are preserved in `configs/catalog/m6-2026-12-13/`. Model IDs, selected providers, prompts, datasets, roles, research design and dependencies are unchanged.

The pilot discovered response-capacity failures before scaling. Haiku, Qwen and Gemini generation requests exhausted 4096 tokens; DeepSeek judging exhausted 4096 and later 16384 tokens under its implicit high reasoning default. The owner approved a common **max_tokens=16384 for all four generators and both judges**, then an explicit **DeepSeek judge reasoning_effort=low**, with full sanity revalidation after the judge changes. The catalog advertises max/high/low/none for this DeepSeek model, not medium. All final comparisons use the same settings for a given model; no per-case quality tuning, silent fallback, selective tie imputation or desired-answer retry occurred.

Final generation configuration is `configs/generation.pilot-v5.yaml`: GPT/OpenAI, Haiku/Anthropic, Gemini/Google Vertex global and Qwen/Alibaba, with their existing medium/medium/medium/high reasoning settings. Final judging is `configs/judges.pilot-v3.yaml`: Sonnet/Anthropic with effort omitted, DeepSeek/DeepInfra FP8 with explicit low. The judge prompt remains pairwise-judge-v1 and strict A/B/TIE schema output; generation remains paired-user-v1. Dataset/role version 0.1 and all three data hashes are unchanged. Requested FP8 and endpoint restrictions are preserved without claiming returned precision/endpoint proof where those fields are absent.

`m6-pilot-generation-v5` contains all **40 valid generations**. `m6-pilot-evaluation-v7` contains all **40 base and eight reversed judgments**, with eight identical Sonnet requests reused and all DeepSeek results collected at the final effort. Final `m6-sanity-low-panel-v1` independently collected a complete fresh suite: each judge **12/12 correct and all 7 critical cases**, no retries. Generation, judging and sanity resume with zero new calls. All earlier profiles, partial cohorts, full sanity reruns and charges remain separate and preserved. One operator interruption before any curl dispatch is reconciled to $0 with explicit no-usable-response evidence; it is not an unknown billed call.

The saved offline path validates five task clusters, twenty pairs and every scheduled base/audit result. Pilot preference is 0.5625, judge agreement 13/20, and reversal consistency DeepSeek 4/4 and Sonnet 3/4. Those diagnostics verify plumbing/denominators, not a scientific result; pilots/sanity/development remain excluded from M7/M8 primary analysis. No bootstrap, t-test, kappa, research notebook or population inference was implemented in M6.

The recorded custom DeepEval arena metric/OpenRouter adapter remains authoritative and has live evidence for routing, disabled fallbacks, explicit settings, schema output and raw usage/cost capture. SDK/curl retries are disabled; application attempts remain bounded at three identical requests. The environment-only bridge owns actual HTTP delivery, durable reservations and no-replay dispatch markers. Final curl timeout was 240 seconds under a 300-second operator wait; the nominal pilot SDK timeout was 60 seconds. Proposed benchmark SDK timeout is 240 seconds to align future direct/bridge delivery with observed long requests, without changing inference bodies. Client latency includes orchestration and must not be presented as pure provider processing time.

All **326 tests and 36 subtests pass**. Dataset validation/hashes, lock/environment checks, offline wheel packaging and saved-artifact reproduction pass. There were no package/dependency updates. Final accepted-cohort response costs total **$0.56409932936**; all M6 development/sanity/pilot costs total **$0.90496188920**; project response-ledger costs total **$0.94378709624**, with no unknown bills or pending attempts. Independent account usage is $0.943787048. Two generation billing lookups show nine-decimal per-request truncation; applying that observed precision to every known journal charge exactly reproduces the account total. Preserve both views and the $0.00000004824 difference; never overwrite known response charges.

The [M6 report](m6_pilot.md), [freeze candidate](m6_freeze.proposed.json), [live summary](m6_live_status.json) and [full-run proposal](m6_full_run.proposed.json) give complete evidence. The central 880-call full-run projection is **$7.752212251293**, or **$9.69026531411625** with 25% contingency; including existing spending gives $10.63405241035625. Applying maximum observed outputs across tasks plus contingency gives **$22.79936795602750**; with prior costs and $1 headroom, $24.74315505226750 remains below $25 but leaves little margin. These are scenarios, not confidence bounds or guaranteed bills. The three-attempt stress scenario exceeds the project ceiling and is not authorized. All future dispatch remains subject to reservations, complete accounting and explicit stage limits; a blocked incomplete run must pause for owner review, never become a reduced cohort.

A **$12 initial shared M7 cap**, $14 total key limit and at least $13 available credit are proposed for review only. Current credit is $9.056212952 and key limit $11, so the full proposed stage allowance/headroom would require owner-handled funding/key changes. Proposed benchmark configs use the final inference profile, SDK timeout 240, a separate `m7-benchmark` stage and **$0 configured allowance**. The protocol/analysis candidate records 10,000 stratified task bootstrap resamples, MT19937 seed 20261213, percentile 95% intervals with linear quantiles, the agreed two-sided task-level t-test at alpha .05, and explicit null/reason handling for zero-variance t statistics and undefined kappa. Statistical implementation remains M8.

All engineering/live M6 deliverables are complete. **Stop for final owner approval of the protocol/settings freeze and intended full-run scope/spend. M7 execution remains separately unauthorized.** The token/effort choices were explicitly approved during the unfrozen pilot and revalidated; the transport/timeout choices are operational adaptations. No experimental-methodology deviation, account change by the agent, commit or push occurred. No additional paid requests or fresh sanity suites are authorized by this handoff.

## 18. Owner-selected balanced generators and frontier judging (prevalidation proposal)

The owner approved the model choices on 2026-12-13: **GPT-6.2 Sol, Claude Sonnet 5.5, Gemini 4 Neon and Qwen4 35B A3B** generate; **Claude Opus 5.5 and DeepSeek V4.1 Flash 1017** judge. Qwen remains the smaller/budget contrast. Proposed generator reasoning is medium/medium/medium/high; judging is Opus medium and unchanged DeepSeek low; all retain max_tokens 16384. Providers are OpenAI, Anthropic, Google Vertex global, Alibaba, Anthropic and DeepInfra FP8 respectively.

Model-choice approval does not authorize paid calls or declare the revised panel validated. Section 17 describes the completed previous panel, whose evidence and charges remain preserved. The [revision plan](m6_model_revision.md) specifies a complete fresh 24-case sanity suite, 20 new generator responses plus 20 exact cache hits, and 36 new pilot judgments plus 12 exact unchanged DeepSeek cache hits. The proposed additional cap is $3; revised configs have $0 allowance. No further calls, M7 execution, freeze, account change, commit or push is authorized.

Opus shares the Claude family with Sonnet; style/family preference remains possible. Both candidates in each pair share a generator and DeepSeek provides an outside-family view. Blinding, rubrics, audits, acceptance thresholds and analysis settings are unchanged. The revised panel must pass live sanity/pilot gates before final freeze.

A historical-token proxy puts the revised full run at $14.570981600442, or $18.21372700055250 with 25% contingency, excluding new M6 validation. This is not measured revised-panel evidence. The stress proxy exceeds $25; do not claim guaranteed completion or reuse the earlier $12 M7/$14 key proposal. Re-estimate after validation and obtain separate full-run approval; account changes remain owner-only.

## 19. Revised-panel validation complete and final review

The owner explicitly approved up to $3 additional M6 spending for the revised panel and proposed medium reasoning settings. All **80 new calls** completed with no retries/truncations: 24 fresh sanity, 20 Sol/Sonnet generations and 36 pilot judgments; 20 unchanged Gemini/Qwen answers and 12 unchanged DeepSeek judgments were reused exactly. Final runs are `m6-balanced-generation-v1`, `m6-balanced-evaluation-v1` and `m6-sanity-frontier-v1`. Both judges passed **12/12 and all 7 critical cases**. Every final run resumes with zero calls.

The fixed panel is GPT-6.2 Sol/Sonnet 5.5/Neon/Qwen generators and Opus 5.5/DeepSeek low judges, all max_tokens=16384, with Opus/Sol/Sonnet medium reasoning. Source/data/prompts/dependencies, pairing, rubrics, audit design, acceptance thresholds and analysis plan remain unchanged. Sonnet/Opus family overlap is disclosed. Final pilot agreement is 16/20, audits DeepSeek 4/4 and Opus 3/4; these are development diagnostics, excluded from benchmark findings.

Revision spending is **$0.63380695272**, all M6 **$1.53876884192**, project **$1.57759404896**. Independent key usage $1.577593986 exactly matches per-request nine-decimal truncation; no unknown costs or pending reservations remain. Account settings are unchanged, key $11/no reset. 326 tests/36 subtests, dataset validation, zero-call resumes, offline wheel build and relocated saved-artifact reproduction pass.

The [measured revised-panel report](m6_model_revision.md), [completion evidence](m6_model_revision.completed.json), [freeze proposal](m6_freeze.proposed.json) and [full-run proposal](m6_full_run.proposed.json) supersede earlier proposals for future work. Benchmark first pass is $11.991611700645, or $14.98951462580625 with 25% contingency; the stress scenario exceeds $25. A $17 M7 cap, $20 key total and $18 available credit are proposed only, with benchmark configs still $0. Completion within the unchanged $25 ceiling is not guaranteed; replan judging after generation and pause for owner review on budget/validity failures. Account changes remain owner-only.

**All revised-panel M6 engineering/live deliverables are complete. Stop for final owner protocol/settings freeze and intended M7 scope/budget review. No further paid calls or M7–M9 execution is authorized.** The protocol remains unfrozen until explicit final owner approval.

## 20. Owner acceptance and protocol freeze

The owner explicitly approved M6 on 2026-12-13. M1–M6 are accepted. This records the reviewed final experiment as **protocol version 1.0, frozen**, including the validated Sol/Sonnet/Neon/Qwen generator and Opus/DeepSeek judge settings, unchanged datasets/roles/prompts, pairing/audit design, task-level aggregation, analysis defaults and operational policies. No new experimental choice or inference setting was introduced by recording acceptance.

The [acceptance record](m6_acceptance.json) and [approved freeze](m6_freeze.approved.json) bind the reviewed proposal and exact current inputs. Reviewed version 0.11 and the preacceptance report are archived so the original proposal remains verifiable. Frozen benchmark [generation](../configs/generation.benchmark.frozen.yaml) and [judging](../configs/judges.benchmark.frozen.yaml) configurations differ from their reviewed counterparts only in status `frozen`; both retain **$0 M7 allowance**. Completed pilot/sanity configurations and manifests are preserved unchanged.

**M7 execution and spending require separate approval.** M6 acceptance does not approve the proposed $17 stage allowance, $20 key total, $18 available-credit target, paid calls, account changes, commits or pushes. Future budget activation must use a separately approved execution configuration preserving the frozen inference settings; it does not permit changes to models, providers, prompts, data, analysis or methodology. Any actual experimental amendment requires explicit owner review and a new version. Account-setting changes remain owner-only. Stop at the accepted M6 boundary.

### Amendment history

| Version | Date | Change |
|---|---|---|
| 0.1 | 2026-12-10 | Initial M1 protocol from owner-approved design and plan; fixed M2 data contracts, recorded public compatibility findings and provisional candidates, and assigned remaining choices to later milestones. No change to agreed scope or authorization. |
| 0.2 | 2026-12-10 | Recorded owner-approved M2 delivery, dataset/role version 0.1, offline verification and the M2 boundary. No changes to agreed field contracts, roles, methodology, counts, budget or model choices. |
| 0.3 | 2026-12-10 | Recorded owner-approved M3 delivery and accepted M2 handoff; locked runtime, provisional generation settings, public metadata, mocked transport findings, operational safeguards, acceptance evidence and M3 boundary. No changes to agreed experiment, datasets, roles, counts, budget ceiling or candidate model IDs. |
| 0.4 | 2026-12-10 | Recorded accepted M3 handoff and owner-approved M4 evaluator, prompt/contracts, independent judge order/shared audit schedules, persistence/accounting, minimal offline analysis, provisional metadata limitation and M4 boundary; the owner subsequently accepted the completed M4 delivery. No changes to datasets, roles, agreed methodology, candidate panel or spending authorization. |
| 0.5 | 2026-12-12 | Recorded approved M5 implementation, sanity commands/contracts, fresh full-suite identities, offline evidence, complete public judge snapshots and proposed stage estimate/cap. Live execution and M5 acceptance remain pending separate authorization. No changes to datasets, roles, judge prompt, panel, experiment or spending authorization. |
| 0.6 | 2026-12-12 | Recorded explicit $3.25 live-suite approval, matched key cap, two correct Sonnet results, direct DeepSeek privacy-policy routing rejection, environment-only egress bridge and $0.005738 reconciled spending. Recovery via the same model/Google Vertex and a fresh full suite is proposed for owner approval; no provider/privacy/prompt change executed. M5 remains blocked. |
| 0.7 | 2026-12-12 | Recorded the owner-approved DeepInfra FP8 endpoint/full-suite recovery, both judges' 12/12 and 7/7 critical passes, 24 fresh calls/no retries, preserved first attempt, zero-call resume and $0.03882520704 cumulative spend. M5 complete for owner review; M6 and additional spending remain unauthorized. No prompt/dataset/role/model-ID/methodology changes. |
| 0.8 | 2026-12-12 | Recorded accepted M5 handoff and approved M6 offline implementation: explicit zero-budget pilot configs, combined planning/saved reporting, projections, frozen-status support and proposed analysis defaults, recorded environment bridge and 317 tests/36 subtests. Metadata refresh failed DNS/escalation; dated inputs retained. $10 stage/$11 key limits are proposed only. No new paid calls; live pilot, final freeze and M7 approval remain pending. |
| 0.9 | 2026-12-13 | Recorded complete authorized M6 live pilot, common 16384-token ceiling, explicit DeepSeek low effort and full sanity revalidation, preserved failures/cancellation, zero-call resumes, offline diagnostics, 326 tests/36 subtests, $0.94378709624 reported project cost with billing-precision evidence, and final freeze/full-run budget proposals. Owner freeze review and M7 authorization remain pending. |
| 0.10 | 2026-12-13 | Owner selected Sol/Sonnet/Neon/Qwen generators and Opus/DeepSeek judges. Prepared zero-budget profiles, fresh metadata, exact-cache validation plan and historical-token scenarios. Paid revalidation, measured revised-panel projection, final freeze and M7 remain pending. |
| 0.11 | 2026-12-13 | Completed separately approved revised-panel validation: 80 calls, 32 exact cached responses, both judges 12/12 and 7/7 critical, no retries/truncations, zero-call resumes, $0.63380695272 additional spend and $1.57759404896 project total. Refreshed measured forecast/freeze proposal; final owner review and M7 authorization remain pending. |
| 1.0 | 2026-12-13 | Owner accepted M6. Froze the reviewed protocol/settings/analysis specification without changing inference, data, prompts, source, dependencies or budgets. Added exact reviewed-input archives and frozen zero-budget benchmark profiles. M7 scope/spending/execution and all account actions remain separately unauthorized. |
