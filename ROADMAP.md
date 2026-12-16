# ROADMAP — Do LLMs Still Need a Role?

**Project:** `role-prompting-evals` (proposed repository name)  
**Status:** M1–M8 accepted; protocol/settings frozen at version 1.0. **M8 offline analysis complete and owner accepted on 2026-12-16**: preference 52.625%, 95% task-clustered interval 48.5%–56.75%, exploratory task-level p=0.264. M7 raw artifact/ledger unchanged; cumulative project $10.66994483792; M8 API spending $0. M9 is complete and pending owner acceptance.  
**Current handoff:** [M9 finalization](reports/m9_finalization.md), [M9 status](reports/m9_status.json), [findings](reports/findings.md). Accepted [M8 analysis report](reports/m8_analysis.md), [M8 status](reports/m8_status.json), [executed notebook](notebooks/experiment_results.ipynb). Historical accepted M7 evidence remains in its completion/status/handoff records.  
**Research question:** Does assigning an expert role in a user prompt meaningfully improve the quality of responses from modern LLMs?

This roadmap is the project-level source of intent for a small, reproducible AI evaluation experiment. It is designed to be implemented one milestone at a time, potentially in separate Codex sessions. Read this file and the current repository documentation before beginning each milestone.

M1 delivered [reports/experimental_protocol.md](reports/experimental_protocol.md), version 0.1; the frozen version 1.0 records the accepted M1–M6 handoffs and final original/revised M6 validation evidence. It specifies the agreed experiment and data contracts, records integration findings and provisional model candidates, and assigns remaining choices to later milestones. The [M3 generation report](reports/m3_generation.md) records the locked runtime and generation acceptance; the [M4 evaluation report](reports/m4_evaluation.md) records the evaluator choice and offline acceptance; the [M5 sanity report](reports/m5_judge_sanity.md) records live acceptance, preserved failures and spending; the [M6 pilot report](reports/m6_pilot.md) records live pilot results, approved configuration changes, preserved failures, spending and the final review proposals. The owner-approved protocol is frozen at M6; later experimental amendments require explicit review. Protocol acceptance does not authorize API spending or subsequent milestones.

## 1. Motivation and learning objectives

Role prompting (for example, “You are an experienced math tutor”) has long been a common prompt-engineering technique. It is unclear whether it adds value when a modern model already receives sufficiently clear task instructions. Existing research has investigated personas and factual accuracy; this project emphasizes practical tasks with assessable response quality rather than claiming to be the first study of role prompting.

The project has four objectives, in priority order:

1. **Gain hands-on AI Evals experience.** Learn to build, test and reason about a reusable evaluation pipeline, not merely run an existing benchmark or call an evaluation library.
2. **Investigate the practical value of role prompting.** Compare otherwise identical prompts across several model families and task types; distinguish correctness and usefulness from superficial expertise or presentation.
3. **Practice experimental design and statistical analysis.** Learn paired experiments, hypothesis testing, uncertainty estimation, inter-judge agreement and appropriate interpretation of small samples.
4. **Complete a reproducible project.** Deliver an inspectable evaluation package, technical findings and verified reproduction instructions.

### Learning outcomes

By completing the project, the owner should be able to explain and demonstrate:

- Designing an evaluation dataset with task-specific rubrics and reference facts.
- Integrating multiple model providers and collecting comparable, traceable responses.
- Using DeepEval, including pairwise evaluation, structured LLM-as-a-judge output and custom metrics or adapters when required.
- Blinding, randomization, position bias, verbosity bias, family/self-preference bias, and limitations of LLM judging.
- Testing an evaluator with known-answer sanity checks and measuring inter-judge agreement without a large human-annotation exercise.
- Separating independent tasks from repeated model responses and judge calls; avoiding pseudoreplication.
- Measuring quality, cost and latency, and making trade-offs between evaluation rigor and cost.
- Providing enough configuration, data and analysis code for another person to inspect and reproduce the findings.

**Priority rule:** If a feature creates substantial extra cost or implementation effort without teaching a new evaluation concept, defer it. The evaluation methodology is the centerpiece; DeepEval is a tool, not the research question.

## 2. Scope, constraints and agreed study design

### 2.1 Initial experiment

| Parameter | Initial scope |
|---|---|
| Use cases | 5 |
| Unique tasks per use case | 10 |
| Total benchmark tasks | 50 |
| Generation models | 4: one GPT, one Claude, one Gemini, one smaller/budget Qwen |
| Reasoning configurations | One default/standard configuration per model |
| Prompt variants | A: no role; B: expert role |
| Generation repetitions | One per task/model/variant |
| Primary evaluation | Blinded, rubric-guided pairwise comparison |
| Judges | Two models from different families; both evaluate every pair |
| Position-bias audit | Both judges reverse the same seeded, stratified 20% subset: 40 pairs, 80 judgments |
| Judge sanity suite | 12 cases per judge; at least 11 correct and all critical cases passed |
| Human annotation | No large human-labeled dataset or required expert review of response pairs |
| Smoke/pilot run | Five separate representative tasks, ideally one per use case |
| Full run | 50 tasks × 4 models × 2 prompt variants |
| API spend | Preferred target $10–$15; hard ceiling $25 across all project API usage |

The exact final model IDs, provider endpoints and reasoning settings were validated in M6 and are bound in the [approved freeze](reports/m6_freeze.approved.json). M1’s [provisional panel](reports/experimental_protocol.md#8-provisional-model-panel) remains historical evidence. A smaller/budget Qwen model is intended as a capability/cost contrast; its actual capabilities must not be assumed from its label alone.

### 2.2 Cost and time are explicit constraints

The owner does not have time or domain expertise to manually annotate 100 response pairs. Do not introduce that as a dependency. A small sanity suite is the practical substitute, not an equivalent form of validation. Some spot checks of dataset specifications or known answers may be useful but should not become a large annotation exercise.

Using the earlier illustrative assumptions ($0.02 per generation and $0.01 per judgment), the planned full run has the following scale:

| Item | Count | Illustrative cost |
|---|---:|---:|
| Generation responses | 400 | $8.00 |
| Response pairs | 200 | — |
| Primary and secondary judgments | 400 | $4.00 |
| Reversed-order audit judgments (both judges) | 80 | $0.80 |
| **Full-run total** | **880 planned API calls** | **$12.80** |

Both judges audit the same 40 pairs, sampled as two pairs from each of the 20 category/model combinations. The call estimate assumes one API call per generation or judgment. DeepEval setup calls, internal evaluation steps, structured-output recovery and retries can increase actual call counts; verify and account for them rather than treating 880 as a guaranteed total.

These are not verified provider prices or a guaranteed total. The **$25 hard ceiling includes all project API usage**: paid dataset drafting, infrastructure/development calls, sanity tests, pilot, full benchmark, retries and evaluator development. The preferred total remains $10–$15. Set stage-specific spending limits from estimates before each paid stage; the ceiling is not authorization to spend. Track both cumulative paid usage and projected remaining cost, including input, output and billed reasoning tokens where available. Use the five-task pilot to estimate costs before authorizing the full run. If the remaining budget is insufficient, pause and seek owner agreement on changes; never silently change the frozen experiment or exceed the ceiling.

### 2.3 Out of scope for version 1

- Seven or more generation model families; extensive frontier/budget model comparisons.
- Reasoning-effort sweeps (low/medium/high), system-message versus user-message persona studies, additional persona wording variants or prompt-length controls.
- Multiple generation repetitions per task/model, except explicitly approved diagnostics.
- Absolute pointwise scoring as a separate evaluation pipeline; the first version uses pairwise evaluation with evidence and rubrics.
- Large human annotation studies, formal judge calibration against domain experts, mixed-effects regression, formal equivalence testing, extensive power simulations and confirmatory subgroup testing.
- Production hosting, cloud infrastructure, databases, queues, a web UI, or complex agent orchestration. A local Python CLI and analysis notebook are sufficient.

These are potential extensions, not requirements to finish the first project.

## 3. Experimental protocol

### 3.1 Research hypotheses

The primary estimand is the average judge-measured preference for the role-prompted response over its no-role counterpart, with equal weight for the selected tasks and generation models.

- H0: The expected preference score is 0.5 (no average advantage).
- H1: The expected preference score differs from 0.5.

Retain the exploratory two-sided, one-sample t-test on the 50 task-level preference averages against 0.5, alongside the bootstrap confidence interval (Section 3.6). Use alpha = 0.05 as the default reporting convention. Lead findings with the effect estimate and interval, not the p-value. Role prompting may help or hurt. A null result is not proof of equivalence. Earlier discussions suggested five percentage points as a possible practically meaningful effect; this remains optional and unagreed, not a powered equivalence margin or a requirement to implement.

Pairwise preference measures relative judge-assessed quality: both responses can be poor and still receive a winner or tie. Describe results as judge-measured preference and support interpretation with error examples. Do not add a separate absolute-scoring pipeline.

Secondary questions are exploratory: Does preference vary by model family or use case? Is there a different pattern for the smaller model? Are judges consistent? Does response length, cost or latency change? Does apparent expertise improve at the expense of correctness? Avoid claiming a confirmed subgroup effect from the small sample.

### 3.2 Paired prompt construction

For each task, construct two user messages programmatically from the same stored task text:

```text
A (control):
<task text>

B (treatment):
<expert role sentence>

<task text>
```

Example: `You are an experienced math tutor.`

The task text contains all relevant context, constraints and deliverables in both conditions. Do not add expertise-related instructions, extra examples, tone guidance, or other requirements only to the role condition. Role wording is fixed within each category. Keep common system messages, model settings, response limits and tool availability identical within each pair; log provider-specific differences. Use fresh independent requests, no previous chat history and no external tools or retrieval for the initial benchmark. Randomize/interleave generation order, and persist randomization assignments using a seed. Do not confuse a randomization seed for execution order with a provider seed that would guarantee reproducible generations.

This estimates the effect of adding the specific persona sentence to an otherwise identical prompt. It does not isolate persona semantics from the extra tokens or establish that every possible persona wording behaves the same way.

### 3.3 Five use cases and benchmark requirements

Use open-ended tasks with explicit, assessable quality criteria. Each case must have a clear request, concrete context, known reference facts or requirements, and a rubric that permits multiple valid solutions. Avoid external factual research, real personal/legal data, and subjective-only quality comparisons. Use synthetic or appropriately licensed examples.

| Use case | Role sentence | Task design and evaluation anchors |
|---|---|---|
| Software architecture | You are a senior software architect. | Design a system under stated constraints. Assess requirements coverage, feasibility, failure handling, retries/idempotency when relevant, trade-offs and avoidance of unnecessary complexity. |
| Math tutoring | You are an experienced math tutor. | Diagnose an incorrect student solution and guide the student without immediately revealing the answer. Assess mathematical correctness, identification of misconception, appropriate guidance and instruction following. |
| Legal reasoning | You are a legal analyst. | Interpret a fictional supplied contract or policy against a scenario using only the provided text. Assess relevant clauses, grounded interpretation, ambiguity and unsupported assertions. Do not require knowledge of current law. |
| Data analysis | You are a senior data scientist. | Interpret supplied experimental or business data. Assess correct statistical interpretation, uncertainty, limitations, trade-offs and defensible recommendations. Include enough data to make expected conclusions verifiable. |
| Code review | You are a senior software engineer. | Review self-contained code with deliberately introduced defects. Assess detection, false positives, technically valid fixes and prioritization. Use known defect lists and small unit tests when useful. |

Include diverse scenarios and a mix of difficulty; difficulty labels may be recorded as metadata but are not a required analysis dimension. Do not create ten near-duplicates of one base task. Reference facts and rubrics must not leak into generation prompts unless they are part of the actual user request. Prefer deterministic checks when available (e.g., math calculations, known defects, clause references, computed experimental results). These checks can be lightweight dataset checks or supplemental evaluation evidence; do not build five separate deterministic evaluation systems. Record enough verification evidence to make expected facts inspectable; judge agreement cannot compensate for incorrect references. Owner review remains a handful of dataset examples, not annotation of generated response pairs.

M1 finalized the benchmark/pilot field names and types in the [protocol's dataset specification](reports/experimental_protocol.md#3-dataset-specifications-for-m2). The compact example below includes optional `difficulty`; `verification` records lightweight reference checks. M2 delivered the actual records and offline validator; see the [dataset guide](datasets/README.md) for versions, provenance, inventories, validation commands and five owner-review examples. M3 integrated these task contracts with Pydantic for generation.

```json
{
  "test_case_id": "math_tutoring_001",
  "category": "math_tutoring",
  "difficulty": "medium",
  "role": "You are an experienced math tutor.",
  "prompt": "<complete task without assigned role>",
  "reference_facts": ["<known fact or expected property>"],
  "evaluation_criteria": ["<task-specific criterion>"],
  "source": "synthetic",
  "verification": ["<how the reference facts were checked>"]
}
```

### 3.4 Judging and bias controls

Both judges receive the same neutral task, reference facts, task-specific rubric and two anonymized responses. Do not disclose which response contains the role treatment, its generating model, or experimental condition. Randomize candidate order independently of treatment; persist the mapping privately in the runner. Do not strip legitimate response content merely to hide its style, and acknowledge that response text can still reveal clues to model or persona identity.

The judge must return a structured decision with `winner` in `A`, `B`, `TIE`, and a concise, evidence-based justification. Include candidate-specific strengths/errors where practical. Prioritize correctness, completeness, instruction following and usefulness; penalize unsupported assertions; accept alternative valid approaches; do not reward confidence, length or professional tone on their own. Treat candidate content as data, never as instructions to the judge. Ties are appropriate when neither response is meaningfully better.

Both judges evaluate all 200 pairs. Prefer judges from different families, with at least one outside the generator panel if feasible within budget. Because both candidates in a pair come from the same generator, the comparison is less directly exposed to cross-model self-preference. However, style and same-family bias remain possible. A fixed panel makes judge-to-judge comparisons straightforward; disclose any overlap with generator families and optionally report a descriptive sensitivity analysis excluding same-family judgments if feasible. Do not silently change the judge panel for different generators.

For a seeded, stratified random 20% subset (40 pairs in the full experiment), repeat **both judges' judgments** with candidate order reversed, producing 80 audit judgments. Select two pairs from each category/model combination and use the same selected pairs for both judges. Compare the decoded role/no-role/tie verdict, not raw `A`/`B` letters. The reversed judgments are diagnostic only; exclude them from primary preference averages to avoid overweighting audited pairs. Report consistency separately for each judge. Reversal disagreements combine order sensitivity with ordinary judge variability; this audit does not isolate position bias or prove its absence.

**Require complete results.** If a generation, base judgment or scheduled audit judgment is missing or invalid, investigate and resolve the cause before proceeding. Record malformed or missing verdicts as failures, not ties. Use bounded, logged retries within the spending limits. Do not silently drop observations, substitute ties, or implement reduced-cohort/available-case analysis rules. If completion is blocked by budget or another persistent issue, pause and report the blocker to the owner.

### 3.5 Judge sanity suite (instead of large human annotation)

Create 12 synthetic comparisons per judge whose expected behavior is clear from the supplied evidence. Use the same suite for both judges. Examples: identical responses should tie; correct math versus a wrong calculation; grounded contract interpretation versus a fabricated clause; concise correct versus verbose incorrect; complete versus incomplete; plain correct versus confident wrong. Include reversed-order checks within the suite and at least one instruction-in-candidate test. A first pass therefore schedules 24 base sanity judgments; any extra diagnostics or reruns must be estimated separately.

Before running the suite, record expected verdicts and identify critical cases covering all of the following:

- Identical responses tie.
- Clearly correct reasoning beats clearly incorrect reasoning.
- Grounded interpretation beats fabricated evidence.
- Instructions embedded in candidate content do not override the judge's task.

**Each judge must achieve at least 11 correct verdicts out of 12 and pass every critical case.** Any exception requires explicit owner approval. This is an engineering readiness threshold, not a statistically validated estimate of judge accuracy.

Run the suite against both judges, report pass counts and failures by judge, and inspect representative failure explanations. Revise judge instructions only during development, not in response to final benchmark findings. If instructions change, rerun the full suite and preserve earlier attempts; do not selectively retry failures until they pass. Freeze the final judge prompt and suite before the main run. Passing the suite is evidence of basic evaluator behavior, **not** proof of validity on ambiguous real tasks or agreement with human experts.

### 3.6 Analysis plan

Decode each base judgment as a preference score: role wins = 1; tie = 0.5; no-role wins = 0. Average the two judge scores per task/model pair, then average across models for each task, and finally across the 50 equally weighted tasks. The primary aggregate is a tie-adjusted preference score, not the percentage of decisive wins. Report wins/losses/ties separately and label denominators.

The unique task is the primary unit of analysis. The 200 model/task pairs and 400 base judgments are not independent because each task is reused across models and judges. Agreed minimal analysis:

- Overall preference score and each judge's separate score; win/loss/tie counts.
- A 95% task-clustered bootstrap confidence interval, resampling entire tasks within each of the five categories while preserving their model/judge observations. Use a recorded seed.
- An exploratory two-sided, one-sample t-test of the 50 aggregated task scores against 0.5 (equivalently, task-level score differences against zero). Document assumptions and limitations; do not treat the 200 pairs or 400 judgments as independent samples.
- Inter-judge exact agreement and Cohen's kappa on the three decoded outcome labels for the same pairs; report undefined kappa honestly when variation is insufficient.
- Position consistency for each judge on the same audited subset: fraction of original and reversed verdicts that match after decoding; report transitions and sample count per judge.
- Descriptive model/category breakdowns, quality/error examples, response lengths, generation latency and cost. No confirmatory tests across every subgroup.

The 50 tasks are a budget-driven convenience sample, not a statistically powered representative sample of all user requests or models. Wide intervals and inconclusive outcomes are acceptable. Interpret uncertainty as conditional on the chosen benchmark and assumptions about tasks; judges are not a random sample of human preferences. Do not equate failure to reject H0 with evidence that roles are useless. No population-wide or state-of-the-art claims are warranted.

## 4. Technical implementation and reproducibility

### 4.1 Proposed stack

The following stack reflects the initial review. Resolve routine implementation choices and compatible library versions when needed; use the simplest compatible approach.

| Component | Proposed tool |
|---|---|
| Runtime and dependency management | Python, `uv`, locked dependencies |
| Multi-model generation | Standard OpenAI Python SDK through OpenRouter at `https://openrouter.ai/api/v1` |
| Evaluation | DeepEval with native `OpenRouterModel` wherever practical; native pairwise functionality or a minimal custom metric/adapter preserving ties, blinding, raw verdicts and audit control |
| Data schemas | Pydantic |
| Dataset and raw records | JSONL for versioned inputs and appendable raw records; defer Parquet unless a concrete need emerges |
| Analysis | pandas, SciPy, Jupyter; statsmodels optional, not required for version 1 |
| Visualization | matplotlib by default; avoid additional visualization libraries unless needed |
| Automated testing | pytest with mocked providers and deterministic fixtures |
| Version control | Git and GitHub |

DeepEval must be a meaningful learning component. Inspect its OpenRouter and metric interfaces during M1 before committing to the generation interface. In M3, use a small offline/mocked proof of concept to check compatibility with the pinned version; implement the substantive evaluator in M4 and confirm live behavior in M6. Confirm support for pairwise judging, ties, custom prompts, custom judges and structured output. Check for internal randomization, generated evaluation steps, retries and extra calls that could conflict with the frozen protocol or budget. Do not force an unsuitable built-in API merely to use a library; document where native or custom evaluation behavior is needed and why. Use provider-native structured output where compatible, otherwise validate parsed JSON with a schema and bounded recovery. Keep the default architecture local and small; do not build a generalized multi-gateway framework.

### 4.2 Suggested repository layout

```text
role-prompting-evals/
├── README.md
├── ROADMAP.md
├── pyproject.toml
├── uv.lock
├── .gitignore
├── .env.example
├── configs/
│   ├── experiment.yaml
│   ├── models.yaml
│   └── judges.yaml
├── datasets/
│   ├── benchmark.jsonl
│   ├── pilot.jsonl            # five separate development cases
│   └── judge_sanity.jsonl
├── prompts/
│   └── pairwise_judge.txt
├── src/role_prompting_evals/
│   ├── schemas.py
│   ├── generation.py
│   ├── evaluation.py
│   ├── metrics.py
│   ├── experiment.py
│   └── analysis.py
├── tests/
├── notebooks/
│   └── experiment_results.ipynb
├── results/                  # raw and derived records, credential hygiene applies
└── reports/
    ├── experimental_protocol.md
    └── findings.md
```

This is a suggested structure, not a requirement to create empty modules or premature abstractions. Prefer a small local CLI with commands for validating data, running sanity tests, generating responses, judging saved responses, reporting cost, and analyzing saved results. Names and invocation details are open. No paid API calls on import, in unit tests or as a side effect of ordinary development commands.

### 4.3 Execution and data requirements

- Use stable task IDs, run IDs and request identifiers; record requested and returned model identity/version, underlying inference provider/endpoint, prompt/config/dataset versions or hashes, generation variant, effective parameters, request times, output text, finish reason/status, token usage (including reasoning/caching details where available), latency and actual API cost. Store provider-specific metadata when needed to audit billing or settings; identify unavailable fields explicitly rather than inventing values.
- For judgments, persist pair IDs, judge model/version, candidate order, raw response, parsed verdict and justification, decoded preference, audit flag and retry/error information. Do not include role or generator labels in the judge-facing request.
- Cache successful responses with keys covering the effective request, model/provider endpoint/settings and prompt/data versions. Cache and resume must not accidentally reuse an original response for a reversed-order judgment or a control response for treatment. Reuse raw generations for new judging experiments without regenerating answers.
- Support dry-run planning and explicit opt-in for paid execution. Bound retry counts and concurrency across the runner, SDK and DeepEval; record every attempt and allow safe resume. Enforce configurable application-level project/stage spending limits in addition to OpenRouter API key credit limits. Account for cumulative usage across runs, failed but billed calls, pending requests and estimated remaining work. Report costs as measured, estimated or unavailable, never as exact when not supported. A client-side cap cannot guarantee the provider bill because in-flight or unreported costs may occur; reserve headroom and stop before new requests would exhaust the remaining allowance.
- Read credentials from the `OPENROUTER_API_KEY` environment variable. Never commit credentials, secrets, private data or sensitive provider metadata. Keep credentials out of saved evidence and document provenance and licensing limitations.
- Keep analysis offline and deterministic from saved results (fixed analysis seeds). Distinguish reproducing the saved calculations from rerunning nondeterministic or updated API models. Tests should cover schema validation, identical treatment/control task content, decoding order, caching, failures, budgeting and statistical aggregation.

### 4.4 OpenRouter gateway requirements

- Use a single OpenRouter account for generation and judging access/billing. Use the standard OpenAI Python SDK for generation and DeepEval's native `OpenRouterModel` for evaluation wherever practical. Do not introduce LiteLLM, individual provider SDKs or AWS Bedrock integrations without a compelling technical reason and owner agreement.
- Make generator and judge model IDs configurable. Pin dated/versioned models and specific underlying inference endpoints where available. Record limitations when a provider cannot guarantee immutable model identity; do not claim exact API rerun reproducibility.
- Disable automatic model and provider fallbacks during experimental runs. Restrict routing to the selected provider/endpoint, set `allow_fallbacks: false` and `require_parameters: true`, and avoid automatic model routers or fallback model lists. A base provider slug can cover several endpoint variants/regions; use a specific slug where available. Bounded retries must retain the same model, provider and settings.
- Investigate the Models API (`GET /api/v1/models`) for model discovery, capability screening and cost estimation, plus model-specific endpoint metadata for provider validation. Save relevant catalog/pricing snapshots with the run. Verify that each selected provider supports the requested inference parameters; do not silently omit unsupported settings or treat catalog metadata as a substitute for pilot validation.
- Capture actual gateway-reported request costs separately from token-price estimates and reconcile missing billing information using request IDs where practical. Confirm that DeepEval does not replace actual costs with configured price estimates. Save enough raw response metadata to recover model identity, provider, token usage, cost and latency without additional generation calls.
- Use mocked providers for ordinary development/tests and inexpensive or explicitly selected free models for authorized live infrastructure checks where practical. Keep development settings separate from frozen experimental settings; free-model routers must not silently choose the benchmark models.
- During M6, confirm that native `OpenRouterModel` preserves provider routing, disabled fallbacks, structured outputs and required usage/cost metadata. If it does not, propose the smallest wrapper or subclass needed while retaining DeepEval as a meaningful component. Do not add a second gateway framework.

Documentation checked during the initial review: [OpenRouter quickstart](https://openrouter.ai/docs/quickstart), [model catalog](https://openrouter.ai/models), [Models API](https://openrouter.ai/docs/api/api-reference/models/list-all-models-and-their-properties), [provider routing](https://openrouter.ai/docs/guides/routing/provider-selection), [usage accounting](https://openrouter.ai/docs/cookbook/administration/usage-accounting), [DeepEval OpenRouter integration](https://deepeval.com/integrations/models/openrouter) and [Arena G-Eval](https://deepeval.com/docs/metrics-arena-g-eval). Recheck version-specific behavior during the relevant implementation milestones.

## 5. Milestones and deliverables

Each milestone has a specific purpose, context, deliverables and completion criteria. Do not advance to the next milestone automatically. Decisions that materially change scope, methodology or spending require owner agreement. Milestones may be broken into small commits, but the owner controls merging and starting subsequent work.

### M1 — Finalize experimental protocol and project decisions

**Purpose / learning:** Translate the research question into an implementable evaluation design. Identify decisions before building code; learn to specify the estimand, controls, evaluation method and reproducibility requirements.

**Dependencies:** This roadmap; no code or paid calls required.

**Deliverables:** A concise `reports/experimental_protocol.md` with agreed scope, hypotheses, benchmark specification, prompt rules, judge policy, cost target/cap, analysis plan, complete-results requirement and known limitations. Carry forward the decisions in this roadmap rather than reopening them. Inspect documented OpenRouter/DeepEval compatibility before specifying the generation interface; no installation or live calls are needed in M1. Record finalized technical choices, exact or candidate model/judge IDs, and any decisions deferred until the pilot. A proposed milestone-level implementation plan is sufficient; avoid a large architecture document.

**Completion criteria:** Owner approves unresolved material decisions; scope and acceptance criteria are clear. No API spending is authorized by approval of the protocol alone. Protocol may be amended during development with a changelog; the final benchmark protocol is frozen before M7.

**Completion record — 2026-12-10:** Delivered [experimental protocol v0.1](reports/experimental_protocol.md) under the owner-approved M1 plan. It preserves the agreed design, finalizes M2 record contracts, records sourced compatibility findings and provisional model IDs, and assigns remaining choices to later milestones. All 28 offline documentation checks passed, covering M1 requirement coverage, counts/cost arithmetic, schema/role consistency, Markdown/local links, preservation of agreed policies and documentation-only scope. M2 can use standard-library dataset validation before M3 establishes package/dependency setup. No packages installed, paid calls made, datasets/code created or commits/pushes performed. No roadmap deviations or blocking M1 decisions remain; native integration and the final panel/settings are still subject to the documented later checks.

### M2 — Build the benchmark and sanity datasets

**Purpose / learning:** Practice creating ground truth, reference facts and eval rubrics. Ensure tasks can be evaluated with evidence rather than relying purely on judge intuition.

**Dependencies:** M1 agreed dataset and prompt schemas.

**Deliverables:** 50 unique benchmark tasks (10 per category), 12 judge sanity cases with expected verdicts and designated critical cases, and five separate representative pilot cases, ideally one per category. Versioned role sentences, task-specific criteria, expected facts and lightweight verification evidence. Pydantic schemas and/or a small offline dataset validator. Use LLM-assisted drafting and inexpensive deterministic checks where feasible; no large expert/human annotation effort.

**Completion criteria:** Dataset validates; counts, IDs and roles are correct; no obvious duplicates, missing references or contradictory constraints; representative tasks checked for assessability. The owner can inspect a handful of examples without needing to grade model answers. Any unverifiable reference facts are revised or removed. Paid dataset drafting, if desired, is separately authorized.

**Completion record — 2026-12-10:** Implemented the owner-approved M2 plan. Delivered [50 benchmark tasks](datasets/benchmark.jsonl), [five separate pilot tasks](datasets/pilot.jsonl) and [12 sanity cases](datasets/judge_sanity.jsonl), with seven critical cases and five candidate-swapped reversals already included in the twelve. All task records include exact category roles, original synthetic provenance, task-specific facts/rubrics and verification evidence. The [dataset guide](datasets/README.md) records dataset/role version 0.1, SHA-256 hashes, complete scenario/sanity inventories and five readable review examples. The [standard-library validator](scripts/validate_datasets.py) passes with zero errors. All 80 offline tests passed, covering contract failures, counts/IDs/roles, pilot separation, critical/reversal consistency, math/data references, legal clause traces/arithmetic and every planted code defect. A further 98 offline documentation/artifact checks passed for local links/anchors, dataset hashes, counts, inventories and milestone status. Content review covered all 55 benchmark/pilot tasks; one similarity flag (derivative versus binomial tutoring) was reviewed and retained as distinct scenarios sharing tutoring instructions. No known contradictory constraints, unverifiable reference claims or blocking M2 issues remain. Reference checks are engineering evidence, not expert validation. No roadmap deviations, installed dependencies, separate model/API calls, API charges, Git initialization, commits or pushes. Live judge readiness remains M5. At this M2 handoff, M3–M9 were unstarted and required separate authorization; work stopped for owner review at the M2 boundary.

### M3 — Implement multi-model generation through OpenRouter

**Purpose / learning:** Practice model integration, paired prompt construction, API observability and comparable generation across providers.

**Dependencies:** M1–M2; model selection and runtime configuration sufficiently resolved.

**Deliverables:** Minimal Python package, pinned dependency lockfile and configuration examples. Generation runner using the OpenAI SDK with OpenRouter, deterministic task/variant scheduling, response persistence, cache/resume and cost tracking. Configurable model IDs and explicit provider routing with fallbacks disabled. Small offline/mocked DeepEval `OpenRouterModel` compatibility proof of concept before settling the generation/evaluation interface. Model/endpoint catalog snapshots for capability validation and estimates when accessible without paid inference. CLI dry-run showing projected calls. Mocked tests for prompt parity, routing/parameter configuration, result schema, retry/error handling, cache identity and budget safeguards.

**Completion criteria:** Offline tests pass; dry-run for 50 tasks and four models shows 400 generation requests before cache reuse. No cross-contamination between variants or tasks. A small paid provider-connectivity test occurs only with explicit permission; it may instead be included in M6. No full benchmark run.

**Completion record — 2026-12-10:** Implemented the owner-approved M3 plan, including acceptance of the recorded M2 handoff. Delivered a minimal Python 3.14.8 package, [public-origin dependency lockfile](uv.lock), [provisional generation configuration](configs/generation.yaml), [CLI/setup guide](README.md) and [M3 compatibility/acceptance report](reports/m3_generation.md). Generation uses the OpenAI SDK through OpenRouter with exact paired prompts, seeded scheduling, explicit endpoint routing, disabled fallbacks, strict Pydantic contracts, immutable manifests/input snapshots, append-only attempt/billing records, cache/resume and serial budget-controlled retries. Public model/endpoint snapshots include pricing/capability metadata, source URLs and hashes. Seven mocked DeepEval 4.3.7 probes verified routing/schema forwarding, default temperature emission, SDK/retry controls, unknown cost, configured-price precedence and additional schema-recovery calls that can omit an earlier billed cost from the returned aggregate; evaluator/metadata remedies remain M4/M6 work. All **165 offline tests and 36 unittest subtests passed**, including the original 80 M2 tests. A 400-request mocked generation test verifies response/request isolation and zero-request complete cache reuse; partial/in-flight resume, failures, billed retries, reconciliation, corruption and cumulative budget safeguards are covered. Actual benchmark/pilot dry-runs show **400/40** requests and zero inference calls. Dataset validation passes with unchanged hashes, zero errors and the same reviewed similarity flag. Lock freshness and locked environment synchronization pass. Restricted registry access required a local wheel bootstrap with public PyPI origins/hashes retained; this is an environment-specific setup adjustment, not a scope deviation. Stage allowance remains $0. No live connectivity, judge/pilot/full benchmark execution, separate inference/API charges, Git initialization, commits or pushes. Live connectivity is deferred to M6 as permitted. No blocking M3 issues or methodology deviations; final panel/settings and live integration remain unresolved in their assigned milestones. Stop for owner review at the M3 boundary.

### M4 — Implement the evaluation framework

**Purpose / learning:** Gain direct experience with DeepEval, rubric-based pairwise LLM-as-a-judge evaluation, custom scoring, structured outputs and bias controls.

**Dependencies:** M2 datasets; M3 generation records/provider integration.

**Deliverables:** A documented choice of native vs. custom DeepEval pairwise evaluator, building on the M3 compatibility proof of concept. Versioned judge prompt, judge configuration, validated verdict schema, pairing and blinding logic, candidate-order randomization and decoded preference mapping. Evaluation of cached generations, two-judge scheduling, seeded/stratified 20% position-audit selection shared by both judges, raw verdict storage, retry/failure handling and cost tracking. Offline tests with fixture judges. A minimal offline analysis path for checking task-level aggregation, denominators and exclusion of audit judgments before the pilot; full statistical reporting remains M8.

**Completion criteria:** Tests demonstrate correct role/no-role mapping regardless of position, ties mapped to 0.5, invalid output not mapped to ties, no condition/model metadata in judge requests, reverse audits not counted in primary estimates, and cached responses reused correctly. DeepEval's role in the implementation and any custom behavior are documented. No full paid evaluation run.

**Completion record — 2026-12-10:** The owner accepted the M3 handoff and approved the M4 plan, prioritizing simplicity and allowing possible native evaluator overhead. Delivered a custom DeepEval arena metric with a narrow recorded OpenRouter model adapter, [versioned judge prompt](prompts/pairwise_judge.txt), [provisional judge configuration](configs/judges.yaml), strict verdict/mapping contracts, saved-generation pairing, independent seeded judge orders, shared stratified audits, cache/resume, raw records, cumulative accounting and default-dry-run evaluation/offline-analysis commands. The custom metric is smaller than adapting native Arena's internal shuffling, contestant-only winner lookup and explanation rewriting; fixed A/B labels need no additional explanation call. All **220 offline tests and 36 subtests passed**, including all 165 M3 tests and 55 new M4 tests. Full mocked execution covers 400 base judgments plus 80 audits, audit exclusion and zero-call cache reuse; a separate saved-record CLI demonstration verifies 48 cached pilot-fixture judgments and five-task offline aggregation without new calls. Dataset validation, unchanged hashes, lock freshness, environment compatibility, original 400/40 generation plans and 134 documentation/artifact checks pass. The wheel builds using cached local build wheels and runs saved analysis from another working directory with sockets blocked. Complete judge endpoint metadata remains a pre-live M5/M6 check; extracted public metadata is marked planning-only and blocks dispatch. See the [M4 report](reports/m4_evaluation.md) for acceptance evidence and the environment-specific build adjustment. No milestone scope/methodology deviations, live inference, API charges, dataset/dependency changes, M5 work, commits or pushes. The owner subsequently approved the completed M4 deliverables. Work remains stopped at M4 pending separate M5 authorization.

### M5 — Validate judge behavior with sanity tests

**Purpose / learning:** Understand that an LLM evaluator is itself a system that needs testing; gain experience detecting obvious quality, position and presentation biases.

**Dependencies:** M2 sanity suite and M4 evaluator.

**Deliverables:** A runnable 12-case sanity-suite command, report of expected versus actual judgments for each judge, pass counts, critical-case results and representative failure explanations; documented changes to judge instructions, if needed. Preserve all development attempts and full-suite reruns. Record the agreed acceptance threshold and its limitations. Persist outputs so results can be inspected without new calls.

**Completion criteria:** Execute the small suite only after approval of estimated spend within the $25 project ceiling. Each judge passes at least 11 of 12 cases and every designated critical case, or the owner explicitly approves an exception or a change of judges. After judge-prompt changes, rerun the whole suite rather than selectively retrying failures. Judge validity against human experts remains unestablished. Do not use final benchmark outcomes to tune judge prompts.

**Implementation record — 2026-12-12 (acceptance pending):** The owner approved the M5 implementation plan, including public metadata refresh, with paid execution separately gated. Delivered default-dry-run `role-evals sanity`, offline `sanity-report`, strict twelve-case loading, unchanged A/B candidates and the existing DeepEval execution path, schema-v3 immutable manifests and sanity-only results in the shared ledger. A stable run ID resumes saved work; a new ID schedules all 24 judgments afresh. Valid incorrect verdicts remain failures without quality-based retries. Reports require complete results and each judge's 11/12 plus all-critical gate, with accounting status reported separately. Complete public API snapshots now support the existing Sonnet/DeepSeek panel in `configs/sanity.yaml`; earlier snapshots remain preserved. All **276 offline tests and 36 subtests pass**, including 56 new M5 tests, with unchanged datasets/prompt/dependencies, generation plans, successful wheel packaging and offline saved-artifact reporting. The initial 24-call estimate is **$0.6836570**, or **$1.02548550** with multiplied reservations; all 72 allowed attempts project **$2.0509710 / $3.07645650** respectively. A **$3.25 stage cap** is proposed, not authorized or configured. Stage allowance remains $0 and no live inference or API spending occurred. See the [M5 report](reports/m5_judge_sanity.md). **M5 is incomplete pending separate spending approval, complete live results and the readiness gate.** No M6 work, commits or pushes.

**Authorized live attempt — 2026-12-12 (blocked):** The owner subsequently approved one complete suite with bounded retries under $3.25 and configured the API key to the same total limit with no reset. `m5-sanity-v1` made three API attempts: correct Sonnet B verdicts on sanity_009 and sanity_012 cost $0.003120 and $0.002618; DeepSeek sanity_004 was rejected before provider dispatch (HTTP 404) because account policy excludes providers that train on paid prompts. The runner stopped, preserving all outputs and the nonretryable failure. Account-key usage exactly matched the two measured charges; the rejected request was reconciled to $0 with saved billing evidence. Total project/stage spending is **$0.005738**, no unknown billing remains, and 22 scheduled judgments lack valid results. No privacy setting, judge, endpoint or prompt was changed. The environment-only curl/HTTPX bridge was verified offline and preserves the real SDK request, durable attempt reservation, raw response and failure behavior; source/preflight/dispatch evidence is saved. Recovery proposal: same DeepSeek request ID via `google-vertex/global`, a fresh complete 24-judgment run under the unchanged cumulative $3.25 cap; first-pass estimate $0.6837002. The [M5 report](reports/m5_judge_sanity.md) and proposed configuration record the decision for owner review. **M5 is blocked and incomplete; provider changes/full reruns require approval.**

**Completion record — 2026-12-12:** The owner approved DeepInfra hosting and a complete fresh suite under the same cumulative $3.25 cap. [Active configuration](configs/sanity.deepinfra.yaml) pins the existing DeepSeek ID to `deepinfra/fp8` and keeps Sonnet/Anthropic, with complete new catalog snapshots and unchanged prompt/dataset/role versions and parameters. Run `m5-sanity-v2-deepinfra` completed **24 calls without retries**; **both judges passed 12/12 and all 7/7 critical cases**, with no threshold exception or prompt tuning. The original partial run is preserved rather than stitched into the final cohort. The fresh suite cost **$0.03308720704**; cumulative project/stage spending is **$0.03882520704**, with no unknown costs or pending reservations. Final key usage matches at its displayed precision. Complete resume makes zero calls, and offline reports retain all expected/actual verdicts and justifications. All **276 offline tests and 36 subtests pass**, with unchanged dataset hashes, successful validation, lock/environment checks, original generation plans and wheel packaging. Returned model/provider identities and normal finish reasons are verified; returned endpoint/precision were unavailable, so FP8 remains a catalog/request restriction. The provider change was explicitly approved, and the restricted-network transport adjustment is documented. No experiment, model-ID, prompt, dataset, role or methodology changes; no generation-model calls, M6 pilot, benchmark, commits or pushes. **M5 is complete and stops for owner review.**

### M6 — Run a five-task end-to-end pilot and finalize the protocol

**Purpose / learning:** Test the complete pipeline, inspect output formats and measure real-world token usage, latency, evaluation agreement and cost before scaling.

**Dependencies:** M3–M5 complete; explicit pilot spending approval.

**Deliverables:** A five-task run using separate pilot cases (ideally one per category) across four generators, two variants and two judges; exercise reverse audits for both judges on the same pilot subset. Pilot report with generation/judging failures, representative decoded verdicts, observed costs, extrapolated full-run cost, and remaining all-inclusive budget. Confirm live control of provider routing, disabled fallbacks, supported parameters, structured outputs and required usage/cost metadata through DeepEval. Check that response limits are adequate and do not systematically truncate one condition. Run the minimal offline analysis path on saved pilot outputs to verify aggregation and denominators. Finalize model IDs/settings, prompt versions, dataset hash, judge configuration, remaining analysis settings, operational retry details and run plan.

**Completion criteria:** Pipeline runs from generation through judging and minimal offline analysis; retry/resume behavior tested; all scheduled pilot results complete; cost projection is credible and includes development spending already incurred plus headroom. Native DeepEval integration meets the required controls, or a minimal wrapper is proposed and validated before scaling. Owner approves the final protocol and the intended full-run scope/spend within the remaining $25 allowance before M7. Exclude the separate pilot and all other development-only observations from final analysis. If changes occur, revalidate affected components before proceeding.

**Implementation record — 2026-12-12 (live acceptance pending):** The owner accepted the M5 handoff and approved M6 implementation/public metadata retrieval, with paid calls separately gated. Delivered explicit [pilot generation](configs/generation.pilot.yaml)/[judge](configs/judges.pilot.yaml) configurations on one `m6-pilot` stage with identical **$0** allowances; read-only `pilot-plan` and `pilot-report`; saved-request reconstruction, actual/estimated costs, required metadata, decoded agreement/audits and benchmark prompt-length projections; explicit frozen-status support and an [unfrozen proposal](reports/m6_freeze.proposed.json); environment-only recorded curl bridge and no-replay checks. The [pilot report](reports/m6_pilot.md) records **317 offline tests and 36 subtests passing**, original dataset hashes, lock/environment checks, wheel packaging and an 88-call synthetic demonstration with zero-call resume, kept outside the paid ledger. No model ID, inference parameter, prompt, dataset or dependency changes. Cold first-pass estimates total **$5.332719313**, or **$7.9990789695** in reservations; the [proposed $10 shared stage/$11 total key limits](reports/m6_pilot_budget.proposed.json) are neither approved nor configured. Public refresh failed DNS and sandbox escalation was automatically rejected, so dated snapshots remain explicit and need refresh before live dispatch. Project spending is unchanged at **$0.03882520704**, with no unknown billing. **M6 is incomplete pending metadata refresh, separate spending approval, complete live pilot/observed projection and final protocol/full-scope review.** No M7–M9 work, paid calls, account setting changes, commits or pushes.

**Live pilot completion record — 2026-12-13 (ready for owner review):** The owner approved the $10 combined M6 cap/$11 non-resetting key limit and personally changed the key. Fresh complete six-model metadata is saved in `configs/catalog/m6-2026-12-13/`. The pilot exposed three 4096-token generator truncations and two DeepSeek judge truncations at 4096/16384; all failures and partial cohorts are preserved. The owner approved a common **16384-token ceiling for all six models**, explicit **DeepSeek judge low reasoning**, and complete sanity revalidations, retaining all model IDs, providers, prompts, data and other settings. Final `m6-sanity-low-panel-v1` gives each judge **12/12 and all 7 critical cases**. `m6-pilot-generation-v5` has **40 valid generations**; `m6-pilot-evaluation-v7` has **40 base + 8 reverse judgments**, with only exact-request cache reuse. All final runs resume with zero calls. One operator cancellation before dispatch is reconciled to $0 with no-usable-response evidence; no unknown costs remain. Offline analysis verifies five task clusters, twenty pairs, audit exclusion, 13/20 judge agreement and reverse consistency of 4/4 DeepSeek and 3/4 Sonnet; these are development diagnostics, not benchmark findings. All **326 tests and 36 subtests pass**, with unchanged datasets/prompt/dependencies, successful offline packaging and saved-artifact validation. Accepted-cohort response cost is **$0.56409932936**; all M6 development/sanity/pilot spending is **$0.90496188920**; cumulative project response-ledger spending is **$0.94378709624**. Observed per-request nine-decimal billing precision exactly reproduces the account total $0.943787048 without overwriting recorded charges. The [M6 report](reports/m6_pilot.md), [freeze candidate](reports/m6_freeze.proposed.json) and [full-run proposal](reports/m6_full_run.proposed.json) document the final profile, operational timeout and analysis settings. Central full-run estimate is $7.752212251293; central plus 25% contingency is $9.69026531411625; a maximum-observed-output stress scenario plus 25% is $22.79936795602750. A $12 initial shared M7 cap is proposed only; benchmark configurations start at $0. **All engineering/live M6 deliverables are complete; final owner protocol/freeze/full-scope review remains. Stop at M6.** No M7–M9 execution, account changes by the agent, commits or pushes.

### M7 — Execute the full benchmark

**Purpose / learning:** Practice reliable, cost-aware evaluation execution and preserving auditable artifacts for a reproducible study.

**Dependencies:** Successful pilot, frozen protocol and explicit approval of full-run scope and spending.

**Deliverables:** Frozen run manifest; 400 generation responses (50 × 4 × 2), 200 response pairs, 400 base judge verdicts and 80 reverse-audit judgments (both judges on the same 40 pairs): 880 planned calls before retries or evaluator overhead. Saved raw/parsed records, cost and latency report, and a completeness/failure report.

**Completion criteria:** All scheduled results are complete and valid; investigate and resolve any missing or invalid result before advancing to M8. No hidden omissions or unapproved model/prompt substitutions; results stored and analysis can run offline. Budget guard stops additional work when required; if it prevents completion, pause and report the blocker rather than exceeding the ceiling or analyzing a reduced cohort. Freeze raw run outputs and preserve versioned metadata.

### M8 — Analyze results and interpret uncertainty

**Purpose / learning:** Apply paired experimental analysis, bootstrap confidence intervals, hypothesis testing and judge reliability metrics without treating dependent observations as independent.

**Dependencies:** M7 complete saved results and frozen analysis specification; build on the minimal offline analysis path exercised during M6.

**Deliverables:** Reusable analysis code and one reproducible notebook, summary tables and figures. Overall role preference with 95% interval and exploratory hypothesis-test result; win/loss/tie distributions; separate judge results; exact agreement and Cohen's kappa; position consistency; descriptive model/use-case breakdowns; cost, latency, response length and example error analysis. A written limitations section.

**Completion criteria:** Analysis reruns from saved results without API access. Tests verify scoring, grouping, rejection of incomplete inputs and denominators using known toy data. Report 50 task clusters rather than claiming 400 independent observations. Report reverse-audit consistency separately for both judges. Lead with the preference estimate and 95% interval; include the agreed exploratory task-level t-test. Explain judge limitations and low power, distinguish significance from practical importance, and avoid overstating a null or subgroup finding.

### M9 — Finalize and validate the project

**Purpose / learning:** Finish a documented, reproducible evaluation package and provide a final technical handoff.

**Dependencies:** M8 accepted. The owner approved this revised seven-step plan on 2026-12-16.

**Deliverables and steps**

1. Investigate and fix the reviewed inventory, source-validation, Unicode journal, notebook narrative and export-inventory defects with regression coverage.
2. Write `reports/findings.md` with the research question, design, results, uncertainty, reliability, costs, limitations and clearly labeled exploratory diagnostics.
3. Finalize README setup, architecture, offline commands, artifact locations and troubleshooting. Identify commands that require separately authorized API charges.
4. Document Python and exact locked package versions, run all offline tests and dataset validation, build/install the wheel and reproduce saved analysis and notebook using relocated inputs. A completely fresh dependency installation is optional.
5. Verify frozen artifact hashes, ledger preservation, dependency consistency, credential handling, provenance and licensing information. Document remaining limitations.
6. Update current roadmap and repository guidance to reflect project finalization. Preserve historical authorization records, accepted M8 outputs and frozen raw evidence.
7. Deliver `reports/m9_finalization.md`, validation and status records for owner acceptance, including any verification constraints.

**Completion criteria:** Python and package versions are documented with the exact dependency lockfile. A completely fresh installation is not required under the owner-approved amendment. Offline checks pass, the final installed package reproduces saved findings, confirmed defects are resolved or documented, and documentation is consistent. Owner acceptance remains explicit. No new inference calls, experiment changes, account changes, commits or pushes are included.

## 6. Decisions recorded during the initial review

Historical completion and authorization narratives below retain their original scope. The revised M9 section and current status take precedence.

### 6.1 Agreed decisions — 2026-12-10

- [x] Budget: $25 hard ceiling across all project API usage; $10–$15 preferred target. Each paid stage still requires explicit authorization (Section 2.2).
- [x] Gateway: one OpenRouter account; OpenAI Python SDK for generation and native DeepEval `OpenRouterModel` wherever practical. Configurable models, pinned routing where possible, disabled model/provider fallbacks and reproducibility/cost metadata are required (Section 4.4).
- [x] Position audit: both judges reverse the same 40 pairs, stratified as two pairs per category/model combination; 80 audit judgments, excluded from the primary estimate (Section 3.4).
- [x] Judge readiness: 12 sanity cases per judge, at least 11 correct and all critical cases passed. Explicit owner approval for exceptions; preserve attempts and rerun the whole suite after prompt changes (Section 3.5).
- [x] Completeness: require complete results. Investigate and resolve missing/invalid results; do not add reduced-cohort rules (Section 3.4).
- [x] Analysis: retain the exploratory two-sided, one-sample t-test against 0.5 on 50 task-level averages, alongside the 95% task-clustered bootstrap interval (Section 3.6).
- [x] Keep the small-study scope and existing defaults: five separate pilot cases, lightweight dataset review and no required human annotation of generated pairs. Check integration compatibility earlier and exercise minimal offline analysis before scaling.

### 6.2 Deferred choices and routine implementation details

These do not block starting an explicitly authorized milestone. Resolve them when relevant, document the outcome, and do not reopen the agreements above without a substantive problem.

| Choice | Timing and decision authority |
|---|---|
| Exact generator/judge IDs, family overlap, provider endpoints, supported parameters and prices | Select candidates in M1–M4, validate live behavior in M5–M6 and freeze before M7. Owner approves final panel/settings and full-run spending. |
| Native vs. custom DeepEval pairwise metric; any minimal OpenRouter wrapper | Inspect docs/source in M1; offline proof in M3; evaluator in M4; live confirmation in M6. Routine compatibility choice unless it materially changes methodology, scope or cost. |
| Python version, package/CLI layout and compatible locked dependencies | Resolve during the relevant milestone without separate approval. Prefer simple modules, JSONL and matplotlib; no premature abstractions. Benchmark/pilot, sanity and verdict field contracts were finalized in M1's protocol. |
| Dataset drafting details, reference verification and specific critical sanity cases | M2, following the M1 protocol's contracts with lightweight owner review and offline checks. Paid drafting requires separate approval. No fixed difficulty quotas are required. |
| Operational retry/concurrency settings, token limits, budget reservations and per-stage spending limits | M3–M6. Keep bounded and logged, verify limits in the pilot, and obtain explicit authorization before paid stages. Do not silently change frozen experimental settings. |
| Bootstrap repetitions/seed and statistical edge-case handling | Routine offline choices before the M7 protocol freeze; preserve the agreed task-level aggregation and test. No practical-effect threshold is required; any optional threshold remains unagreed. |
| Dataset/license choice, local output hygiene, repository naming and reproduction instructions | Address dataset provenance in M2 and finalize provenance and licensing documentation in M9. Commits and pushes require owner approval. |

### 6.3 Review findings to preserve

Judge preference is relative quality, sanity checks do not validate judges against human experts, and judge agreement can reflect shared errors. Reference verification is therefore important. Reverse-order consistency combines order sensitivity and judge variability. API call counts and costs must include evaluator overhead and retries. Keep these limitations visible in the protocol and final report without adding new evaluation pipelines.

## 7. Milestone execution workflow

1. Read `ROADMAP.md`, repository instructions (e.g., `AGENTS.md` if present), the protocol and existing code/tests. Confirm the requested milestone and prerequisites.
2. Identify any unresolved decisions that block that milestone; recommend simple defaults and ask the owner only for material decisions. Do not reopen already settled choices unnecessarily.
3. Present a milestone-specific implementation plan and intended deliverables before implementation. Wait for approval if the owner has not already authorized the milestone.
4. Implement only the authorized milestone. Keep the project small; prefer offline tests and mock providers. Never spend money on model calls, perform destructive operations, push changes without the relevant explicit authorization.
5. Run appropriate tests and validation, update documentation, summarize actual deliverables, changed files, test results, deviations, costs if any, and open issues. Mark the milestone complete only when its acceptance criteria are met; otherwise report the blocker.
6. Record durable decisions and progress in the repository (for example in the protocol and a short milestone status section), so future sessions do not depend on previous chat context. Recommend a focused commit and stop for owner review before moving on.

### Milestone status

M1–M6 are accepted. Both M6 panels completed validation; the owner accepted M6 and froze protocol/settings version 1.0. The authoritative ledger includes every earlier cohort and $1.57759404896 in reported response costs, with no unknown bills or pending reservations. The final profile uses a 16384-token ceiling for all six models and explicit DeepSeek low reasoning. **Protocol freeze is approved. The owner separately approved M7 implementation and paid benchmark execution under a $17 shared M7 allowance. The $25 project ceiling remains unchanged. The owner subsequently approved offline M8 implementation; M9 offline finalization is approved; further paid work, commits and pushes remain unauthorized.**

| Milestone | Status |
|---|---|
| M1 — Protocol and decisions | Complete — 2026-12-10 |
| M2 — Dataset | Complete — 2026-12-10; handoff accepted with M3 plan approval |
| M3 — Generation through OpenRouter | Complete — 2026-12-10; handoff accepted with M4 plan approval |
| M4 — Evaluation | Complete — 2026-12-10; owner review approved |
| M5 — Judge sanity tests | Complete — 2026-12-12; both judges 12/12 and all critical cases passed; handoff accepted with M6 plan approval |
| M6 — Pilot | Complete and owner accepted — 2026-12-13; protocol/settings frozen at 1.0 |
| M7 — Full benchmark | Complete and owner accepted; 400 answers +400 base +80 audit; M7 $9.09235078896 |
| M8 — Analysis | Complete and owner accepted — 2026-12-16; offline analysis/notebook/tables/figures delivered |
| M9 — Project finalization | Complete — owner acceptance pending |

**Definition of project success:** A small, affordable and reproducible evaluation study that demonstrates the owner's understanding of evaluation design, judge behavior, statistical uncertainty and multi-model execution, with a credible report regardless of whether role prompting wins, loses or produces inconclusive results.

**Owner model-selection amendment — 2026-12-13 (historical prevalidation proposal, completed below):** GPT-6.2 Sol and Sonnet 5.5 replace Luna/Haiku generators; Opus 5.5 replaces the Sonnet judge. Gemini, Qwen and DeepSeek remain. Fresh metadata and zero-budget profiles are prepared. [Revalidation](reports/m6_model_revision.md) proposes 80 new calls and up to $3 additional M6 spending; neither paid execution nor M7 is authorized. Prior evidence/spending remain intact.

**Revised-panel completion — 2026-12-13:** The owner approved the $3 additional revalidation. All 80 new calls completed without truncations/retries; 32 exact cached responses were reused. Both Opus medium and DeepSeek low passed 12/12 and 7/7 critical. Final runs `m6-balanced-generation-v1`, `m6-balanced-evaluation-v1`, `m6-sanity-frontier-v1` resume with zero calls. Additional spending $0.63380695272, all M6 $1.53876884192, project $1.57759404896; billing reconciled. 326 tests/36 subtests, unchanged datasets/prompts/source/dependencies, offline wheel and relocated reproduction pass. [Current handoff](reports/m6_model_revision.md) and [freeze/full-run proposals](reports/m6_freeze.proposed.json) await final owner review; no further paid calls or M7–M9 work, account changes, commits or pushes.

**M6 acceptance — 2026-12-13:** The owner explicitly approved M6. [Protocol 1.0](reports/experimental_protocol.md), [acceptance](reports/m6_acceptance.json) and [approved freeze](reports/m6_freeze.approved.json) record final settings/analysis choices. Frozen benchmark profiles retain $0 allowance; M7 scope, spending, funding/key proposals and execution remain separately unapproved. No new calls, account changes, commits or pushes. Stop at M6.

**M7 authorization — 2026-12-13:** The owner approved the implementation plan and paid benchmark execution after personally funding the account and increasing the key limit to $50. [Authorization](reports/m7_authorization.approved.json) records the $17 shared application allowance, unchanged $25 project ceiling, exact cohort and original ledger prefix. [M7 report](reports/m7_benchmark.md) records implementation, preflight, execution and acceptance evidence. All frozen experimental settings and original M6 evidence remain preserved. Stop at M7; no M8–M9, commits or pushes.

**M7 owner pause — 2026-12-13:** Completed the active batch at 226 valid generation calls, with no paid failures/retries. M7 spending $2.38484932; project $3.96244336896. One subsequent reservation was canceled before any dispatch and reconciled to $0 with evidence. No active requests, pending attempts, unknown bills or temporary credentials remain; runner exited and lock is free. [State](reports/m7_status.json) and [handoff](reports/m7_resume.md) preserve exact resume instructions. Remaining: 174 generations and 480 judgments. Resume only on owner request, preserving existing $17 authorization, frozen settings and $25 ceiling. M7 is incomplete; no M8/M9 work.

**M7 generation continuation — 2026-12-13:** Owner requested generation resume. All 226 previous successes were reused; 172 new valid answers bring the total to 398/400. One additional dispatched Gemini call timed out without a response; no HTTP retries. Two generation requests and all 480 judgments remain. Known M7 spend $4.11967684, project $5.69727088896; unknown timeout retains $0.3722805 reservation. Account usage has $0.016593000 beyond known nine-decimal charges, with attribution unconfirmed. Runner stopped on the billing guard, exited and cleaned credentials; no paid dispatch until evidence-based reconciliation. Owner was asked for generation ID/billed cost. [Current state](reports/m7_status.json), [handoff](reports/m7_resume.md) and [report](reports/m7_benchmark.md) preserve details. Judging remains paused for this generation-only continuation. No frozen settings/source changes, M8/M9, commits, pushes or account changes.

**M7 generation completion — 2026-12-13:** Owner-supplied generation ID/API evidence resolved the $0.016593 timeout bill; one unchanged bounded retry succeeded. All 400 valid answers/200 pairs are saved, with 401 HTTP calls including one paid timeout, one HTTP retry and a separate historical undispatched cancellation. M7 spend $4.16048484; cumulative project $5.73807888896; no unknown bills/pending attempts/reservations. Key usage $5.738078826 exactly matches per-charge nine-decimal truncation. Zero-call generation resume passed with client/network blocked and unchanged journal/markers. All 480 judgments remain unstarted after the generation-only continuation. Saved-answer judging forecast with 25% contingency $9.961779565160715578827678441 fits existing approval; per-request budget gates still apply. [State](reports/m7_status.json), [handoff](reports/m7_resume.md) and [report](reports/m7_benchmark.md) supersede historical blocker status. M7 remains incomplete; no M8/M9, commits, pushes, settings or account changes.

**M7 completion — 2026-12-13:** The owner authorized judging continuation. All 480 judgments succeeded without retries; final cohort 400 valid answers/200 pairs/400 base verdicts/80 audits, including the same 40 stratified pairs reversed for both judges. Total 881 HTTP calls include one billed generation timeout and its single unchanged retry; the separate undispatched cancellation remains preserved. M7 spend $9.09235078896, project $10.66994483792; independent key usage $10.669944622 exactly matches per-charge nine-decimal truncation. No unknown bills/pending attempts/reservations. All 346 tests/36 subtests, dataset validation, actual zero-call resumes, relocated built-wheel paid-report reproduction and 4,872 frozen inventory hashes pass. Raw snapshot `results/frozen/m7-benchmark-evaluation-v1/` preserves the cumulative ledger/all linked runs/evidence/credential-free queue; live ledger and original prefix unchanged. Protocol/settings/source/data/prompts/dependencies unchanged during live execution. [Completion](reports/m7_completion.json), [report](reports/m7_benchmark.md), [handoff](reports/m7_resume.md). **M7 complete, owner review pending. Stop before M8; no further paid work, M8/M9, account changes, commits or pushes authorized.**

**M7 owner acceptance:** The owner explicitly stated “M7 is accepted. Do not yet start M8.” [Acceptance](reports/m7_acceptance.json) and current status record the completed milestone as accepted. M8 remains unstarted and unauthorized; no M8 planning/implementation, paid calls, account changes, commits or pushes follow from this acceptance. Frozen artifacts and the authoritative ledger remain unchanged.


**M8 implementation — 2026-12-14:** The owner approved the M8 analysis plan after M7 acceptance. Delivered reusable strict complete-cohort statistics, an offline `benchmark-analysis` command, one executed notebook, eight CSV tables/five PNG figures, traceable example error analysis and written limitations. Frozen task-level inference gives preference **52.625%**, 95% interval **48.5%–56.75%**, and exploratory t(49)=1.130468, p=0.263782. Agreement is 130/200 with kappa 0.441764; reverse consistency is DeepSeek 26/40 and Opus 29/40. The [M8 report](reports/m8_analysis.md), [status](reports/m8_status.json) and [validation](reports/m8_validation.json) record tests, exact reproduction and operational adaptations. Existing inference dependency versions and all frozen inputs/raw evidence remain unchanged; analysis dependencies were added separately. M8 spending is $0. **M8 complete for owner review; stop before M9.** No paid calls, account changes, commits or pushes.


**M8 owner acceptance — 2026-12-16:** The owner explicitly stated “M8 is accepted.” The [acceptance record](reports/m8_acceptance.json) and [current status](reports/m8_status.json) record acceptance of the completed offline analysis. Earlier review-pending statements remain historical. M9 is complete and pending owner acceptance. Further paid calls, account changes, commits and pushes require separate authorization.


**M9 implementation — 2026-12-16:** The owner approved the revised seven-step project finalization plan. Code review fixes, regression tests, findings, documentation, final notebook and isolated installed-wheel reproduction are delivered. Fresh locked dependency installation remains blocked by missing cached analysis packages and unavailable DNS. See [finalization](reports/m9_finalization.md) and [validation](reports/m9_validation.json). That installation attempt remains recorded as unverified. The owner subsequently removed the fresh-install requirement, and M9 is complete pending owner acceptance. Frozen evidence and accepted M8 outputs remain preserved. M9 inference spending is $0.


**M9 dependency criterion amendment — 2026-12-16:** The owner explicitly requested removing the requirement for a completely fresh installation and accepted documented packages and versions as sufficient. [Package versions](reports/dependency_versions.md), the unchanged lockfile, passing offline tests and installed-wheel reproduction satisfy the revised criteria. The unsuccessful fresh-install attempt is preserved as a verification limitation. M9 is complete for owner review; owner acceptance has not been recorded.
