# Do LLMs Still Need a Role?

Adding a short expert-role sentence to detailed user instructions produced a **52.625% tie-adjusted role preference**, with a **95% task-clustered bootstrap interval of 48.5%–56.75%**. The estimated difference from 50% is +2.625 percentage points, with an interval of −1.5 to +6.75 points. This experiment does not establish an average advantage. Effects with practical consequences remain compatible with the interval, including a five-point benefit. Equivalence was not tested.

## Research question and design

The question is whether these particular expert-role sentences improve relative response quality as measured by a fixed pair of model judges when added to otherwise identical, detailed user prompts. The estimand gives equal weight to tasks, generators and judges. It includes the extra tokens introduced by the sentence.

The benchmark contains 50 original synthetic tasks, ten each in software architecture, math tutoring, legal reasoning, data analysis and code review. Four generators each answer every task twice in fresh independent requests, once per condition. The control receives the stored task text. Treatment receives the category's fixed role sentence, a blank line and the same text. Tools, retrieval and chat history are absent. There is one generation per condition.

| Generator | Provider | Reasoning |
|---|---|---|
| GPT-6.2 Sol | OpenAI | medium |
| Claude Sonnet 5.5 | Anthropic | medium |
| Gemini 4 Neon | Google Vertex global | medium |
| Qwen4 35B A3B | Alibaba | high |

All generators and judges use a 16,384-token maximum. Judges are Claude Opus 5.5 through Anthropic with medium reasoning and DeepSeek V4.1 Flash 1017 through DeepInfra FP8 with low reasoning. Temperature is omitted. Provider fallbacks are disabled. Returned endpoint/precision details were sometimes unavailable. Claude generation and judging share a model family.

The [accepted protocol](experimental_protocol.md) and [freeze](m6_freeze.approved.json) predate benchmark execution. Separate pilot and sanity data are excluded from findings. Both judges passed all 12 sanity cases, which include five swapped presentations of underlying cases. This is an engineering gate, without an estimate of general evaluator accuracy.

## Evaluation and statistics

Two judges independently assess each of 200 pairs using the neutral task, reference facts and rubric. Generator and condition labels are withheld. Candidate order is randomized separately for each judge and retained for decoding. Visible answer style may still reveal clues. Both judges evaluate the same 40-pair stratified subset in reversed order, producing 80 diagnostic judgments.

Role wins receive 1, ties 0.5 and control wins 0. Average judges within pairs, then four generators within each task, then the 50 task means. The 50 tasks form the inferential units. The 400 base judgments share tasks, generators and judges. Reversed audits never enter the primary estimates.

The frozen analysis uses 10,000 whole-task bootstrap resamples within the five categories, ten tasks per category, MT19937 seed 20261213 and linearly interpolated percentile bounds. An exploratory two-sided one-sample t-test compares the task means with 0.5. It gives t(49)=1.130468, p=0.263782. The curated sample and independent-task approximation constrain interpretation. No practical threshold or confirmatory subgroup tests were specified.

![Overall preference](m9_artifacts/preference_overall.png)

## Base results

| Judge | Role wins | Control wins | Ties | Judgments | Preference |
|---|---:|---:|---:|---:|---:|
| DeepSeek | 59 | 49 | 92 | 200 | 52.50% |
| Opus | 52 | 41 | 107 | 200 | 52.75% |
| Pooled | 111 | 90 | 199 | 400 | 52.625% |

Nearly half of individual judgments tie. A pair mean of 0.5 can also arise when the judges select opposite winners. Relative preference does not establish absolute answer quality.

The judges agree on 130/200 pairs, with unweighted Cohen's kappa 0.441764. On 57 pairs, one judge ties while the other selects a winner. On 13 pairs, the judges select opposite winners. Reversal consistency is DeepSeek 26/40 and Opus 29/40. These diagnostics measure reliability. Shared reference errors, family preferences and style preferences can remain. Reversal disagreements combine position effects and ordinary judge variability.

## Descriptive patterns

| Generator | Role wins | Control wins | Ties | Preference |
|---|---:|---:|---:|---:|
| GPT | 17 | 16 | 67 | 50.5% |
| Claude | 27 | 26 | 47 | 50.5% |
| Gemini | 17 | 18 | 65 | 49.5% |
| Qwen | 50 | 30 | 20 | 60.0% |

Qwen accounts for 20 of the 21 net role wins. Its software architecture cell accounts for 14, with 16 role wins, two control wins and two ties across 20 judgments on ten tasks. This concentration motivates follow-up hypotheses. It does not identify an effect of model size, capability or reasoning effort.

| Category | Preference | Tasks |
|---|---:|---:|
| Code review | 49.375% | 10 |
| Data analysis | 60.625% | 10 |
| Legal reasoning | 53.125% | 10 |
| Math tutoring | 41.875% | 10 |
| Software architecture | 58.125% | 10 |

All subgroup summaries are descriptive. Fixed category wording, task structure and domain are confounded. No subgroup differences are confirmed.

![Descriptive subgroups](m9_artifacts/preference_breakdowns.png)

## Additional exploratory diagnostics

The independent review examined these diagnostics after seeing the results. They do not replace the prespecified analysis and are reproducible from `analysis.json` and `paired_differences.csv`.

- Excluding Qwen yields a descriptive aggregate preference of 50.1667% for the remaining fixed panel.
- Substituting the 80 reversed verdicts for their original audited verdicts changes aggregate preference to 52.125%. The primary result continues to use only the original base schedule.
- Role answers are longer in 126/200 pairs. Of 201 decisive judgments, 130 favor the longer answer, or 64.7%. Additional detail may improve coverage or influence judges. This association does not identify the mechanism.
- Qwen's role answers average 729.62 additional characters, about 21.6% over control. Its architecture responses average 2,049 additional characters. The relative roles of verbosity and correctness remain unresolved.

The benchmark is rich enough to show both correct and flawed preferred answers. See the traceable examples in the [accepted error analysis](m8_analysis.md#traceable-example-error-analysis). Their declared lexical selection concentrates them in code review, so they illustrate judging behavior without estimating error prevalence.

## Cost and operations

| Accounting view | USD |
|---|---:|
| Accepted benchmark responses | 9.07575778896 |
| Billed timeout | 0.016593 |
| M7 total | 9.09235078896 |
| Entire project | 10.66994483792 |
| Saved account precision view | 10.669944622 |
| M8 and M9 inference spending | 0 |

There were 881 actual benchmark HTTP calls, including one billed generation timeout and one unchanged retry. A separate undispatched cancellation was reconciled to zero. Judging had no failures or retries. No accepted answer was truncated. Keep the full ledger precision and observed per-charge nine-decimal key view. End-to-end latency includes orchestration, and token counts use provider-specific accounting.

## Interpretation and limits

The findings support checking the value of a role sentence on the intended model and tasks. They do not justify treating roles as universally helpful or unnecessary. Clear task instructions are common to both conditions, so their contribution was not experimentally varied.

The tasks are a curated convenience sample with related structures. Ten math tasks share a tutoring format and ten code tasks share a review rubric. Bootstrap uncertainty cannot remove selection bias. Four generators and two judges are fixed choices, with only one generation per condition. Within-prompt variation is not separately estimated. There is no human preference calibration or absolute correctness measure. Conclusions concern these exact sentences and settings.

The full methods, raw inventory identity, tables, figures and execution evidence are available through the [README](../README.md), [M8 report](m8_analysis.md), [M9 artifacts](m9_artifacts/artifacts.json) and [finalization record](m9_finalization.md). The original raw snapshot and accepted M8 outputs remain unchanged.
