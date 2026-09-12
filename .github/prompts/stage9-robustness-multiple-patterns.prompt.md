# Stage 9 — Robustness + Multiple Flaky Patterns

## Objective

Implement Stage 9 of:

**PDG-Based Automated Attribution of Test Flakiness to Source-Code Changes**

Stages 1–8 are already implemented and tested.

The current system can:

1. Compare Commit A and Commit B.
2. Repeatedly execute a target test.
3. Detect stable/flaky/failed behavior.
4. Parse Python source code.
5. Construct Program Dependence Graphs (PDGs).
6. Difference PDGs between commits.
7. Detect nondeterminism signals.
8. Attribute flakiness to specific source-code changes.
9. Generate JSON/HTML attribution reports.

Stage 9 must improve the **robustness and generality** of the system by testing and supporting multiple different flaky-test patterns.

---

# Core Goal

The system must not depend on the current artificial concurrency example.

It should be able to analyze different types of nondeterministic behavior and produce meaningful attribution results.

The architecture should remain:

Git Commit A/B
↓
Repeated Test Execution
↓
Flakiness Detection
↓
Source Parsing
↓
PDG Construction
↓
PDG Differencing
↓
Nondeterminism Analysis
↓
Attribution
↓
Report Generation

Stage 9 adds:

**Multiple Flaky Patterns + Robustness Testing**

---

# Important Constraints

## 1. Preserve Stages 1–8

Do NOT rewrite the existing pipeline.

Do NOT remove or weaken existing functionality.

Do NOT change the existing attribution algorithm merely to make a new fixture produce a desired ranking.

Existing tests must continue to pass.

---

# 2. No Machine Learning

Do NOT introduce:

* ML models
* embeddings
* LLM APIs
* OpenAI APIs
* cloud inference
* paid services
* external AI services

The system must remain completely local and deterministic.

---

# 3. Do Not Hard-Code Expected Rankings

Do NOT write logic such as:

if pattern == "timing":
rank_sleep_first()

or:

if source_text == "time.sleep(0)":
score = 1.0

The attribution engine must remain evidence-based.

Test fixtures may have expected qualitative behavior, but the implementation must not contain special cases for those fixtures.

---

# Flaky Patterns To Support

Extend the analysis to cover multiple common sources of nondeterminism.

The existing categories are:

* concurrency
* synchronization
* shared_mutable_state
* timing_dependency
* randomness
* ordering_dependency

Stage 9 should validate these categories using controlled examples.

---

# Pattern 1 — Concurrency / Shared Mutable State

The existing sample already demonstrates this pattern.

Keep it as a regression fixture.

Example characteristics:

* multiple threads
* shared mutable list/state
* concurrent mutation
* scheduling-dependent result

Expected behavior:

The system should identify relevant concurrency/shared-state changes as suspicious.

Do not require one exact line to always rank first.

---

# Pattern 2 — Timing Dependency

Create a separate controlled fixture demonstrating timing-based flakiness.

Example concept:

Commit A:

```python
def test_timing():
    assert True
```

Commit B introduces behavior where the test outcome depends on elapsed time or a scheduling-sensitive timing operation.

Possible mechanisms include:

* time-based condition
* short sleep
* elapsed-time threshold
* monotonic clock

The fixture must actually demonstrate a stable → flaky transition when repeatedly executed.

The implementation should detect:

`timing_dependency`

and attribute the relevant changed source code.

Avoid making the test depend on extremely small timing windows that make CI/testing unreliable.

Prefer a deterministic mechanism that simulates timing nondeterminism while still exercising the analyzer.

---

# Pattern 3 — Randomness

Create a controlled fixture where Commit B introduces nondeterministic behavior involving randomness.

For example:

```python
random.choice(...)
```

or another standard-library random operation.

The test should transition:

STABLE → FLAKY

under repeated execution.

The system should identify:

`randomness`

as a nondeterminism category.

The suspicious source location should correspond to the introduced random behavior.

Do NOT simply mark every call to `random` as a guaranteed root cause.

Use the existing evidence/scoring architecture.

---

# Pattern 4 — Ordering Dependency

Create a fixture where behavior depends on iteration or execution order.

Possible examples:

* unordered collection converted into an order-sensitive assertion
* multiple concurrent operations
* order-sensitive processing

The fixture should contain an actual stable → flaky transition.

The system should detect:

`ordering_dependency`

where appropriate.

Avoid relying on Python implementation details that are actually deterministic in the test environment.

Prefer a controlled nondeterministic ordering mechanism.

---

# Pattern 5 — Synchronization

Create a controlled example involving synchronization behavior.

Possible mechanisms:

* `threading.Barrier`
* `threading.Event`
* lock acquisition order
* thread coordination

The goal is to ensure synchronization-related constructs are correctly detected without incorrectly classifying every synchronization operation as a root cause.

Validate that:

`synchronization`

is produced only when appropriate evidence exists.

---

# Pattern 6 — Multiple Signals In One Test

Create at least one fixture where multiple nondeterminism mechanisms interact.

For example:

concurrency
+
shared mutable state
+
timing

The purpose is to verify that the system can combine evidence from multiple categories.

The final attribution report should preserve the multiple relevant categories.

Do not collapse everything into one generic "nondeterministic" label.

---

# Controlled Test Fixtures

Create a dedicated directory for Stage 9 fixtures, for example:

```text
examples/
└── robustness/
    ├── concurrency_repo/
    ├── timing_repo/
    ├── randomness_repo/
    ├── ordering_repo/
    ├── synchronization_repo/
    └── combined_repo/
```

Follow the existing repository organization if it is different.

Each fixture should contain at least:

Commit A
Commit B

where Commit A represents the stable implementation and Commit B introduces the nondeterministic behavior.

Keep the fixtures:

* small
* understandable
* deterministic enough to test reliably
* locally executable
* free of external dependencies

---

# Fixture Requirements

Each fixture should have:

1. A stable Commit A.
2. A flaky Commit B.
3. A target test.
4. A reproducible transition.
5. A clear source-code change responsible for the nondeterministic behavior.
6. Enough PDG structure for the analyzer to produce evidence.

Do not make every fixture structurally identical.

The purpose is to test generalization.

---

# Avoid False Positives

Stage 9 must also test negative cases.

Create at least one test where a suspicious-looking construct does NOT actually cause flakiness.

Examples:

* harmless `time.sleep()` outside the tested decision path
* thread creation with deterministic synchronization
* random value generated but not used in the assertion
* ordering operation where order is explicitly normalized

The analyzer should avoid automatically treating these constructs as high-confidence root causes.

The goal is:

**signal detection ≠ automatic root-cause confirmation**

Attribution should depend on the relationship between:

* changed source
* PDG evidence
* nondeterminism evidence
* test behavior

---

# Robustness Cases

Test the pipeline against:

## Case 1 — No changed source

If Commit A and Commit B are identical:

Do not generate a false culprit.

---

## Case 2 — Changed source but no flaky transition

If:

STABLE → STABLE

the system should not report a root cause.

---

## Case 3 — Flaky → Stable

The system should correctly represent:

FLAKY → STABLE

and must not claim that Commit B introduced the flakiness.

---

## Case 4 — Failed → Failed

Do not classify persistent failure as flakiness.

---

## Case 5 — Empty nondeterminism evidence

Attribution should fail gracefully rather than crashing.

---

## Case 6 — Empty PDG evidence

The report should remain valid.

Confidence should not be artificially HIGH.

---

## Case 7 — Multiple suspicious changes

The system should return a ranked list rather than arbitrarily selecting a single candidate.

---

## Case 8 — Multiple files

Test a Commit B that modifies more than one source file.

Verify that attribution remains associated with the correct file.

---

## Case 9 — Added file

Test a Commit B that introduces a new source/test file.

Verify PDG and attribution handling.

---

## Case 10 — Removed/renamed file

If supported by the current Git/PDG implementation, test file removal or rename behavior.

Do not destabilize the system merely to support unusual Git cases.

---

# Attribution Quality Checks

For each fixture evaluate:

### 1. Detection

Was the transition correctly identified?

Example:

STABLE → FLAKY

### 2. Category

Was the relevant nondeterminism category detected?

Example:

randomness

### 3. Localization

Does the top-ranked candidate belong to the Commit B changes?

### 4. Evidence

Does the candidate have PDG and/or nondeterminism evidence?

### 5. Explainability

Does the report explain why the candidate was selected?

### 6. False-positive behavior

Does unrelated suspicious-looking code avoid unjustified HIGH confidence?

---

# Do Not Change Existing Score Semantics Without Evidence

The Stage 7 attribution score is already implemented.

Do not redesign its formula simply because different patterns have different scores.

If a genuine limitation is discovered, document it first and make the smallest principled improvement necessary.

Any score modification must:

* be explainable
* remain normalized
* remain deterministic
* preserve previous behavior where possible
* include regression tests

Do not optimize specifically for the fixture outputs.

---

# Nondeterminism Detection Improvements

Only improve nondeterminism detection if Stage 9 fixtures reveal a real missing case.

Potential improvements may include:

* recognizing additional standard-library APIs
* reducing false positives
* improving evidence association
* improving source-line mapping
* avoiding duplicate signals

Any new rule must be general.

Do not add fixture-specific conditions.

---

# Test Organization

Add Stage 9 tests using the existing test architecture.

Recommended structure:

```text
tests/
├── ...
├── test_stage9_robustness.py
└── fixtures/
    └── ...
```

Use the project's existing conventions where applicable.

Test:

* each nondeterminism pattern
* stable/flaky classification
* attribution
* report generation
* negative cases
* multiple files
* empty evidence
* deterministic output

---

# Test Reliability

Do not create tests that randomly fail because of the same nondeterminism being studied.

For example, the test suite itself should not depend on:

"run 100 times and hope that it becomes flaky."

Instead, create controlled fixtures where repeated execution reliably produces the intended classification.

If a fixture genuinely requires repeated execution, use enough iterations to establish the intended behavior while keeping the test suite reasonably fast.

Avoid excessive sleep durations.

---

# CLI Compatibility

All existing commands must continue working:

```powershell
python -m src.main flakiness ...
```

```powershell
python -m src.main pdg-diff ...
```

```powershell
python -m src.main nondeterminism ...
```

```powershell
python -m src.main attribute ...
```

```powershell
python -m src.main report ...
```

Do not break their existing arguments or output structure.

---

# Regression Test

Run:

```powershell
pytest -q
```

All previous Stage 1–8 tests must continue passing.

Then run the Stage 9 fixtures individually.

Finally run the complete suite again.

Record:

* total tests
* passed
* failed
* skipped
* execution time if available

---

# Stage 9 Evaluation Matrix

Create a simple internal/test evaluation table similar to:

| Pattern         | Stable→Flaky | Category Detected | Attribution | Report |
| --------------- | ------------ | ----------------- | ----------- | ------ |
| Concurrency     | YES          | YES               | YES         | YES    |
| Timing          | YES          | YES               | YES         | YES    |
| Randomness      | YES          | YES               | YES         | YES    |
| Ordering        | YES          | YES               | YES         | YES    |
| Synchronization | YES          | YES               | YES         | YES    |
| Combined        | YES          | YES               | YES         | YES    |

The exact result must come from actual execution.

Do not fabricate results.

---

# Documentation

Add a short Stage 9 section to the README describing:

* supported nondeterminism patterns
* fixture purpose
* limitations
* how to run the robustness tests

Do not write the final patent documentation yet.

Do not make claims such as:

"works for all flaky tests."

Use qualified language such as:

"validated on controlled examples covering several nondeterminism patterns."

---

# Research Integrity

The purpose of Stage 9 is validation, not proving universal correctness.

Clearly distinguish:

**Detected signal**

from

**Attributed source change**

and from

**Confirmed root cause**

The system should report attribution based on evidence.

It must not claim certainty where only static/dynamic correlation exists.

---

# Performance

Do not perform a full performance optimization in Stage 9.

However:

* avoid unnecessary repeated parsing
* avoid repeated repository cloning
* reuse existing analysis where practical
* keep fixtures small

Detailed performance evaluation belongs to Stage 11.

---

# Final Verification

After implementation:

## Step 1

Run:

```powershell
pytest -q
```

## Step 2

Run each Stage 9 robustness fixture.

## Step 3

Inspect the attribution JSON for each pattern.

## Step 4

Inspect at least one generated HTML report.

## Step 5

Verify that the original concurrency fixture still behaves correctly.

## Step 6

Verify negative cases.

## Step 7

Verify that Stage 8 report generation still works.

## Step 8

Check that no paid/external/ML/LLM dependency was added.

---

# Success Criteria

Stage 9 is complete when:

* Existing Stage 1–8 tests still pass.
* Multiple controlled flaky patterns are tested.
* Concurrency is covered.
* Timing dependency is covered.
* Randomness is covered.
* Ordering dependency is covered.
* Synchronization is covered.
* At least one combined nondeterminism case is covered.
* Negative/false-positive cases are tested.
* Multiple files are tested.
* Attribution remains source-specific.
* Reports remain explainable.
* No fixture-specific hard-coded attribution rules exist.
* No ML/LLM/cloud dependency is introduced.
* The implementation remains local and free to run.
* README documentation is updated.
* Actual test results are recorded.

---

# Important Final Instruction

Do NOT proceed to Stage 10.

Do not perform real-repository validation yet.

Do not perform performance/accuracy benchmarking yet.

Do not write patent claims yet.

Implement Stage 9 only, run the complete test suite, validate the robustness fixtures, and report the actual results.
