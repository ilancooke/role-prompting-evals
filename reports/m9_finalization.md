# M9 project finalization

The owner approved repurposing M9 to finalize the package on 2026-12-16. Implementation and offline verification are delivered. A completely fresh locked dependency installation remains unverified because required analysis package downloads are absent from the offline cache and DNS is unavailable. The owner subsequently removed that requirement and selected documented packages and versions as sufficient. M9 is complete pending owner acceptance under the revised criteria.

## Delivered work

- The roadmap, current repository guidance and README now describe finalization. Historical authorization records and frozen evidence are preserved.
- `reports/findings.md` consolidates the methods, findings, uncertainty, reliability, cost, limitations and explicitly exploratory diagnostics.
- Frozen analysis now requires an inventory by default. The CLI has no inventory bypass. Synthetic tests explicitly opt out of the inventory requirement while retaining all other cohort checks.
- The live benchmark wrapper compares the source dataset digest, full generation configuration and reconstructed generation schedule to the approved profile before building judging requests. Tests reject each mismatch before scheduling or dispatch.
- Journal loading splits on the JSONL newline delimiter, allowing U+2028, U+2029 and U+0085 within generated text. Regression tests verify loading and zero-call resume for each character.
- Artifact manifests include an explicit list of generated files. Unrelated files in the output directory remain outside the inventory.
- `notebooks/final_results.ipynb` derives numerical narrative from its computed report and handles an undefined test. A regression test changes the input statistics and verifies the narrative follows them. The runner defaults now select the final notebook and M9 outputs.

Accepted M8 outputs and notebook are retained unchanged. Final code produces separate M9 artifacts whose scientific fields match M8. Provenance records the changed analysis source hashes.

## Verification

See [machine-readable validation](m9_validation.json) and [test log](m9_tests.log) for final counts and hashes. Full tests use offline mocked providers and temporary synthetic ledgers. Dataset validation passes with zero errors and the same reviewed similarity flag. The lock check and offline wheel build pass. Pre-existing dependencies, data, roles, judge prompt, experimental settings, authoritative ledger and frozen source evidence remain unchanged.

The installed wheel reproduces the actual completed M7 report and all 14 final analysis artifact hashes from relocated saved inputs. The final notebook executes eight code cells without errors in both repository and relocated environments. The relocated interpreter blocks original project reads, network access, API clients and DeepEval imports. No credentials are loaded. Verification files are under `/tmp/role-m9-packaged-validation`.

The relocation check creates a separate venv, copies locally installed locked third-party distributions and installs the project from its actual new wheel with `uv pip install --no-deps --offline`. This establishes wheel installation and isolated reproduction. A separate clean `uv sync --locked --offline --group analysis` failed because pandas 3.1.2 was missing from the cache. A read-only curl check also failed DNS resolution. A fresh installation of original locked dependency artifacts was not verified. The owner removed this completion requirement; dependency versions and hashes remain unchanged.

## Integrity, provenance and hygiene

All 4,872 frozen file hashes verify against the accepted inventory. All 14 protected input hashes matched at initial M9 validation. The working `reports/experimental_protocol.md` has since been edited; the other 13 protected input hashes still match, and the original protocol remains unchanged in the frozen snapshot. Accepted M8 artifacts and the original notebook remain unchanged. The 14 new artifact hashes match the installed-wheel CLI and notebook reproductions.

A credential-pattern scan of source, scripts, tests, reports, notebooks, datasets, configurations and frozen evidence found no matches for OpenRouter credential-shaped strings or private-key headers. This bounded pattern scan does not prove absence of every possible secret. The ignored `.env` was not read. The installed wheel contains only package files and distribution metadata.

Datasets are original synthetic work authored with Codex assistance. Existing provenance remains in [datasets/README.md](../datasets/README.md). No project or dataset license has been assigned. [Dependency license metadata](m9_dependency_licenses.json) records installed distribution declarations and license-file names for inspection, without changing their terms. No external distribution artifacts or account changes are included in this milestone.

## Remaining work and handoff

The owner removed the completely fresh installation requirement. [Package versions](dependency_versions.md) lists the exact locked packages and Python runtime, with the original lockfile retaining dependency artifact hashes. Passing offline tests and installed-wheel reproduction satisfy the revised verification criteria. A completely fresh dependency installation remains unverified and optional. No implementation or verification blockers remain under the revised scope. Owner acceptance of M9 must remain explicit.

M9 inference spending is $0. Cumulative project spending remains $10.66994483792 and the saved account precision view remains $10.669944622. There were no account reads or changes, commits or pushes.
