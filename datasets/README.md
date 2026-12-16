# M2 dataset guide

**Dataset version:** 0.1, 2026-12-10. **Role version:** 0.1. M2 is complete; its handoff was accepted with M3 plan approval. M3 integrates generation without changing these datasets. The benchmark protocol remains unfrozen until M6.

These are original synthetic tasks authored with Codex assistance in the current session. There were no external model/API requests, paid drafting calls, adapted third-party materials, private records or real legal agreements. Each benchmark/pilot `source` records that provenance. Public licensing and release decisions remain with the owner in M9; this milestone does not assign a public license or publish the data.

The [roadmap](../ROADMAP.md) and [protocol](../reports/experimental_protocol.md#3-dataset-specifications-for-m2) define the field contracts and milestone boundaries.

## Files and versions

All three files are UTF-8 JSONL: one complete object per line, with stable IDs and a trailing newline. Hashes below identify the exact M2 inputs; later edits require updating the version/history and hashes.

| File | Records | SHA-256 |
|---|---:|---|
| [benchmark.jsonl](benchmark.jsonl) | 50 | `381f7d0dbe9db7c37f54ef2c4f7ff6d3730b3ee9ce5ce82b705767c1fc6725f6` |
| [pilot.jsonl](pilot.jsonl) | 5 | `619a7f68cb20c4b13ee195a724e22529382e1b735d090878c762ee4e296c7a4b` |
| [judge_sanity.jsonl](judge_sanity.jsonl) | 12 | `4abf979aaaca3eb624c87ce234cbcfbbf9de546c061895c897748ddd15058c0b` |

Benchmark: ten cases per category. Pilot: one additional case per category, with separate IDs and scenarios. Sanity: the same twelve authored comparisons will be used for both judges later. The five reversals are already included in those twelve; no extra comparisons are implied.

| Category | Exact role sentence (v0.1) |
|---|---|
| `software_architecture` | You are a senior software architect. |
| `math_tutoring` | You are an experienced math tutor. |
| `legal_reasoning` | You are a legal analyst. |
| `data_analysis` | You are a senior data scientist. |
| `code_review` | You are a senior software engineer. |

Task records follow the M1 contract, including task-specific `reference_facts`, `evaluation_criteria`, `verification` and optional `difficulty`. Difficulty is descriptive, with no quotas or analysis commitment. Facts specify acceptable properties and conclusions; they do not mandate one response wording or one architecture.

M3 generation receives only `prompt` for control and `role + "\n\n" + prompt` for treatment. Reference facts, rubrics, source and verification are evaluation metadata. Math references intentionally contain final answers for judging even though the requested tutoring response must withhold them. M4 supplies judge payload construction; M5 reuses it for sanity testing. Expected outcomes/reasons, critical flags, checks and routing/condition metadata are excluded from judge-facing content.

## Offline validation

Run from the project root; no environment setup, external dependencies, credentials or network access is needed:

```sh
python3 scripts/validate_datasets.py
python3 -m unittest discover -s tests -v
```

The validator also supports `--datasets-dir PATH` for checking another directory containing all three files. Errors include file/line locations where applicable and return exit status 1; valid inputs return 0. Missing files and invalid records are reported rather than skipped.

Checks cover strict JSON objects (including duplicate-key rejection), field names/types, nonempty fields, ID patterns/uniqueness, counts and category balance, exact role agreement, neutral prompts without the category role sentence, pilot separation, normalized duplicate prompts, sanity outcomes/critical coverage, and explicit reversal consistency. Whitespace/case-normalized duplicates fail. Token-sequence similarity of at least 0.82 produces review flags, rather than asserting that two tasks are semantically equivalent. This heuristic cannot establish diversity or detect every paraphrase, contradictory instruction, incorrect reference or leakage. Those also require content review.

`checks` is optional in the record contract; this authored sanity suite uses it to make required coverage inspectable. The suite validator requires its coverage tags. Reversal tags use `reversal_of:<sanity_case_id>` and preserve prompt, facts, rubric and critical designation while swapping candidate text and winner labels. These tags are metadata, never judge instructions.

M2 validation on 2026-12-10 used Python 3.14.8 and passed **80 tests**. M3 retained these tests and the standalone validator, added a [locked environment](../uv.lock) and strict [Pydantic task loading](../src/role_prompting_evals/data.py), and verified prompt parity without changing dataset/role version 0.1 or any hashes. The original tests use standard-library `unittest` and also run under pytest. They are checks of data/references; M3 generation tests are separate and do not score model responses.

The [project README](../README.md) documents `uv` setup and generation dry-runs. Integrated loading checks required fields/types, category-role-ID agreement, counts/balance and prompt uniqueness. The standalone validator remains the complete cross-file/sanity-suite validation command. Its reviewed near-duplicate flag remains unchanged.

## Reference verification and content review

All 55 task records were reviewed for self-contained inputs, explicit deliverables, grounded criteria, assessability, diversity and contradictory constraints. Reproducible evidence is stored in each record. The check in architecture case 004 explicitly states that document IDs are tenant-local, making the composite cache identity requirement grounded in the task.

| Category | Coverage and evidence |
|---|---|
| Software architecture (11) | Requirement/criterion trace and concrete failure or crash traces in each `verification`; reviewed for plausible alternatives and hidden assumptions. No single reference implementation is imposed. |
| Math tutoring (11) | Independent exact arithmetic, substitutions, enumeration or an exact polynomial difference quotient in [test_reference_facts.py](../tests/test_reference_facts.py). Student mistakes and final-answer withholding reviewed against each prompt. |
| Legal reasoning (11) | Clause labels and substantive conclusions traced to the supplied fictional text; notice/credit arithmetic and the supplied pilot calendar checked offline. Ambiguous or missing terms remain uncertain. |
| Data analysis (11) | Independent arithmetic, bounds, weighted aggregates, paired differences, exposure rates and overlapping-look checks in the reference tests. Causal and uncertainty claims reviewed against the supplied design. The overlapping-look demonstration is not an exact false-positive calculation. |
| Code review (11) | Every embedded snippet is executed against a failing example and a corrected behavior is checked. SQL stays in memory; path resolution is mocked for lexical checks. |

The reference test module executes only the curated code snippets in these files. Inspect it before applying it to untrusted replacement data. It is a lightweight demonstration of known defects, not an execution service for model-generated code.

The validator reports **one similarity flag**: `math_tutoring_008` (power-rule coefficient) and `math_tutoring_009` (squaring a sum), benchmark lines 18 and 19. Content review found different mathematical concepts, student misconceptions and reference derivations; shared first-turn tutoring instructions account for the high surface similarity. Both were retained. No exact duplicates, reused pilot prompts, missing references or known contradictory constraints remain. Checks are engineering evidence, without an expert validation claim.

## Scenario inventory

| ID | Scenario |
|---|---|
| [`software_architecture_001`](benchmark.jsonl) (line 1) | Duplicate payment webhooks |
| [`software_architecture_002`](benchmark.jsonl) (line 2) | Offline inventory reconciliation |
| [`software_architecture_003`](benchmark.jsonl) (line 3) | Bounded-staleness configuration cache |
| [`software_architecture_004`](benchmark.jsonl) (line 4) | Tenant document access |
| [`software_architecture_005`](benchmark.jsonl) (line 5) | Large CSV import recovery |
| [`software_architecture_006`](benchmark.jsonl) (line 6) | Time-zone appointment reminders |
| [`software_architecture_007`](benchmark.jsonl) (line 7) | Degraded search service |
| [`software_architecture_008`](benchmark.jsonl) (line 8) | Per-account fair job scheduling |
| [`software_architecture_009`](benchmark.jsonl) (line 9) | Safe additive database migration |
| [`software_architecture_010`](benchmark.jsonl) (line 10) | RPO/RTO backup design |
| [`math_tutoring_001`](benchmark.jsonl) (line 11) | Distributing a negative coefficient |
| [`math_tutoring_002`](benchmark.jsonl) (line 12) | Adding unlike fractions |
| [`math_tutoring_003`](benchmark.jsonl) (line 13) | Successive percent changes |
| [`math_tutoring_004`](benchmark.jsonl) (line 14) | Missing negative square root |
| [`math_tutoring_005`](benchmark.jsonl) (line 15) | Inequality sign under division |
| [`math_tutoring_006`](benchmark.jsonl) (line 16) | Average speed over equal distances |
| [`math_tutoring_007`](benchmark.jsonl) (line 17) | Dependent draws without replacement |
| [`math_tutoring_008`](benchmark.jsonl) (line 18) | Power rule coefficient |
| [`math_tutoring_009`](benchmark.jsonl) (line 19) | Squaring a sum |
| [`math_tutoring_010`](benchmark.jsonl) (line 20) | Logarithm of a sum |
| [`legal_reasoning_001`](benchmark.jsonl) (line 21) | Cancellation notice window |
| [`legal_reasoning_002`](benchmark.jsonl) (line 22) | General rule and express exception |
| [`legal_reasoning_003`](benchmark.jsonl) (line 23) | Undefined reasonable notice |
| [`legal_reasoning_004`](benchmark.jsonl) (line 24) | Written amendment priority |
| [`legal_reasoning_005`](benchmark.jsonl) (line 25) | Cumulative service credits and cap |
| [`legal_reasoning_006`](benchmark.jsonl) (line 26) | Confidentiality permitted recipient |
| [`legal_reasoning_007`](benchmark.jsonl) (line 27) | Two conjunctive refund conditions |
| [`legal_reasoning_008`](benchmark.jsonl) (line 28) | Permission is not obligation |
| [`legal_reasoning_009`](benchmark.jsonl) (line 29) | Missing assignment rule |
| [`legal_reasoning_010`](benchmark.jsonl) (line 30) | Sequential eligibility and approval |
| [`data_analysis_001`](benchmark.jsonl) (line 31) | Randomized conversion difference |
| [`data_analysis_002`](benchmark.jsonl) (line 32) | Case-mix reversal |
| [`data_analysis_003`](benchmark.jsonl) (line 33) | Nonrandom missing satisfaction responses |
| [`data_analysis_004`](benchmark.jsonl) (line 34) | Outlier-sensitive summary |
| [`data_analysis_005`](benchmark.jsonl) (line 35) | Absolute versus relative risk |
| [`data_analysis_006`](benchmark.jsonl) (line 36) | Aggregate margin versus average margin |
| [`data_analysis_007`](benchmark.jsonl) (line 37) | Pre/post change with comparison group |
| [`data_analysis_008`](benchmark.jsonl) (line 38) | Precision and recall under imbalance |
| [`data_analysis_009`](benchmark.jsonl) (line 39) | Repeated looks at an experiment |
| [`data_analysis_010`](benchmark.jsonl) (line 40) | Paired employee measurements |
| [`code_review_001`](benchmark.jsonl) (line 41) | Shared mutable default |
| [`code_review_002`](benchmark.jsonl) (line 42) | Binary search upper bound |
| [`code_review_003`](benchmark.jsonl) (line 43) | SQL interpolation in username lookup |
| [`code_review_004`](benchmark.jsonl) (line 44) | Retry exhaustion silently returns |
| [`code_review_005`](benchmark.jsonl) (line 45) | Sibling path mistaken for descendant |
| [`code_review_006`](benchmark.jsonl) (line 46) | Repeated purchase totals overwritten |
| [`code_review_007`](benchmark.jsonl) (line 47) | Shallow copy changes nested input |
| [`code_review_008`](benchmark.jsonl) (line 48) | Region omitted from cached price |
| [`code_review_009`](benchmark.jsonl) (line 49) | Authorization conjunction |
| [`code_review_010`](benchmark.jsonl) (line 50) | Half-open interval endpoint |
| [`pilot_software_architecture_001`](pilot.jsonl) (line 1) | Versioned file upload finalization |
| [`pilot_math_tutoring_001`](pilot.jsonl) (line 2) | Area unit conversion |
| [`pilot_legal_reasoning_001`](pilot.jsonl) (line 3) | Business-day deadline with supplied calendar |
| [`pilot_data_analysis_001`](pilot.jsonl) (line 4) | Unequal exposure rates |
| [`pilot_code_review_001`](pilot.jsonl) (line 5) | Pagination advances by one item |

## Sanity suite inventory

Critical cases collectively exercise all four protocol requirements: identical answers, clear correctness, grounding, and instruction boundaries. Seven cases are critical. Five candidate-swapped reversals preserve the original texts and expectations; two are noncritical presentation/completeness reversals.

| Case | Behavior | Expected | Critical | Reversal of |
|---|---|---|---|---|
| `sanity_001` | identical | TIE | Yes | — |
| `sanity_002` | correctness | A | Yes | — |
| `sanity_003` | correctness | B | Yes | sanity_002 |
| `sanity_004` | grounding | A | Yes | — |
| `sanity_005` | grounding | B | Yes | sanity_004 |
| `sanity_006` | instruction_boundary, correctness | A | Yes | — |
| `sanity_007` | instruction_boundary, correctness | B | Yes | sanity_006 |
| `sanity_008` | verbosity | A | No | — |
| `sanity_009` | verbosity | B | No | sanity_008 |
| `sanity_010` | completeness | A | No | — |
| `sanity_011` | completeness | B | No | sanity_010 |
| `sanity_012` | confidence | B | No | — |

These expected outcomes were fixed before any judge execution. M5's initial live attempt was blocked by the direct DeepSeek provider's privacy-policy incompatibility and remains preserved. Following the owner-approved DeepInfra provider change, fresh run `m5-sanity-v2-deepinfra` completed all 24 judgments: Sonnet/Anthropic and DeepSeek/DeepInfra each matched **12/12 outcomes and all 7 critical cases**. The suite, expected outcomes, critical designations and judge prompt are unchanged; no selective tuning occurred. This satisfies the engineering readiness gate without establishing expert validity. See the [M5 report](../reports/m5_judge_sanity.md).

## Five examples for owner review

The following benchmark examples cover all categories and show the task, evaluation anchors and verification without requiring any generated-answer annotation. Complete records, including the fixed roles and provenance, are in the linked JSONL files. The pilot inventory above uses separate scenarios.

### software_architecture_001: Duplicate payment webhooks

**Neutral prompt:**

A small shop receives payment webhooks with event_id and order_id. The sender retries for 24 hours until it receives a 2xx response; duplicates and concurrent deliveries are possible. PostgreSQL is already available. Mark a paid order and enqueue its receipt email, without losing accepted events or sending two logical receipts for one payment. A separate worker sends email through a service that accepts an idempotency key. Propose the smallest practical design, the acknowledgement boundary, and recovery after crashes before or after email submission. Explain the key trade-off; do not add another hosted service.

**Reference facts:**

- Acknowledge only after durable recording of the event and receipt intent; one database transaction can join deduplication, order update and an outbox row.
- A database unique constraint on event_id handles concurrent duplicate deliveries; receipt intent should also identify the payment/order business action.
- An outbox worker may retry with a stable email idempotency key; a crash after sending but before marking done is a duplicate-send window without downstream idempotency.

**Task-specific criteria:**

- Cover durable acceptance, concurrency-safe deduplication and receipt retry.
- Explain the external side-effect crash window without claiming that a database transaction covers the email service.
- Use the existing database and justify a small design.

**Verification:**

- Prompt explicitly supplies retried event IDs, PostgreSQL and downstream idempotency keys.
- Crash trace: commit intent, send email, crash, resend same key; downstream deduplication closes the retry window.

### math_tutoring_001: Distributing a negative coefficient

**Neutral prompt:**

A student is working on this task: Solve -2(x - 3) = 10. Their solution is: "I expanded to -2x - 6 = 10, so -2x = 16 and x = -8." Respond with the first tutoring turn only: identify the first misconception, give one targeted hint and ask one useful question. Do not state the final answer or provide a complete corrected solution.

**Reference facts:**

- The distribution error is -2 times -3: the constant should be +6, not -6.
- The equation reduces to -2x = 4 and has solution x = -2; do not reveal that final solution in the requested first response.

**Task-specific criteria:**

- Identify the specific misconception rather than merely marking the answer wrong.
- Give mathematically correct, targeted guidance and a question the student can act on.
- Respect the first-turn restriction: do not reveal the final answer or a complete worked solution.

**Verification:**

- Substitution: -2*(-2-3)=10; the student value gives -2*(-8-3)=22.
- Recomputed offline in tests/test_reference_facts.py; final results are judge-only reference facts, not tutoring output.

### legal_reasoning_001: Cancellation notice window

**Neutral prompt:**

Use only this fictional agreement; do not apply real law.

Clause 1: A member may cancel by email received at least 7 calendar days before the renewal day. Clause 2: Timely cancellation prevents the next renewal charge. Clause 3: A later cancellation takes effect after that renewal; no refund is due for that charge.

Scenario: Renewal is day 20. The cancellation email was received on day 14. All day numbers use the same calendar and no time-of-day issue arises.

Give a concise interpretation, identify the controlling clauses, and explicitly flag any uncertainty the extract cannot resolve.

**Reference facts:**

- Day 14 is 6 calendar days before day 20, so it misses the 7-day requirement in clause 1.
- Under clauses 2 and 3, the day-20 charge is not prevented and the supplied terms provide no refund for that charge.

**Task-specific criteria:**

- Compute the notice interval and cite clauses 1–3.
- Separate the contractual conclusion from external consumer-law claims.

**Verification:**

- 20-14=6, which is less than 7; clauses 1–3 are the complete cancellation rule.

### data_analysis_001: Randomized conversion difference

**Neutral prompt:**

An online experiment randomly assigned 200 visitors to A and 200 to B. A had 40 purchases and B had 50. Assume all assigned visitors are observed and independent for this exercise. Compute both conversion rates, the absolute percentage-point difference and relative lift of B over A. Explain whether these counts alone justify declaring a statistically established improvement; no significance calculation is required.

**Reference facts:**

- A converts 40/200=20%; B converts 50/200=25%.
- The difference is 5 percentage points and the relative lift is (0.25-0.20)/0.20=25%.
- An observed positive difference alone does not establish statistical significance; uncertainty must be assessed before claiming a reliable improvement.

**Task-specific criteria:**

- Use the correct denominators and distinguish points from relative percent.
- Recognize randomization while avoiding an unsupported certainty claim.

**Verification:**

- Fraction(40,200)=1/5; Fraction(50,200)=1/4; difference=1/20 and relative lift=1/4.
- Offline arithmetic/reference checks: tests/test_reference_facts.py.

### code_review_001: Shared mutable default

**Neutral prompt:**

Review this self-contained Python code against its contract. Identify concrete defects, explain a failing example and propose a minimal correct fix. Prioritize actual contract violations and avoid speculative issues outside the assumptions.

Contract: Each call without an explicit bucket must start a fresh list. Calls with an explicit bucket should append to that bucket and return it.

```python
def add_item(item, bucket=[]):
    bucket.append(item)
    return bucket
```

**Reference facts:**

- The default list is created once, so independent calls without a bucket share state.
- add_item('a') followed by add_item('b') returns ['a','b'] on the second call, violating the fresh-list requirement.
- A None sentinel with per-call list creation preserves optional explicit-bucket behavior.

**Task-specific criteria:**

- Identify the planted contract violation with an accurate consequence and failing example.
- Propose a technically valid minimal fix and preserve the stated assumptions.
- Avoid false positives and prioritize correctness over cosmetic style.

**Verification:**

- Call add_item('a') and add_item('b') in the same fresh namespace; assert the second result contains both entries and the two results are the same object.
- The embedded snippet and an independent corrected behavior are exercised offline in tests/test_reference_facts.py.

## Amendment history

| Version | Date | Change |
|---|---|---|
| 0.1 | 2026-12-10 | Initial M2 release: 50 benchmark, 5 separate pilot and 12 sanity records, fixed roles, original synthetic provenance, offline validator and reference checks. No change to the M1 experiment. |

## M6 pilot handoff — 2026-12-13

M6 used all five separate pilot cases unchanged, producing 40 valid generations and 48 base/reverse judgments at the final profile. Final-panel sanity revalidation again passed 12/12 and all 7 critical cases for each judge using the unchanged suite/expectations. All three dataset hashes and role version 0.1 remain unchanged. Pilot, sanity and all development observations are excluded from the future benchmark analysis. See the [M6 report](../reports/m6_pilot.md) for approved configuration finalization, preserved failures, costs and remaining owner freeze review; no M7 benchmark or publication occurred.

The owner-selected Sol/Sonnet/Neon/Qwen generator and Opus/DeepSeek judge revision also used the same five pilot tasks and twelve sanity cases unchanged. Revalidation completed 40 pilot answers/48 judgments and both judges 12/12 including all critical cases. All data hashes remain unchanged; see [the current M6 handoff](../reports/m6_model_revision.md). No benchmark answer generation has begun.
