# Stage 7 — PDG + Nondeterminism + Diff-Hunk Flakiness Attribution

We are implementing Stage 7 of the project:

**"PDG-Based Automated Attribution of Test Flakiness to Source-Code Changes"**

Stages 1–6 are already implemented.

Current status:

* Stage 1: Git commit/diff analysis
* Stage 2: repeated test execution and stable/flaky classification
* Stage 3: source parsing with Tree-sitter
* Stage 4: static PDG construction
* Stage 5: PDG differencing
* Stage 6: nondeterminism-aware signal detection and scoring
* Current tests: 63 passing

The objective of Stage 7 is to combine the outputs of Stages 5 and 6 with Git diff-hunk information and produce a ranked list of source-code changes that are likely responsible for the flaky behavior.

This is the core attribution stage.

---

# IMPORTANT SCOPE

Implement ONLY Stage 7.

Do not redesign Stages 1–6.

Do not remove existing functionality.

Do not implement machine learning.

Do not use embeddings.

Do not use LLM APIs.

Do not use external/cloud services.

Do not fabricate experimental results.

Keep the implementation deterministic, explainable, local, and testable.

---

# Core Objective

Given:

Commit A
↓
Commit B
↓
Stable → Flaky transition

and:

PDG(A)
↓
PDG difference
↓
Added/changed PDG nodes and edges

and:

Nondeterminism signals
↓
Concurrency
Synchronization
Shared mutable state
Timing
Randomness
Ordering dependency

and:

Git diff hunks
↓
Changed source lines

produce:

**Ranked source-code changes likely responsible for the flaky behavior.**

The output must identify actual source locations/hunks rather than only naming a file or function.

---

# Core Attribution Pipeline

Implement this conceptual pipeline:

Git Commit A/B
↓
Git diff hunks
↓
PDG differences
↓
Nondeterminism signals
↓
Map PDG changes to changed source lines
↓
Correlate PDG changes with nondeterminism signals
↓
Calculate attribution score
↓
Rank suspicious source-code changes
↓
Generate explainable attribution report

---

# Important Design Principle

Do NOT simply say:

"File contains threading → therefore file is culprit."

Do NOT simply say:

"Line contains time.sleep → therefore line is culprit."

The system must use the relationship between:

1. The source-code change
2. The changed Git hunk
3. The PDG change
4. The nondeterminism signal
5. The location of the signal
6. The relationship between changed PDG elements and nondeterministic behavior

This correlation is the important part of Stage 7.

---

# Step 1 — Obtain Git Diff Hunks

Reuse the existing Stage 1 Git diff implementation.

For Commit A → Commit B, obtain changed hunks containing:

* file path
* old start line
* old line count
* new start line
* new line count
* changed source text where available
* added lines
* removed lines
* changed line ranges

Do NOT implement a separate incompatible Git diff system.

Reuse existing structures and utilities.

---

# Step 2 — Map PDG Changes to Changed Lines

For each relevant PDG change from Stage 5:

* added node
* modified node
* added edge
* modified edge

determine whether its source location overlaps a Git changed line/hunk in Commit B.

A PDG element should receive stronger attribution evidence when it is directly associated with a changed line.

For example:

```text
Git changed line:
13

PDG node:
winner.append("first")
line 13

Nondeterminism signal:
shared_mutable_state
line 13
```

This is a strong correlation.

---

# Step 3 — Map Nondeterminism Signals to Changed Hunks

For every Stage 6 nondeterminism signal:

Determine:

* Is its source location inside a changed Git hunk?
* Is it associated with an added/modified PDG node?
* Is it connected to an added/modified PDG edge?
* Is it close to or structurally related to another changed PDG element?

Do not require every nondeterminism signal to be directly inside a changed line.

A nondeterministic construct may interact with a changed dependency.

However, direct source overlap should receive stronger evidence than simple proximity.

---

# Step 4 — PDG Relationship Correlation

This is a critical requirement.

Use the PDG graph structure to determine whether a changed source construct is connected to nondeterministic behavior.

Examples:

```text
Changed node
    ↓ data edge
Shared mutable state
```

or:

```text
Changed node
    ↓ control edge
Timing-dependent branch
```

or:

```text
Changed concurrency construct
    ↓ data/control relationship
Shared state
```

or:

```text
Changed synchronization construct
    ↓ dependency
Order-sensitive operation
```

Use available PDG edges.

Do not require sophisticated interprocedural analysis.

A deterministic and explainable local graph relationship is sufficient for this stage.

---

# Step 5 — Attribution Features

Create explicit attribution features.

At minimum consider:

## A. Diff overlap

Does the candidate source location directly overlap a changed Git line/hunk?

Example:

```text
0.0 = no overlap
1.0 = direct overlap
```

Directly changed lines should receive stronger evidence.

---

## B. PDG change evidence

Determine whether the candidate corresponds to:

* added node
* modified node
* added edge
* modified edge

New structural changes should contribute positively.

Do not count dozens of generated AST nodes as dozens of independent strong changes.

Where possible, group closely related PDG elements belonging to the same source construct.

---

## C. Nondeterminism signal strength

Use the Stage 6 signal score.

Example:

```text
timing_dependency = 0.9
shared_mutable_state = 0.9
concurrency = 0.95
```

Do not invent new scores for Stage 6 signals.

Reuse the existing Stage 6 values.

---

## D. Direct signal overlap

Strong evidence when:

```text
candidate changed line
        ==
nondeterminism signal line
```

or their source ranges overlap.

This should contribute more than simple proximity.

---

## E. PDG connectivity

Measure whether the candidate changed node/edge is connected to a nondeterminism-related node or signal.

For example:

```text
changed node
     |
     | data/control/call edge
     ↓
nondeterministic node
```

This should increase attribution confidence.

---

## F. Distance/proximity

If direct overlap is unavailable, consider source proximity.

However:

**Do not make proximity stronger than actual PDG connectivity or direct source overlap.**

A nearby unrelated line should not automatically become a culprit.

---

# Attribution Score

Create a transparent weighted scoring formula.

The exact weights can be chosen reasonably, but they must be:

* explicit
* documented
* deterministic
* normalized

The final score should be in:

```text
0.0 to 1.0
```

A conceptual formula may be:

```text
attribution_score =
    diff_overlap_weight
    + pdg_change_weight
    + nondeterminism_weight
    + signal_overlap_weight
    + pdg_connectivity_weight
    + proximity_weight
```

Normalize the result to 0.0–1.0.

You may choose a better formulation if it is more robust.

Do NOT blindly add unlimited scores.

Multiple related signals should not cause one construct to exceed 1.0.

---

# Recommended Evidence Priority

The scoring should reflect this approximate priority:

1. Direct changed-line overlap
2. Direct nondeterminism-signal overlap
3. PDG connectivity to nondeterministic behavior
4. Newly added/modified PDG structure
5. Strength of nondeterminism signal
6. Source proximity

Do not allow proximity alone to dominate the score.

---

# Candidate Grouping

Avoid producing an enormous list of nearly identical candidates.

For example:

```python
threading.Thread(target=worker)
```

may produce multiple PDG nodes:

```text
identifier
identifier
call
assignment
```

These should not become four independent top-ranked culprit changes.

Group related PDG evidence around the same source construct/hunk where appropriate.

However, preserve the underlying evidence in the result.

The user should be able to see why the candidate received its score.

---

# Ranked Attribution Result

Produce a ranked list.

Each candidate should contain at least:

```text
rank
file_path
start_line
end_line
source_text
attribution_score
confidence
reasons
evidence
related_nondeterminism_signals
pdg_evidence
diff_hunk
```

Adapt the exact schema to the existing project style.

---

# Confidence

Provide an explainable confidence classification.

For example:

```text
HIGH
MEDIUM
LOW
```

Use deterministic thresholds.

Confidence should depend on evidence strength.

For example:

HIGH could require several independent evidence types such as:

* changed source line
* PDG structural change
* direct nondeterminism signal overlap
* or strong PDG connectivity

Do not claim statistical probability unless the implementation actually calculates a statistical probability.

Call it "confidence", not "probability of being the bug".

---

# Reasons

Every ranked candidate must have human-readable reasons.

Example:

```text
Reasons:
- Source line was introduced in Commit B
- PDG data dependency was added
- Candidate overlaps a shared_mutable_state signal
- Candidate is connected to concurrent execution
- Candidate participates in an ordering-sensitive dependency
```

Do not output unexplained scores.

---

# Sample Repository Expected Behavior

The sample repository contains intentionally flaky behavior involving:

```text
threading.Barrier(2)
threading.Thread(...)
first.start()
second.start()
winner.append("first")
winner.append("second")
time.sleep(0)
time.monotonic_ns()
winner == expected
```

The attribution system should identify the changed source regions associated with these mechanisms.

The highest-ranked candidates should preferably be the changes most directly related to the flaky behavior, especially changes involving:

* shared mutable state
* scheduling/timing behavior
* concurrency
* ordering dependency

Do NOT hard-code these lines as the answer.

The ranking must be generated by the implemented scoring mechanism.

---

# Important Distinction

Stage 7 must answer:

**"Which changed source-code regions are most strongly associated with the newly introduced nondeterministic behavior?"**

It must NOT merely answer:

**"Does this test contain nondeterminism?"**

Stage 6 already answers the second question.

Stage 7 performs attribution.

---

# CLI

Add a new command:

```powershell
python -m src.main attribute `
  --repo ./examples/sample_repo `
  --commit-a 6de595a `
  --commit-b ebfe583
```

Support:

```powershell
--json
```

Example:

```powershell
python -m src.main attribute `
  --repo ./examples/sample_repo `
  --commit-a 6de595a `
  --commit-b ebfe583 `
  --json
```

Optionally support a limit:

```text
--top-k
```

with a sensible default such as 10.

Do not make the command dependent on manually generated intermediate files.

It should reuse the existing Stage 5 and Stage 6 functionality internally.

---

# Suggested Output

Human-readable output should conceptually look like:

```text
Flakiness Attribution
=====================

Commit A: 6de595a
Commit B: ebfe583

Candidates:

1. test_calculator.py:13
   winner.append("first")

   Attribution score: 0.XX
   Confidence: HIGH

   Reasons:
   - introduced in Commit B
   - added PDG dependency
   - shared mutable state signal
   - ordering dependency signal
   - connected to concurrent execution

2. test_calculator.py:19
   winner.append("second")

   Attribution score: 0.XX
   Confidence: HIGH

   Reasons:
   - introduced in Commit B
   - shared mutable state signal
   - ordering dependency
   - connected to concurrent execution

3. test_calculator.py:12
   time.sleep(0)

   Attribution score: 0.XX
   Confidence: HIGH/MEDIUM

   Reasons:
   - introduced in Commit B
   - timing dependency
   - scheduling sensitivity

...
```

The exact ranking and scores must come from the implementation.

---

# JSON Output

The JSON output should contain:

```text
commit_a
commit_b
transition if available
candidates
```

Each candidate should contain:

```text
rank
file_path
start_line
end_line
source_text
attribution_score
confidence
reasons
nondeterminism_signals
pdg_evidence
diff_hunk
```

Keep JSON deterministic so repeated runs produce equivalent results.

---

# Testing Requirements

Keep ALL existing 63 tests passing.

Add Stage 7 tests covering at least:

1. Changed source line directly overlapping a nondeterminism signal receives strong attribution evidence.

2. Changed source line with no nondeterminism relationship receives a lower score.

3. PDG-connected changed node receives stronger attribution than an unrelated nearby node.

4. Direct signal overlap is stronger than simple line proximity.

5. Added PDG edges contribute attribution evidence.

6. Modified PDG nodes contribute attribution evidence.

7. Unchanged code is not incorrectly ranked as a newly introduced culprit.

8. Related AST/PDG nodes from one source construct do not create excessive duplicate candidates.

9. Attribution scores remain between 0.0 and 1.0.

10. Ranking is deterministic.

11. Candidate reasons are present.

12. Source locations are preserved.

13. Git diff-hunk information is preserved.

14. JSON output works.

15. CLI integration works.

16. Sample repository produces ranked candidates.

17. Existing Stage 1–6 tests remain passing.

---

# Negative / Control Test

Create at least one deterministic control scenario.

Example:

A changed line performs a deterministic calculation unrelated to concurrency, timing, randomness, shared state, or ordering.

The attribution system should not rank that line above a strongly correlated nondeterministic change.

This is important to demonstrate that the system is not simply ranking every changed line equally.

---

# Architecture

Before implementing:

Inspect the existing:

* Stage 1 diff structures
* Stage 5 PDG difference structures
* Stage 6 signal structures
* CLI
* serialization
* tests

Reuse existing models and utilities.

Do not duplicate Git diff, PDG, or nondeterminism logic.

Create a focused Stage 7 attribution module if appropriate, for example:

```text
src/attribution.py
```

Use the existing project naming conventions if they differ.

---

# Explainability Requirement

The final ranking must be explainable.

For each candidate, a researcher should be able to trace:

```text
Changed Git hunk
       ↓
Changed PDG node/edge
       ↓
Nondeterminism signal
       ↓
Correlation
       ↓
Attribution score
       ↓
Rank
```

This traceability is a central requirement.

---

# No Unsupported Claims

Do not claim:

* the system has proven the exact bug
* the system guarantees correct fault localization
* the method is definitely novel
* the method is definitely patentable
* the ranked candidate is mathematically proven to be the cause

Use terminology such as:

* "suspicious change"
* "likely contributor"
* "attribution score"
* "confidence"
* "evidence"

---

# Performance

Keep the implementation suitable for a local laptop.

The sample repository is small, but avoid unnecessary expensive algorithms.

Simple graph traversal is acceptable.

Do not introduce heavyweight dependencies.

Use existing dependencies whenever possible.

---

# Final Validation

After implementation run:

```powershell
python -m pytest -q
```

Then run:

```powershell
python -m src.main attribute `
  --repo ./examples/sample_repo `
  --commit-a 6de595a `
  --commit-b ebfe583 `
  --json
```

Check that:

* tests pass
* candidates are ranked
* scores are between 0 and 1
* source locations are correct
* nondeterminism evidence is included
* PDG evidence is included
* Git hunk evidence is included
* ranking is deterministic
* unrelated deterministic changes do not dominate

At the end report:

1. Files changed
2. Attribution algorithm
3. Scoring formula and weights
4. Candidate grouping approach
5. Tests added
6. Total tests passed
7. Top candidates from the sample repository
8. Their attribution scores
9. Their reasons/evidence
10. Any limitations

Do NOT proceed to Stage 8 automatically.
