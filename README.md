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
