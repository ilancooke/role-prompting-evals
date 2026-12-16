# Repository Guidelines

## Project Structure & Module Organization

- `src/role_prompting_evals/`: Python package and `role-evals` CLI; generation, evaluation, schemas, storage, budgets, and offline analysis.
- `tests/`: pytest tests, unittest reference checks, and mocked HTTP fixtures.
- `datasets/`: benchmark, separate pilot, and judge-sanity JSONL inputs; provenance and hashes in `datasets/README.md`.
- `configs/`: provisional generation/judge settings and dated catalog snapshots; `prompts/`: versioned judge instructions.
- `scripts/`: dataset validation and public metadata capture. `reports/`: protocol and milestone evidence. `results/` is ignored runtime output.

## Build, Test, and Development Commands

Use Python **3.14.8** and `uv` from the repository root. Set `UV_CACHE_DIR=.cache/uv` in restricted environments.

```sh
uv sync --locked                       # Install locked dependencies
uv run --locked --offline pytest -q     # Run the offline test suite
uv run --locked --offline python scripts/validate_datasets.py
uv run --locked --offline role-evals generate --dry-run
uv run --locked --offline role-evals costs
uv run --locked --offline role-evals sanity --dry-run
uv run --locked --offline role-evals pilot-plan
uv build --wheel                        # Build a wheel
```

Validation checks dataset contracts; dry-run plans requests without inference. Evaluation requires complete saved generations; sanity testing uses its own fixed candidates. See `README.md` for commands, `reports/m4_evaluation.md` for cached builds, `reports/m5_judge_sanity.md` for M5 evidence and `reports/m6_pilot.md` for current pilot preparation/live gates.

## Coding Style & Naming Conventions

Use four-space indentation, `snake_case` functions/modules, `PascalCase` classes, and `UPPER_SNAKE_CASE` constants. Use strict Pydantic contracts and `Decimal` for money. No formatter or linter is configured. Preserve exact paired prompts and version/hash changes to datasets, judge prompts, and effective requests.

## Testing Guidelines

Name files `tests/test_<area>.py` and tests `test_<behavior>`. pytest also collects the unittest checks. Add meaningful regression coverage for mapping, completeness, caching, retries, and accounting. No percentage coverage threshold is configured. Keep tests offline: socket/DNS access is blocked; use dummy credentials, fixture judges, and HTTPX mock transports.

## Commit & Pull Request Guidelines

This workspace has no Git history or established commit convention. Use imperative subjects, such as `Validate judgment cache identity`. PRs should describe the problem, resulting behavior, milestone scope, validation results, and limitations; link relevant issues or roadmap sections. Commits and pushes require explicit authorization.

## Milestone Boundaries & Security

Read `ROADMAP.md`, `reports/experimental_protocol.md`, `reports/m6_model_revision.md` and `reports/m7_benchmark.md` before milestone work. M1–M6 are accepted. The owner explicitly approved M6 on 2026-12-13; protocol/settings/analysis specification are frozen at version 1.0. The owner subsequently approved the M7 implementation plan and paid benchmark execution under a $17 shared M7 allowance and unchanged $25 project ceiling. See `reports/m7_authorization.approved.json`. The owner subsequently approved offline M8 implementation. M9 offline finalization is approved below. Fresh sanity suites, paid calls, commits and pushes remain unauthorized.

The owner selected GPT-6.2 Sol, Sonnet 5.5, Gemini 4 Neon and Qwen4 35B A3B generators, judged by Opus 5.5 and DeepSeek V4.1 Flash 1017. Current completed profiles are `configs/generation.pilot-balanced.approved.yaml`, `configs/judges.pilot-frontier.approved.yaml` and `configs/sanity.m6-frontier.approved.yaml`. All use max_tokens=16384. Reasoning is medium/medium/medium/high for generators and medium/low for Opus/DeepSeek. Providers remain OpenAI, Anthropic, Google Vertex global, Alibaba, Anthropic and DeepInfra FP8. Sonnet/Opus family overlap is disclosed; returned endpoint/precision were unavailable. Public catalog snapshots are preserved in `configs/catalog/m6-2026-12-13-balanced/` and the earlier snapshot bindings for exact unchanged requests.

The owner explicitly approved **up to $3 additional M6 spending** for the revised panel. It completed exactly **80 new calls**: 24 fresh sanity, 20 generations and 36 judgments, with **20 generation and 12 judgment cache hits**, no retries or truncations. Both judges passed 12/12 and all 7 critical cases. Final runs `m6-balanced-generation-v1`, `m6-balanced-evaluation-v1` and `m6-sanity-frontier-v1` resume with zero calls. The pilot has 40 answers, 40 base and 8 audit judgments; agreement 16/20 and reversal consistency DeepSeek 4/4, Opus 3/4. Pilot diagnostics are not benchmark findings.

Revision spending is **$0.63380695272**, all M6 **$1.53876884192**, cumulative project **$1.57759404896**, with no unknown bills or pending attempts. Key usage **$1.577593986** exactly matches truncating each known charge to nine decimals; preserve both precision views and raw evidence. The completed cumulative M6 application cap is $3.90496188920. Unused authorization is not permission for more calls. `reports/m6_model_revision.approved.json` records completed authorization; earlier profiles, failures, partial runs, proposals, responses and costs remain historical evidence. Always share the authoritative `results/` ledger; never reset its baseline or mix synthetic ledgers into paid results.

**All account monetary-limit and other account-setting changes belong to the owner, never the agent.** Before M7, the owner increased the key limit to $50 with no reset and added funds. Read-only preflight verified $28.422406014 available credit and $1.577593986 key usage. The agent made no account/funding changes. M7 application configurations activate only the explicitly approved $17 shared allowance; the $25 project ceiling remains unchanged.

Keep credentials only in `OPENROUTER_API_KEY`; the ignored `.env` must be explicitly loaded without display. Recorded SDK/DeepEval runners remain authoritative. Environment-only `scripts/pilot_live.py`, `pilot_transport.py`, `run_m6_sanity.py` preserve exact requests, durable reservations, raw billing and exclusive no-replay markers for tool-dispatched curl. Never replay dispatched requests. The new queue is `.cache/m6-frontier-live/queue`; temporary credential files are removed. SDK/curl retries are disabled; application attempts are capped at three unchanged requests, SDK/curl timeout240 and bridge wait300. Latency includes orchestration.

Prefer offline `pilot-report --run-id m6-balanced-evaluation-v1` and `sanity-report --run-id m6-sanity-frontier-v1`. All 326 tests and 36 subtests, dataset validation, zero-call resumes, offline wheel build and actual relocated packaged reporting pass. Source, datasets, roles, judge prompt and dependencies are unchanged by the model revision. Statistical calculations/notebook remain M8.

`reports/m6_acceptance.json` records owner approval and `reports/m6_freeze.approved.json` is the immutable frozen protocol record. The reviewed `.proposed.json` and its archived inputs remain historical evidence. Preserve `configs/generation.benchmark.frozen.yaml` and `configs/judges.benchmark.frozen.yaml` with their original $0 allowances. Separately approved M7 execution profiles are `configs/generation.benchmark.approved.yaml` and `configs/judges.benchmark.approved.yaml`: identical frozen experimental settings, $17 shared `m7-benchmark` allowance. The measured estimate is $11.991611700645, or $14.98951462580625 with 25% contingency; the higher-output stress scenario plus contingency is $26.79218090271625 and exceeds $25, so completion is not guaranteed. Replan judging from all 400 complete saved answers, reserve every request, and pause on budget/validity failures. Never reduce scope, substitute models/settings, impute ties or increase limits automatically. Use `scripts/benchmark_live.py` with `.cache/m7-live/queue` for recorded delivery. No dispatched request may be replayed. Preserve the original ledger prefix and both billing precision views. Offline reporting uses `benchmark-report`; stop at M7 for owner review.

## Current M7 completion

**M7 is complete and accepted by the owner. Its initial stop-before-M8 instruction is historical; the owner subsequently approved the M8 offline analysis plan. No more paid calls. M9 offline finalization is approved below.** Current state: `reports/m7_status.json`; handoff: `reports/m7_resume.md`; completion report: `reports/m7_benchmark.md`. All 400 valid answers, 200 pairs, 400 base judgments and 80 reversed audits are complete. The audit uses the same 40 pairs for both judges, two per category/generator stratum. Actual M7 HTTP calls: 881 (401 generation, 480 judging), including one billed Gemini transport timeout and its single unchanged retry. The separate undispatched cancellation at sequence 227 remains reconciled to $0; never replay failed marker 400. The owner-supplied generation ID and authenticated billing/content lookup evidence resolved its $0.016593 charge. Judging had zero failures/retries; no accepted responses are truncated.

M7 spend **$9.09235078896**, cumulative project **$10.66994483792**, within approved $17 M7/$25 project limits. Key usage **$10.669944622** exactly matches individually truncating known charges to nine decimals; preserve both precision views. Available account credit was $19.330055378 at final read-only check. Initial final key read lagged recent charges; follow-up key/credits reads match the entire ledger. No unknown bills, pending attempts or reservations remain. Runner exited, lock free, queue clear, temporary credentials removed. Last delivery 882; the next sequence would be 883 only if separately authorized work ever requires it.

All **346 tests and 36 subtests** passed; dataset validation has zero errors and the same previously reviewed similarity flag. Both actual completed runs resume with client construction/network blocked and zero calls, without altering ledger/markers. The built wheel matches current source and reproduces the actual completed report from relocated saved files with original project inputs/source, network and DeepEval imports blocked, no API key and cwd /tmp.

The immutable raw artifact is `results/frozen/m7-benchmark-evaluation-v1/`; all **4,872 inventory file hashes** verify. It includes the cumulative ledger, all linked historical run records, copied inputs/source/evidence and the full credential-free delivery queue. Frozen and live saved reports agree; the authoritative live ledger/baseline and original prefix remain unchanged. Inventory SHA256: `9dc7067f425e387000360997170e5cee4d7c785844bb0e5f0f48a68a249d7f75`. Do not mutate this snapshot or reset the live ledger. Current completion/proof records added after freeze remain alongside it in results/m7-evidence.

Protocol/settings/data/prompts and pre-existing inference dependency versions remain frozen; separately approved M8 adds an analysis dependency group. Optional returned endpoint/precision metadata may be unavailable; family overlap and orchestration latency limitations remain disclosed. No further Firefox access, account-setting changes, fresh sanity suites, commits or pushes. M7 is accepted. The subsequent M8 authorization/completion is recorded below. M9 offline finalization is approved below.


## Current M8 completion

**M8 offline implementation and analysis are complete and owner accepted on 2026-12-16.** See `reports/m8_acceptance.json`, `reports/m8_analysis.md`, `reports/m8_status.json`, `reports/m8_validation.json` and `notebooks/experiment_results.ipynb`. M9 finalization is separately authorized below.

The fixed analysis uses 50 task clusters, judges within 200 pairs, generators within tasks, and only 400 base judgments. All 80 audits remain separate. Results: preference **0.52625**, frozen 10,000-resample stratified whole-task bootstrap seed 20261213 interval **[0.485, 0.5675]**; exploratory t(49)=1.130468, p=0.263782. Agreement 130/200, unweighted kappa 0.441764; reversal consistency DeepSeek 26/40 and Opus 29/40. Subgroups are descriptive, with no equivalence or confirmed subgroup claims. Undefined statistics are null with a reason.

Use `UV_CACHE_DIR=.cache/uv uv run --locked --offline --group analysis role-evals benchmark-analysis`; optional `--output-dir reports/m8_artifacts` writes derived JSON/eight CSV tables/five PNG figures outside raw artifacts. Execute the notebook through `scripts/run_analysis_notebook.py`. The fresh in-process kernel avoids socket binds; notebook guards remove credentials and block Python network connections, API clients and DeepEval imports. Run the full suite with `--group analysis` to include scientific/notebook tests. See the validation record for final counts.

All **391 tests and 36 subtests** pass, with zero dataset errors and the same reviewed similarity flag. Repository and relocated notebooks execute all seven cells without errors. Actual installed-wheel CLI/notebook reproduction blocks original project reads/network/DeepEval/API clients and matches all derived JSON/artifact hashes. All 4,872 frozen hashes verify. The added analysis group contains SciPy, pandas, matplotlib, nbformat, nbclient and ipykernel; all 82 pre-existing locked package versions are unchanged. The owner installed these approved packages after this environment rejected package-fetch escalation. Frozen M7 files/ledger/protocol/settings/data/prompts and historical approval records are unchanged. Never write inside `results/frozen/m7-benchmark-evaluation-v1/` or reset the live ledger. M8 API spending is $0; project remains **$10.66994483792**, with the saved nine-decimal key view **$10.669944622**. No fresh account reads were made.


## Current M9 finalization

The owner approved the revised M9 finalization plan on 2026-12-16. This section supersedes earlier stop-before-M9 instructions. M1–M8 are accepted. Complete code review fixes, the findings report, package documentation, documented locked package versions and installed-wheel reproduction, integrity/hygiene checks and the final owner handoff. No new inference, account changes, commits or pushes are authorized. Preserve historical records, frozen M7 evidence, the live ledger and accepted M8 notebook/artifacts. Use separate M9 notebook and derived outputs. Do not mark M9 owner accepted without an explicit owner instruction.

M9 is complete pending owner acceptance. The owner removed the completely fresh installation requirement on 2026-12-16. Exact Python/package versions are documented in `reports/dependency_versions.md` and the unchanged `uv.lock`. See `reports/m9_finalization.md`, `reports/m9_status.json` and `reports/m9_validation.json`. The fresh install was blocked by missing cached analysis packages and unavailable DNS. Isolated installed-wheel reproduction uses locally copied locked third-party distributions and documents that constraint. The default notebook runner now uses `notebooks/final_results.ipynb` and `reports/m9_artifacts/`.
