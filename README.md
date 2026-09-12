## Stage 1: Git analysis

Install dependencies:

```text
python -m pip install -r requirements.txt
```

Run the tests:

```text
python -m pytest
```

Analyze two commits in a local repository:

```text
python -m src.main diff --repo ./examples/sample_repo --commit-a <commit-a> --commit-b <commit-b>
```

Add `--json` for machine-readable hunk output. Stage 1 only handles repository loading, commit validation, changed files, unified diffs, diff hunks, and source-line mapping; PDG and flakiness analysis are intentionally not included.

## Stage 2: flakiness analysis

Analyze a pytest target repeatedly at two commits:

```text
python -m src.main flakiness --repo ./examples/sample_repo --commit-a 6de595a --commit-b ebfe583 --test test_calculator.py::test_calculate --runs 20 --timeout 10
```

Add `--json` for individual execution results and structured commit summaries. The sample Commit A is stable; Commit B introduces a local thread-order and timing race for demonstration purposes. The analyzer refuses dirty repositories, validates the pytest target, applies a per-run timeout, and restores the original branch or detached HEAD after analysis.

## Stage 3: Python source parsing

Parse a Python file into a Tree-sitter-backed, JSON-serializable intermediate representation:

```text
python -m src.main parse --file ./examples/sample_repo/calculator.py
python -m src.main parse --file ./examples/sample_repo/test_calculator.py --json
```

Elements use 1-based line numbers and zero-based columns. Stage 3 does not construct PDG nodes or edges, perform nondeterminism analysis, or attribute culprit changes.

## Stage 4: program dependence graph

Build a deterministic NetworkX PDG from a Python file:

```text
python -m src.main pdg --file ./examples/sample_repo/calculator.py
python -m src.main pdg --file ./examples/sample_repo/calculator.py --json
```

The graph contains parser elements and conservative `data`, `control`, and same-file `call` edges. It does not perform PDG differencing, nondeterminism scoring, or attribution.

## Stage 5: PDG differencing

Compare the Python-file PDGs at two commits:

```text
python -m src.main pdg-diff --repo ./examples/sample_repo --commit-a 6de595a --commit-b ebfe583
python -m src.main pdg-diff --repo ./examples/sample_repo --commit-a 6de595a --commit-b ebfe583 --json
```

The result reports added, removed, and modified nodes and dependency edges while preserving endpoint source metadata. The differencer matches nodes by file, type, semantic metadata, normalized source text, and deterministic source position; it does not perform nondeterminism analysis or culprit attribution.

## Stage 6: nondeterminism analysis

Analyze changed Commit B constructs for explainable nondeterminism indicators:

```text
python -m src.main nondeterminism --repo ./examples/sample_repo --commit-a 6de595a --commit-b ebfe583
python -m src.main nondeterminism --repo ./examples/sample_repo --commit-a 6de595a --commit-b ebfe583 --json
```

Signals are limited to changed PDG elements and are grouped by source construct. Stage 6 reports concurrency, synchronization, shared mutable state, timing, randomness, and ordering indicators; it does not rank culprit hunks.

The overall score is the sum of the highest signal weight in each detected category divided by the sum of all category weights. Scores below `0.34` are `LOW`, scores from `0.34` through `0.66` are `MEDIUM`, and scores of `0.67` or higher are `HIGH`.

## Stage 7: flakiness attribution

Rank changed source regions using Git diff hunks, changed PDG evidence, and Stage 6 signals:

```text
python -m src.main attribute --repo ./examples/sample_repo --commit-a 6de595a --commit-b ebfe583 --top-k 10
python -m src.main attribute --repo ./examples/sample_repo --commit-a 6de595a --commit-b ebfe583 --json
```

Attribution scores are explainable, normalized, and intended to identify suspicious changes rather than prove causality. Stage 7 does not use machine learning or external services.

## Stage 8: attribution reports

Generate a deterministic developer-facing JSON and standalone HTML report:

```text
python -m src.main report --repo ./examples/sample_repo --commit-a 6de595a --commit-b ebfe583 --test test_calculator.py::test_calculate --runs 20 --timeout 10 --format both
```

Reports are written to `reports/flakiness-attribution.json` and `reports/flakiness-attribution.html` by default. Use `--format json`, `--format html`, or `--output` to select the output. Stage 8 only renders existing Stage 2 and Stage 7 evidence; it does not alter attribution scoring.

## Stage 9: robustness validation

The Stage 9 suite validates the existing local pipeline against controlled temporary Git repositories covering concurrency, synchronization, timing, randomness, shared mutable state, ordering, combined signals, stable-to-flaky execution, negative stable behavior, multiple files, and added files:

```text
python -m pytest -q tests/test_stage9_robustness.py
```

These are robustness examples rather than universal flaky-test coverage or confirmed root-cause results. No new nondeterminism categories or external services are introduced.

Stage 8 reports distinguish static suspicion from causal attribution. `STABLE_TO_FLAKY` is reported as `SUPPORTED`; other observed transitions remain `NOT_ESTABLISHED` even when a static candidate has a high score.

PDG evidence is retained in detail for explanation but contributes once per source construct. Distinct nondeterminism categories use bounded diminishing returns for signal strength, preventing repeated low-level records from saturating the score.

## Stage 10: real-world validation

Clone or otherwise prepare a repository manually, choose two historical commits and a pytest target, then run the local validation command:

```text
python -m src.main validate-real --repo PATH --commit-a COMMIT_A --commit-b COMMIT_B --test tests/test_example.py::test_case --runs 20 --timeout 30 --json
```

The command never downloads repositories. It records execution statuses, the observed transition, nondeterminism summary, top attributed changes, causal-attribution status, and generated report paths under `validation/results` by default. `STABLE_TO_FLAKY` supports the causal-attribution status; static suspicion alone does not prove a root cause. Use `python scripts/run_validation.py --manifest validation/cases.json` for manifest-driven runs.
