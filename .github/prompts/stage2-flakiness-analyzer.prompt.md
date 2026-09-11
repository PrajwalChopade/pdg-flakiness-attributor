---

agent: 'agent'
description: 'Implement Stage 2: Test Execution and Flakiness Analysis'
-----------------------------------------------------------------------

# Stage 2 — Test Execution & Flakiness Analyzer

Implement ONLY Stage 2 of the project:

**PDG-Based Automated Attribution of Test Flakiness to Source-Code Changes**

Stage 1 is already implemented and tested successfully. It provides Git repository analysis, commit comparison, changed-file detection, diff extraction, diff-hunk extraction, and source-line mapping.

**Do not break or rewrite Stage 1.**

---

## 1. Objective

Build a local **Test Execution & Flakiness Analyzer** that determines whether a target pytest test is:

* STABLE
* FLAKY
* FAILED

at a particular Git commit.

The primary workflow is:

```text
Commit A
   ↓
Run target test repeatedly
   ↓
Analyze results
   ↓
STABLE
```

and:

```text
Commit B
   ↓
Run the same target test repeatedly
   ↓
Analyze results
   ↓
FLAKY
```

The intended scenario for the overall invention is:

```text
Commit A → Stable Test
Commit B → Flaky Test
```

This stable-to-flaky transition will later be used by the PDG analysis stages.

---

# 2. Command-Line Interface

Extend the existing CLI without breaking Stage 1.

Add a command similar to:

```powershell
python -m src.main flakiness `
    --repo ./examples/sample_repo `
    --commit-a <commit-a> `
    --commit-b <commit-b> `
    --test test_calculator.py::test_calculate `
    --runs 20
```

The command should:

1. Validate the repository.
2. Validate Commit A.
3. Validate Commit B.
4. Validate the target test.
5. Analyze Commit A.
6. Analyze Commit B.
7. Compare their results.
8. Produce a structured result.

Also support JSON output:

```powershell
python -m src.main flakiness `
    --repo ./examples/sample_repo `
    --commit-a <commit-a> `
    --commit-b <commit-b> `
    --test test_calculator.py::test_calculate `
    --runs 20 `
    --json
```

Do not hard-code commit hashes.

---

# 3. Test Execution

Use `pytest` through a subprocess.

Do NOT import pytest internals.

For each test execution, record:

* run number
* PASS or FAIL
* process exit code
* execution duration
* optionally captured failure output

Example:

```json
{
  "run": 1,
  "status": "PASS",
  "exit_code": 0,
  "duration_seconds": 0.42
}
```

For a failure:

```json
{
  "run": 2,
  "status": "FAIL",
  "exit_code": 1,
  "duration_seconds": 0.39
}
```

Use a timeout for individual test executions so a hanging test cannot block the analyzer indefinitely.

Make the timeout configurable.

---

# 4. Flakiness Classification

Separate test execution from classification.

Implement a dedicated classification function.

Use this initial prototype rule:

### STABLE

All executions pass.

```text
PASS + PASS + PASS + PASS
```

### FLAKY

Both PASS and FAIL occur across repeated executions.

```text
PASS + FAIL + PASS + PASS + FAIL
```

### FAILED

All executions fail.

```text
FAIL + FAIL + FAIL + FAIL
```

The classification logic must be deterministic and independently testable.

Make the classification rule easy to modify later.

---

# 5. Commit Handling

Use GitPython.

For each commit:

```text
Checkout commit
      ↓
Run test repeatedly
      ↓
Collect results
      ↓
Classify
```

The analyzer MUST preserve the user's original repository state.

Before changing the working tree:

* Record the current HEAD.
* Check whether there are uncommitted changes.

If the working tree has uncommitted changes, fail safely with a clear message rather than risking data loss.

After analysis:

* Restore the original HEAD.
* Restore the original repository state.
* Ensure restoration happens even if an exception occurs.

Use safe cleanup/finally logic.

Do not modify or delete user files unnecessarily.

---

# 6. Result Structure

Create clear Python data structures for:

### Individual Test Run

Fields:

* run_number
* status
* exit_code
* duration_seconds
* failure_output if available

### Commit Analysis

Fields:

* commit
* status
* total_runs
* passes
* failures
* failure_rate
* runs

### Comparison Result

Fields:

* commit_a
* commit_a_status
* commit_b
* commit_b_status
* transition

For example:

```json
{
  "commit_a": {
    "commit": "abc123",
    "status": "STABLE",
    "total_runs": 20,
    "passes": 20,
    "failures": 0,
    "failure_rate": 0.0
  },
  "commit_b": {
    "commit": "def456",
    "status": "FLAKY",
    "total_runs": 20,
    "passes": 13,
    "failures": 7,
    "failure_rate": 0.35
  },
  "transition": "STABLE_TO_FLAKY"
}
```

---

# 7. Sample Repository

The existing:

```text
examples/sample_repo
```

was created for Stage 1.

Modify or extend it carefully so it can demonstrate Stage 2.

Create a controlled example with:

```text
Commit A
→ deterministic/stable test

Commit B
→ same test exhibits intermittent behavior
```

The eventual demonstration should ideally involve a technically meaningful source of nondeterminism such as:

* concurrency
* thread scheduling
* shared mutable state
* timing/order dependence

Do NOT simply use:

```python
random.random()
```

to randomly make the test fail.

Do NOT use external APIs, network services, cloud resources, or unreliable environmental conditions.

The flaky behavior should be local and reproducible enough for repeated demonstration.

Document how the example works.

---

# 8. Important Design Requirement for Future PDG Work

Although PDG functionality is NOT part of Stage 2, preserve enough information so later stages can connect:

```text
Flaky Test
      ↓
Commit B
      ↓
PDG(B)
```

The Stage 2 output must therefore clearly identify:

* target test
* Commit A
* Commit B
* Commit A classification
* Commit B classification
* individual execution results

Do not implement PDG functionality yet.

---

# 9. Tests

Add automated tests without removing or weakening existing Stage 1 tests.

Test at minimum:

### Test 1 — PASS detection

A test that passes should be recorded as PASS.

### Test 2 — FAIL detection

A test that fails should be recorded as FAIL.

### Test 3 — Stable classification

```text
PASS PASS PASS PASS
```

must produce:

```text
STABLE
```

### Test 4 — Flaky classification

```text
PASS FAIL PASS FAIL
```

must produce:

```text
FLAKY
```

### Test 5 — Consistent failure

```text
FAIL FAIL FAIL FAIL
```

must produce:

```text
FAILED
```

### Test 6 — Failure rate

Verify:

```text
failure_rate = failures / total_runs
```

### Test 7 — Commit checkout

Verify that the analyzer can analyze a specified commit.

### Test 8 — Repository restoration

Verify that the original HEAD is restored after analysis.

### Test 9 — Invalid commit

Produce a clear error for an invalid commit.

### Test 10 — Invalid test target

Produce a clear error for an invalid pytest target.

### Test 11 — Uncommitted changes

Ensure the analyzer does not proceed unsafely when the repository contains uncommitted changes.

### Test 12 — Stage 1 regression

Run all existing Stage 1 tests and ensure they still pass.

---

# 10. Error Handling

Handle errors clearly.

Examples:

* repository does not exist
* repository is not a Git repository
* commit does not exist
* test target does not exist
* pytest is unavailable
* test execution times out
* repository contains uncommitted changes
* checkout fails

Do not silently swallow exceptions.

Return useful error messages.

---

# 11. Project Structure

Keep the implementation modular.

A reasonable structure is:

```text
src/
├── main.py
├── git_analyzer/
├── test_analyzer/
│   └── flakiness.py
└── ...
```

Do not unnecessarily reorganize working Stage 1 code.

Reuse existing Stage 1 Git utilities where appropriate instead of duplicating functionality.

---

# 12. Scope Restriction

This is VERY IMPORTANT.

Implement ONLY Stage 2.

DO NOT implement:

* Tree-sitter
* AST analysis
* Program Dependency Graph construction
* PDG(A)
* PDG(B)
* PDG differencing
* Nondeterminism risk scoring
* Source-code dependency mapping
* Diff-hunk culprit attribution
* Culprit ranking
* Machine learning
* LLM analysis

Those belong to later stages.

---

# 13. Code Quality

Use:

* readable Python
* clear function names
* type hints where useful
* small modular functions
* meaningful exceptions
* docstrings for important public functions

Avoid unnecessary complexity.

Do not introduce dependencies unless necessary.

Update `requirements.txt` only when required.

---

# 14. Verification

After implementation:

1. Run the entire test suite:

```powershell
python -m pytest
```

2. Verify that all existing Stage 1 tests still pass.

3. Demonstrate the Stage 2 command using `examples/sample_repo`.

4. Show the result for Commit A.

5. Show the result for Commit B.

6. Demonstrate:

```text
Commit A → STABLE
Commit B → FLAKY
```

if the controlled sample repository supports this.

7. If the sample repository cannot reliably demonstrate flakiness, do not fabricate the result. Explain the limitation and fix the demonstration.

8. Do not claim success without actually running the tests.

---

# 15. Final Response After Implementation

When finished, report:

### Files created/modified

List them.

### Implementation summary

Briefly explain what was implemented.

### Test results

Show:

```text
X passed in Y seconds
```

### Demonstration command

Show the exact command used.

### Demonstration result

Show the actual Commit A and Commit B classifications.

### Limitations

Clearly mention any known limitations.

Do NOT proceed to Stage 3.
