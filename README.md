# Do LLMs Still Need a Role?

A paired experiment testing whether adding a fixed expert-role sentence to an otherwise identical, detailed user prompt improves judge-measured response quality.

M1–M8 are owner accepted. M9 is complete and pending owner acceptance under the revised [roadmap](ROADMAP.md). The frozen experiment contains 50 synthetic tasks, four generators, two conditions and two fixed model judges. Overall tie-adjusted role preference is **52.625%**, with a 95% task-clustered bootstrap interval of **48.5%–56.75%**. The exploratory task-level test gives p=0.264. The evidence does not establish an average advantage or equivalence.

Read [findings](reports/findings.md), [finalization](reports/m9_finalization.md) and [status](reports/m9_status.json). The accepted M8 [analysis](reports/m8_analysis.md), [notebook](notebooks/experiment_results.ipynb) and [artifacts](reports/m8_artifacts/artifacts.json) remain historical reproducibility evidence.

## Setup

Use Python **3.14.8** and `uv` from the repository root. This project uses POSIX file locks and was verified on macOS. Install the exact locked dependencies including analysis and development tools.

```sh
UV_CACHE_DIR=.cache/uv uv sync --locked --group analysis
UV_CACHE_DIR=.cache/uv uv run --locked --offline --group analysis pytest -q
UV_CACHE_DIR=.cache/uv uv run --locked --offline python scripts/validate_datasets.py
```

The first installation needs access to the locked package artifacts through a package index or a complete cache. `--offline` commands require those packages already installed or cached. A complete local wheelhouse can be used with `uv sync --locked --offline --no-index --find-links /path/to/wheels --group analysis`.

## Data flow

```mermaid
flowchart LR
    D[Tasks and frozen configuration] --> G[Paired generation requests]
    G --> J[Recorded responses and shared billing journal]
    J --> E[Blinded rubric judging and reversed audits]
    E --> F[Immutable raw snapshot with hash inventory]
    F --> A[Offline task-level analysis]
    A --> T[Tables, figures and notebook]
```

Generation uses the OpenAI SDK through OpenRouter. Evaluation uses a custom DeepEval arena metric and a recorded OpenRouter model adapter to preserve runner-controlled ordering, ties and one planned call per judgment. Control receives the exact task text. Treatment receives the fixed category role sentence, a blank line and that task text. References and rubrics reach judges only.

Judgments decode role wins as 1, ties as 0.5 and control wins as 0. Average the two judges within each pair, four generators within each task and 50 tasks overall. Resample whole tasks within five fixed categories. All 80 reversed judgments are diagnostic only. See the frozen [protocol](reports/experimental_protocol.md) and [analysis methods](reports/m8_analysis.md).

## Reproduce saved results

These commands operate offline and need no API credentials. The default input is `results/frozen/m7-benchmark-evaluation-v1/`. Results are ignored by version control and must be supplied separately when moving the package. A wheel contains code, so also copy saved results, the notebook and runner as needed.

```sh
UV_CACHE_DIR=.cache/uv uv run --locked --offline --group analysis role-evals benchmark-analysis
UV_CACHE_DIR=.cache/uv uv run --locked --offline --group analysis role-evals benchmark-analysis --output-dir reports/m9_artifacts
UV_CACHE_DIR=.cache/uv uv run --locked --offline --group analysis python scripts/run_analysis_notebook.py --notebook notebooks/final_results.ipynb --output-dir reports/m9_artifacts --executed-notebook notebooks/final_results.ipynb
```

For relocated inputs, add `--results-dir /path/to/snapshot`. Frozen analysis requires `inventory.json` and validates every listed file plus absence of unlisted files. Compare its SHA256 to the accepted value `9dc7067f425e387000360997170e5cee4d7c785844bb0e5f0f48a68a249d7f75`. The internal Python option `require_inventory=False` exists for synthetic test fixtures and does not bypass other cohort checks. The CLI always requires an inventory.

The final notebook derives numerical conclusions from its computed report. Its in-process kernel avoids socket binds and blocks Python connections, API clients and DeepEval imports. Fresh execution overwrites only the explicitly selected derived outputs and executed notebook. Keep outputs outside raw snapshots and saved runs. The older M8 notebook retains its accepted historical narrative.

## Commands and artifact locations

| Path or command | Purpose |
|---|---|
| `src/role_prompting_evals/` | CLI, scheduling, schemas, persistence, budgets and analysis |
| `datasets/` | 50 benchmark, five separate pilot and 12 sanity records |
| `configs/`, `prompts/` | Versioned settings, catalogs and judge instructions |
| `tests/` | Offline HTTP mocks, reference checks and regression tests |
| `results/attempts.jsonl`, `results/project.json` | Authoritative cumulative journal and original baseline |
| `results/frozen/m7-benchmark-evaluation-v1/` | Immutable raw snapshot, linked runs and delivery evidence |
| `reports/m8_artifacts/` | Accepted analysis outputs, preserved unchanged |
| `reports/m9_artifacts/`, `notebooks/final_results.ipynb` | Final analysis outputs and executed notebook |
| `role-evals generate --dry-run` | Plan generation without inference |
| `role-evals sanity --dry-run` | Plan evaluator sanity checks without inference |
| `role-evals costs` | Read the shared ledger offline |
| `role-evals benchmark-report --generation-run-id m7-benchmark-generation-v1 --run-id m7-benchmark-evaluation-v1` | Reconstruct completed benchmark execution evidence |
| `role-evals --help` | Full command help |

## Inference and costs

The completed experiment needs no further inference. Live commands require separate owner authorization, a stable run ID and `--allow-paid`. Credentials belong only in `OPENROUTER_API_KEY`; never display or record their values. Account and monetary-limit changes belong to the owner. The recorded bridge uses durable reservations and exclusive dispatch markers. Never replay dispatched requests or reset the ledger baseline. SDK retries are disabled and application attempts are bounded.

M7 cost was **$9.09235078896**, including a **$0.016593** billed timeout. Cumulative project cost is **$10.66994483792**. The independently saved nine-decimal-per-charge key view is **$10.669944622**. M8 and M9 make no paid calls. Frozen settings retain their original allowances, with separate historical M7 authorization. Unused authorization does not authorize future calls.

## Troubleshooting and limitations

- Missing inventory or hash mismatch means the raw snapshot is incomplete or changed. Restore a verified copy. Do not edit the inventory to suppress the check.
- Missing packages in offline mode require installing the locked dependencies from an available cache or index first.
- The dataset validator retains one reviewed similarity flag. No dataset contract errors are expected.
- Latency includes transport and operator orchestration. Completion tokens may include reasoning and use different tokenizers.
- Tasks are curated, model and judge panels are fixed, and each condition has one generation. Judge agreement and sanity checks do not establish human validity. Subgroups are descriptive.
- No package or dataset license has been assigned. Provenance is documented in [datasets/README.md](datasets/README.md). Dependency licenses remain with their respective packages.

## Build and verify the package

```sh
UV_CACHE_DIR=.cache/uv uv lock --check --offline
UV_CACHE_DIR=.cache/uv uv build --wheel --offline --no-index --find-links .cache/wheels --out-dir dist/m9
```

The local wheelhouse is environment-specific and ignored. Exact [package versions](reports/dependency_versions.md) and `uv.lock` document dependencies. Offline tests and installed-wheel reproduction satisfy the M9 verification criteria. A completely fresh dependency installation is optional and was not verified; see the finalization report for details.
