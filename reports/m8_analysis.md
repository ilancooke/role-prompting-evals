# M8 — Saved benchmark analysis and uncertainty

**Role preference is 52.625%, with a 95% task-clustered bootstrap interval of 48.5%–56.75%.** The estimated difference from 50% is **+2.625 percentage points**, with an interval of **−1.5 to +6.75 points**. This is tie-adjusted judge-measured preference, not the percentage of decisive wins. The exploratory task-level t-test gives **t(49)=1.130468, p=0.263782**. At alpha 0.05 the benchmark does not establish an average preference advantage. The interval remains compatible with a small disadvantage or an advantage; nonsignificance does not establish equivalence or that roles are useless.

**Milestone status:** M8 implementation and offline analysis are complete and owner accepted on 2026-12-16. See the [acceptance record](m8_acceptance.json). The owner approved the M8 plan after accepting M7. M9 remains unstarted and unauthorized. No paid calls, account changes, commits, pushes or publication were performed in M8.

![Overall role preference and uncertainty](m8_artifacts/preference_overall.png)

## Inputs and frozen method

The immutable input is `results/frozen/m7-benchmark-evaluation-v1/`, using generation run `m7-benchmark-generation-v1` and evaluation run `m7-benchmark-evaluation-v1`. All 4,872 inventoried files verify; inventory SHA256 is `9dc7067f425e387000360997170e5cee4d7c785844bb0e5f0f48a68a249d7f75`. The accepted [protocol](experimental_protocol.md#6-analysis-specification) and [M6 freeze](m6_freeze.approved.json) remain unchanged. The original M7 report still reproduces unchanged.

| Observation | Count | Role in analysis |
|---|---:|---|
| Unique benchmark tasks | 50, ten per category | Unit of inference |
| Generation answers | 400 | Two conditions for four generators per task |
| Task/generator pairs | 200 | Each assessed by both judges |
| Base judgments | 400 | Primary preference and judge agreement |
| Audited pairs | 40, shared by both judges | Two pairs per category/generator stratum |
| Reversed judgments | 80, 40 per judge | Separate diagnostics only |

The generators are GPT-6.2 Sol, Claude Sonnet 5.5, Gemini 4 Neon and Qwen4 35B A3B. The judges are DeepSeek V4.1 Flash 1017 and Claude Opus 5.5. Exact prompts, models/providers, reasoning settings, token limits, task/reference data and judge settings remain frozen. Pilot, sanity and development observations contribute no preference observations; their spending remains included in project accounting.

Each base verdict is decoded using its saved candidate mapping: role=1, control=0, tie=0.5. Average the two judges within each pair, then four generators within each task, then 50 equally weighted tasks. A pair mean of 0.5 can represent two ties or opposing winners; individual labels are retained.

The interval uses **10,000 resamples**, Python `random.Random`/MT19937 **seed 20261213**, and linearly interpolated 0.025/0.975 quantiles. Categories and task IDs are sorted; each resample draws ten whole tasks with replacement within each category using `randrange`. Resampling complete task means is algebraically equivalent to retaining every fixed model/judge observation in each selected task. The t-test is the frozen exploratory two-sided one-sample test of the 50 task means against 0.5, with 49 degrees of freedom. Undefined zero-variance tests and undefined kappa produce JSON nulls with reasons, rather than fabricated finite values.

## Base verdicts and judge reliability

| Judge | Role wins | Control wins | Ties | Base denominator | Preference |
|---|---:|---:|---:|---:|---:|
| DeepSeek | 59 | 49 | 92 | 200 | 52.50% |
| Opus | 52 | 41 | 107 | 200 | 52.75% |
| Pooled | 111 | 90 | 199 | 400 | 52.625% |

The judges agree exactly on **130/200 pairs (65%)**. Unweighted **Cohen's kappa is 0.441764**; chance agreement from the observed marginals is 0.373025. Similar overall preferences do not imply identical judgments: the three-label contingency table is below, with DeepSeek as rows and Opus as columns. Agreement and kappa measure reliability, not correctness or expert validity.

| DeepSeek / Opus | Role | Control | Tie |
|---|---:|---:|---:|
| Role | 34 | 4 | 21 |
| Control | 9 | 25 | 15 |
| Tie | 9 | 12 | 71 |

![Base verdict distributions](m8_artifacts/verdict_distributions.png)

## Reverse-order diagnostics

| Judge | Consistent decoded verdicts | Audited pairs | Consistency |
|---|---:|---:|---:|
| DeepSeek | 26 | 40 | 65.0% |
| Opus | 29 | 40 | 72.5% |

Every reversed judgment is excluded from primary preference, agreement and subgroup estimates. Transitions include role/control reversals and movement to/from ties; all nine possible transitions per judge, including zero counts, are exported in [audits.csv](m8_artifacts/audits.csv). Reversal disagreements combine position sensitivity and ordinary judge variability. These data do not isolate a causal position effect, and agreement after reversal does not prove absence of bias.

![Inter-judge and audit transition tables](m8_artifacts/agreement_and_audits.png)

## Descriptive generator and use-case summaries

| Generator | Task clusters | Pairs | Base verdicts | Preference |
|---|---:|---:|---:|---:|
| Claude Sonnet 5.5 | 50 | 50 | 100 | 50.5% |
| Gemini 4 Neon | 50 | 50 | 100 | 49.5% |
| GPT-6.2 Sol | 50 | 50 | 100 | 50.5% |
| Qwen4 35B A3B | 50 | 50 | 100 | 60.0% |

| Category | Task clusters | Pairs | Base verdicts | Preference |
|---|---:|---:|---:|---:|
| Code review | 10 | 40 | 80 | 49.375% |
| Data analysis | 10 | 40 | 80 | 60.625% |
| Legal reasoning | 10 | 40 | 80 | 53.125% |
| Math tutoring | 10 | 40 | 80 | 41.875% |
| Software architecture | 10 | 40 | 80 | 58.125% |

These are descriptive patterns within the selected sample and fixed panel. There are no subgroup significance tests, model-ranking claims or confirmed interaction findings. The 20 category/generator cells each contain ten tasks, ten pairs and 20 base verdicts; their counts and scores are in [preferences.csv](m8_artifacts/preferences.csv). The 50 task clusters are shared across model summaries and must not be counted four times as independent tasks.

![Descriptive generator and category results](m8_artifacts/preference_breakdowns.png)

## Response length, latency and cost

All paired differences below are role minus control, using the 50 complete saved pairs per generator. Latency is end-to-end client latency including operator/transport orchestration. Completion token usage can include billed reasoning and is not a common tokenizer across models. Means and medians, accepted-response cost totals and recorded token summaries are exported in [operations.csv](m8_artifacts/operations.csv), [paired_summary.csv](m8_artifacts/paired_summary.csv) and the 200-row [paired_differences.csv](m8_artifacts/paired_differences.csv).

| Generator | Mean character difference | Median character difference | Mean latency difference, seconds | Median latency difference, seconds | Mean successful-response cost difference, USD |
|---|---:|---:|---:|---:|---:|
| Claude | +132.02 | +118 | +2.928 | +0.500 | +0.0005306 |
| Gemini | +107.94 | +69.5 | −1.108 | −0.045 | −0.0003321 |
| GPT | +33.80 | −1.5 | +0.268 | −0.019 | +0.0000892 |
| Qwen | +729.62 | +420 | +3.836 | +1.733 | +0.0001656072 |

For example, Qwen's role responses are longer on average and have the largest descriptive preference. This does not identify verbosity as a causal mechanism or establish that additional length improved correctness. Mean latency changes can reflect orchestration outliers; the medians give complementary context.

![Successful generation length, latency and cost](m8_artifacts/generation_operations.png)

| Accounting view | USD |
|---|---:|
| Accepted benchmark responses | 9.07575778896 |
| Billed timeout overhead | 0.01659300000 |
| All M7 spending | 9.09235078896 |
| Cumulative project spending | 10.66994483792 |
| Known cumulative charges individually truncated to nine decimals | 10.669944622 |
| Additional M8 API spending | 0 |

The full-precision ledger and independently recorded key-usage precision view remain unchanged. The lower-precision number reproduces the saved final key usage; M8 made no new account lookup. M7's 881 HTTP calls comprise 401 generation and 480 judging calls, including one billed generation timeout and its single unchanged retry. A separate undispatched cancellation remains reconciled to $0. Judging had no failures/retries, and no accepted responses were truncated. Costs include the failure; operational response summaries use accepted successes and label that distinction. No unknown bills or pending reservations remain.

## Traceable example error analysis

Examples are selected by a declared lexical rule: the first task-ID/generator pair with each unanimous role/control/tie outcome, the first inter-judge disagreement, and the first audit transition for each judge. This rule yields six examples concentrated in code review. They illustrate mechanisms and judging boundaries, not representative error frequencies. Full candidate text, supplied references, rubric, response hashes, decoded judgments, explanations and request/attempt IDs are preserved under `examples` in [analysis.json](m8_artifacts/analysis.json); no model-generated code was executed for this review.

- **Role preferred: `code_review_001/qwen`.** Both responses diagnose the shared mutable default and provide the correct `None`-sentinel fix. The control response mislabels `add_item(4)` as an explicit-bucket call even though no bucket is passed, and gives a garbled description of `__defaults__`. Both judges prefer the role response. The preferred answer is still imperfect: its rejected-fix discussion treats `bucket=bucket[:]` as if it merely repeated the default-value bug, though an unbound `bucket` would instead raise `NameError`. Relative preference does not certify error-free output.
- **Control preferred: `code_review_002/qwen`.** Both identify the mixed inclusive/exclusive binary-search bound and give the same correct one-line fix. The role response incorrectly claims that searching `[1,3,5]` for `2` raises `IndexError`; tracing the supplied original code instead returns `-1`. It also reports index 0 for the fixed four-equal-elements example, although its fix returns index 1. Both judges prefer control, whose opening claim about every absent target is itself overbroad and contradicted by its later correct example. Confident presentation and a correct main fix can coexist with erroneous demonstrations.
- **Tie: `code_review_001/claude`.** Both answers identify the same defect, show an accurate failure and preserve explicit-bucket identity with the same fix. Both judges tie them despite differences in detail. A tie here reflects comparable task coverage, rather than missing output or an imputed decision.
- **Opposite winners: `code_review_003/claude`.** Both answers find SQL interpolation/quoting problems and propose parameterization. DeepSeek prefers control, citing an overgeneralized bare-string binding-error claim in the other answer; Opus prefers role for its explicit one-element-tuple explanation. Their pair average is 0.5 even though neither judge chose tie. The separate labels prevent that distinction from disappearing in aggregate arithmetic.
- **DeepSeek audit transition: `code_review_003/gpt`.** Its base verdict prefers control for a conditional collation caveat; its reversed verdict ties the answers and treats that caveat as unnecessary under the stated assumptions. The candidates and hashes are unchanged. This is evidence of verdict sensitivity near a rubric boundary, without identifying whether position or ordinary variability caused the change.
- **Opus audit transition: `code_review_005/claude`.** The base verdict ties two correct component-containment fixes; reversal favors control, citing the other answer's inaccurate claim that `Path.resolve()` does not consult the filesystem. The supplied task excludes symlink races, so this is a secondary explanatory issue rather than a different core fix. Both judgments are retained without choosing the more convenient one.

## Limitations and interpretation

The 50 tasks are a curated, budget-driven convenience sample, not a random representative sample of user requests. Resampling tasks within the five fixed categories and the t-test's independent-task approximation cannot remove curation bias, related templates or shared reference errors. Inference is conditional on the selected categories, exact persona sentences, models, provider configurations and judges. The added persona tokens are not separated from persona semantics.

One generation per condition does not estimate within-prompt response variability. Ten-task category/model cells are small, subgroup patterns have limited power, and no confirmatory subgroup tests or equivalence tests were specified. The interval permits multiple practically different effects. No practical-effect threshold was frozen, so neither a p-value nor a point estimate alone resolves practical usefulness.

LLM judges are not human experts. Passing sanity checks demonstrates engineering readiness on clear cases; it does not validate every judgment on ambiguous benchmark answers. Agreement can coexist with shared errors, style/length preferences or common reference mistakes. Sonnet generation and Opus judging share the Claude family. Both candidates in each pair share a generator and DeepSeek supplies an outside-family view, but that does not eliminate family/style bias.

The reversal audit combines position sensitivity with ordinary variability, and relative comparisons can favor one flawed response over another. Visible character counts, provider completion-token accounting and orchestration latency measure different things. Optional returned endpoint/precision fields remain unavailable where the API omitted them. The results support no population-wide, novelty, state-of-the-art, absolute-quality or confirmed subgroup claims.

## Reproduction, validation and implementation record

```sh
UV_CACHE_DIR=.cache/uv uv sync --locked --group analysis

# JSON to stdout; read-only by default, with no API credential required.
UV_CACHE_DIR=.cache/uv uv run --locked --offline --group analysis role-evals benchmark-analysis

# Derived exports are outside the immutable snapshot.
UV_CACHE_DIR=.cache/uv MPLCONFIGDIR=.cache/matplotlib uv run --locked --offline --group analysis \
  role-evals benchmark-analysis --output-dir reports/m8_artifacts

# Seven cells in a fresh IPython kernel, with Python networking/API clients blocked.
UV_CACHE_DIR=.cache/uv uv run --locked --offline --group analysis \
  python scripts/run_analysis_notebook.py

UV_CACHE_DIR=.cache/uv MPLCONFIGDIR=.cache/matplotlib uv run --locked --offline --group analysis pytest -q
UV_CACHE_DIR=.cache/uv uv run --locked --offline --group analysis python scripts/validate_datasets.py
UV_CACHE_DIR=.cache/uv uv lock --check --offline
UV_CACHE_DIR=.cache/uv uv build --wheel --offline --no-index --find-links .cache/wheels
```

The notebook is [experiment_results.ipynb](../notebooks/experiment_results.ipynb). Reusable modules are [statistics.py](../src/role_prompting_evals/statistics.py), [benchmark_analysis.py](../src/role_prompting_evals/benchmark_analysis.py) and [analysis_exports.py](../src/role_prompting_evals/analysis_exports.py). Existing minimal `analyze`, pilot reporting and M7 `benchmark-report` semantics remain unchanged. The analysis JSON records source/input identities and hashes, runtime/package versions, frozen settings and the verified inventory; [artifacts.json](m8_artifacts/artifacts.json) hashes the JSON, eight CSV tables and five PNG figures.

The analysis group adds SciPy, pandas, matplotlib, nbformat, nbclient and ipykernel with their locked dependencies. All **82 pre-existing locked package versions are preserved**. New package retrieval was blocked by DNS restrictions and an escalation-policy rejection; the owner installed the approved dependencies from an unrestricted terminal. Jupyter filesystem socket binding was also blocked. The runner therefore uses a fresh in-process ipykernel through nbclient in a new Python process, with small client/output adapters and history disabled. This changes execution mechanics, not notebook content, task sampling or statistical methods.

| Acceptance check | Result |
|---|---|
| Offline regressions and new M8 tests | **391 tests and 36 subtests passed**, including 45 new M8 tests |
| Dataset validation | 50/5/12 records, zero errors, same reviewed similarity flag |
| Lock/environment | Lock check passes; locked analysis sync dry-run makes no changes |
| Independent statistical reconstruction | Task scores, overall preference, seeded bootstrap bounds and t statistic match |
| Notebook | All seven code cells execute in order, without errors; text and rich outputs captured |
| Installed wheel and relocated inputs | Original M7 report matches; M8 CLI/notebook JSON and all 14 artifact hashes match repository outputs |
| Isolation during relocated reproduction | Original project reads, networking, DeepEval imports and API clients blocked; credentials removed |
| Integrity and scope | All 4,872 frozen hashes verify; ledger/baseline and frozen protocol/settings/data/prompts unchanged; zero inference calls |

The relocated environment used locally installed locked distributions copied into an isolated venv because the offline cache lacked some package artifacts; the project itself was installed from the actual built wheel. This verifies packaged saved-result reproduction and isolation, rather than claiming a fresh online installation. Public fresh-environment/release validation remains M9.

Final test, notebook, relocated installed-wheel and integrity evidence is recorded in [m8_validation.json](m8_validation.json), with the milestone handoff in [m8_status.json](m8_status.json). The immutable M7 snapshot, live ledger/baseline, protocol, settings, datasets, prompts and historical approvals remain unchanged. M8 is owner accepted. Stop before M9. M9, paid calls, account changes, commits, pushes and publication require separate authorization.
