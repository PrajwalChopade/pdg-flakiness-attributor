# Stage 6 — Nondeterminism-Aware Analysis and Scoring

We are implementing Stage 6 of the project:

**"PDG-Based Automated Attribution of Test Flakiness to Source-Code Changes"**

The project goal is to identify which specific source-code change is likely responsible for a stable-to-flaky test transition.

Stages 1–5 are already implemented and tested.

Stage 5 performs PDG differencing between Commit A and Commit B.

## IMPORTANT SCOPE

Implement ONLY Stage 6.

Stage 6 must analyze the PDG differences and source-code information to detect and score indicators of nondeterministic behavior.

Do NOT implement final culprit attribution yet.

Do NOT implement Git diff-hunk ranking yet.

Do NOT implement ML or LLM-based analysis.

Do NOT redesign previous stages.

Do NOT remove or break existing functionality.

Keep the implementation deterministic, explainable, local, and testable.

---

# Stage 6 Objective

Given the PDG difference between Commit A and Commit B, identify newly introduced or changed program constructs that can contribute to nondeterministic execution.

The analyzer should produce:

1. Detected nondeterminism signals
2. Location/source information for each signal
3. Signal category
4. Evidence explaining why it was detected
5. A numerical nondeterminism score
6. An overall nondeterminism assessment for Commit B

The output must be explainable.

Do not simply output a number without explaining which program constructs contributed to that number.

---

# Nondeterminism Categories

Initially support these categories.

## 1. Concurrency

Detect constructs associated with concurrent execution, including when represented in source text or PDG nodes:

* threading.Thread
* concurrent.futures
* ThreadPoolExecutor
* ProcessPoolExecutor
* multiprocessing
* asyncio
* async functions
* await
* task creation
* thread start/join

Example:

```python
threading.Thread(target=worker)
```

should generate a concurrency signal.

---

## 2. Synchronization

Detect synchronization mechanisms such as:

* threading.Lock
* RLock
* Semaphore
* Event
* Condition
* Barrier
* acquire()
* release()
* wait()
* notify()

Example:

```python
threading.Barrier(2)
```

should generate a synchronization signal.

---

## 3. Shared Mutable State

Detect situations where multiple execution paths or workers access potentially shared mutable state.

Examples include:

```python
winner.append("first")
```

```python
shared_value += 1
```

```python
results.append(value)
```

Focus especially on shared variables used inside concurrent worker functions.

The analyzer should use available PDG data-flow relationships where possible.

Do not attempt to build a perfect alias analysis.

Use conservative, explainable heuristics.

---

## 4. Timing Dependency

Detect timing-related constructs such as:

* time.sleep()
* time.time()
* time.monotonic()
* time.monotonic_ns()
* datetime.now()
* datetime.utcnow()
* timeout-dependent branches
* polling based on elapsed time

Example:

```python
time.monotonic_ns() % 2
```

should produce a timing/nondeterminism signal.

---

## 5. Randomness

Detect:

* random.random()
* random.randint()
* random.choice()
* random.randrange()
* numpy.random
* secrets/randomized selection where identifiable

Random behavior should be treated as a potential nondeterminism source.

---

## 6. Ordering / Scheduling Dependency

Detect code patterns suggesting that correctness depends on execution order.

Examples:

* multiple threads writing to the same variable/container
* checking shared state after concurrent execution
* assumptions about which worker executes first
* synchronization followed by order-sensitive state inspection
* first/last winner patterns
* iteration over inherently unordered collections when relevant

Use PDG control/data relationships where possible.

Do not claim that every unordered collection is flaky.

Only produce a signal when there is reasonable evidence of order sensitivity.

---

# Detection Approach

Use a combination of:

1. PDG diff information from Stage 5
2. Node type
3. Source text
4. Existing node metadata
5. Data-flow relationships
6. Control-flow relationships
7. Function/scope information when available

Prioritize changes introduced in Commit B.

A construct that already existed unchanged in Commit A should not automatically be treated as a newly introduced nondeterminism source.

For every detected signal, preserve:

* file path
* start line
* end line
* start column when available
* end column when available
* source text
* node type
* signal category
* evidence/reason
* whether the signal is newly introduced or associated with a changed PDG element

---

# Scoring

Implement an explainable weighted scoring system.

Do NOT use machine learning.

Use explicit weights/constants.

The exact values can be chosen reasonably, but they must be documented in code and tests.

Example conceptual weighting:

* concurrency: high
* shared mutable state: high
* synchronization: medium/high
* timing dependency: high
* randomness: high
* ordering dependency: high

The score should be normalized to a predictable range such as:

```text
0.0 to 1.0
```

Avoid allowing dozens of related PDG nodes to artificially inflate the score simply because one source statement generates many AST/PDG nodes.

For example:

```python
threading.Thread(target=worker)
```

may generate several PDG nodes and edges.

It should still represent essentially one concurrency construct rather than receiving an independent full score for every AST node.

Where practical, group related evidence belonging to the same source construct.

---

# Evidence Model

Create a clear internal representation for a nondeterminism signal.

For example, conceptually:

```text
Signal
    category
    score
    file_path
    start_line
    end_line
    source_text
    node_type
    evidence
    introduced
```

Adapt this to the project's existing architecture instead of blindly creating duplicate structures.

---

# Overall Assessment

Produce an overall assessment based on detected signals.

For example:

```text
LOW
MEDIUM
HIGH
```

or an equivalent deterministic classification.

The exact thresholds should be documented.

The output should contain both:

```text
overall_score
overall_assessment
```

and the individual signals contributing to them.

---

# CLI

Add a new CLI command:

```powershell
python -m src.main nondeterminism `
  --repo ./examples/sample_repo `
  --commit-a 6de595a `
  --commit-b ebfe583
```

Also support:

```powershell
--json
```

Example:

```powershell
python -m src.main nondeterminism `
  --repo ./examples/sample_repo `
  --commit-a 6de595a `
  --commit-b ebfe583 `
  --json
```

The command should internally use the existing Commit A/B PDG analysis rather than duplicating Stage 5 logic.

---

# Expected Sample Behavior

The existing sample repository intentionally contains concurrency/timing-related flaky behavior.

The Stage 6 analyzer should be able to identify evidence associated with constructs such as:

```python
threading.Barrier(2)
```

```python
threading.Thread(target=first_worker)
```

```python
threading.Thread(target=second_worker)
```

```python
winner.append(...)
```

```python
time.sleep(0)
```

```python
time.monotonic_ns()
```

and:

```python
winner == expected
```

For example, the output could conceptually contain:

```text
Nondeterminism Analysis

Overall score: 0.xx
Assessment: HIGH

Signals:

[HIGH] Concurrency
File: test_calculator.py
Lines: 21-22
Evidence: multiple threading.Thread constructs introduced

[HIGH] Shared Mutable State
File: test_calculator.py
Evidence: concurrent workers modify winner

[HIGH] Timing Dependency
File: test_calculator.py
Line: 27
Evidence: time.monotonic_ns() influences expected result

[MEDIUM/HIGH] Synchronization
File: test_calculator.py
Line: 7
Evidence: threading.Barrier(2)

[HIGH] Ordering Dependency
File: test_calculator.py
Evidence: concurrent winner state is compared against an order-dependent expectation
```

The exact score is determined by the implemented scoring system.

Do NOT hard-code these expected results merely to satisfy the sample test.

---

# Important PDG Requirement

Use the Stage 5 PDG difference as evidence.

Do not simply scan the entire Commit B source and label every occurrence.

The goal is to identify nondeterminism associated with newly introduced or changed program structure.

For example:

```text
PDG(A)
   ↓
PDG(B)
   ↓
new/changed nodes and edges
   ↓
nondeterminism signal detection
   ↓
weighted scoring
```

This connection is important for the eventual invention.

---

# Testing Requirements

Add comprehensive Stage 6 tests.

Keep ALL existing tests from Stages 1–5 passing.

Tests should include at least:

1. Detect threading.Thread as concurrency
2. Detect Barrier as synchronization
3. Detect Lock/acquire/release
4. Detect time.sleep as timing dependency
5. Detect time.monotonic/time.monotonic_ns
6. Detect random usage
7. Detect shared mutable state in concurrent code
8. Detect ordering-sensitive shared state where reasonable
9. Ignore unrelated deterministic code
10. Do not flag unchanged nondeterministic constructs as newly introduced when they existed in Commit A
11. Score normalization remains within 0.0–1.0
12. Multiple PDG nodes from one construct do not excessively inflate the score
13. Output contains source locations
14. Output contains evidence/reason
15. JSON output works
16. CLI integration works
17. Existing Stage 1–5 tests still pass
18. Sample repository produces concurrency/timing/shared-state signals

Use small isolated test examples wherever possible.

---

# Regression Safety

Before changing anything:

Inspect the existing project architecture.

Find:

* Stage 5 PDG differencing implementation
* existing PDG node/edge classes
* CLI structure
* serialization utilities
* existing test conventions

Reuse them.

Do not duplicate functionality unnecessarily.

---

# Files

Keep the implementation organized.

Prefer something like:

```text
src/
    nondeterminism.py
```

or another location consistent with the existing architecture.

Add Stage 6 tests under the existing test structure.

Do not create unnecessary files.

---

# Explicitly Out of Scope

Do NOT implement:

* culprit ranking
* Git diff-hunk attribution
* source-line culprit ranking
* final fault localization
* machine learning
* embeddings
* LLM APIs
* statistical flakiness prediction
* mutation testing
* dynamic instrumentation
* distributed tracing
* external/cloud services

Those belong to later stages or are outside the project.

---

# Quality Requirements

Code must be:

* simple
* readable
* deterministic
* locally executable
* explainable
* modular
* testable

Avoid overengineering.

Do not fabricate research results or claim patent novelty.

---

# Execution

After implementation run:

```powershell
python -m pytest -q
```

Then run:

```powershell
python -m src.main nondeterminism `
  --repo ./examples/sample_repo `
  --commit-a 6de595a `
  --commit-b ebfe583 `
  --json
```

If tests fail, fix the implementation rather than weakening or deleting tests.

At the end, report:

1. Files changed
2. Nondeterminism categories implemented
3. Scoring formula
4. Tests added
5. Total tests passed
6. Sample repository nondeterminism score
7. Detected signals
8. Any limitations

Do not proceed to Stage 7 automatically.
