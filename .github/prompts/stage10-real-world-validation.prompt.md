# Stage 10 — Real-World Validation of PDG-Based Flakiness Attribution

## Context

We are developing a research prototype titled:

**"PDG-Based Automated Attribution of Test Flakiness to Source-Code Changes"**

The system currently implements:

1. Git commit comparison
2. Git diff and diff-hunk extraction
3. Python source parsing using Tree-sitter
4. Static Program Dependence Graph (PDG) construction
5. PDG differencing
6. Nondeterminism signal detection
7. Source-change attribution and ranking
8. JSON and HTML attribution reports
9. Robustness validation across multiple nondeterminism patterns

The current test suite contains 96 passing tests.

The core pipeline is:

Git Commit A/B
→ Git diff
→ source parsing
→ PDG(A)/PDG(B)
→ PDG differencing
→ nondeterminism analysis
→ changed-line/hunk mapping
→ attribution scoring
→ ranked source changes
→ explainable report

The important research contribution is NOT merely detecting flaky tests.

The system attempts to identify the specific source-code change or diff hunk in Commit B that most likely introduced the execution/dependency behavior responsible for the observed flakiness.

---

# Objective

Implement **Stage 10: Real-World Validation**.

This stage must validate the EXISTING system on real open-source Git repositories and historical source-code changes.

This is primarily an evaluation/validation stage.

Do NOT redesign the attribution algorithm unless a genuine implementation limitation is discovered.

Do NOT introduce machine learning, LLM APIs, embeddings, cloud services, paid APIs, or external analysis services.

Everything must remain locally executable.

---

# Important Research Constraint

Do not claim that the system is universally capable of detecting flaky tests.

Do not fabricate real-world flaky-test cases.

Do not manufacture test results.

Do not claim that a historical test was flaky unless there is evidence supporting that characterization.

The validation framework must distinguish:

* observed STABLE_TO_FLAKY behavior
* STABLE_TO_STABLE
* FLAKY_TO_STABLE
* FAILED_TO_FAILED
* other transitions
* inconclusive cases

A static suspicion score alone must NOT be presented as proof that a source change caused flakiness.

---

# Stage 10 Requirements

## 1. Create a real-world validation framework

Add a validation mechanism that can run the existing pipeline against an externally cloned local Git repository.

It should accept:

* repository path
* Commit A
* Commit B
* target test
* number of repeated executions
* timeout if needed

Example conceptual command:

python -m src.main validate-real 
--repo PATH 
--commit-a COMMIT_A 
--commit-b COMMIT_B 
--test TEST_PATH_OR_NODE 
--runs N 
--timeout SECONDS 
--json

Use the existing pipeline rather than duplicating analysis logic.

If the project already has a suitable CLI architecture, integrate into it cleanly.

---

# 2. Do not automatically download arbitrary repositories

The validation command should operate on a repository that is already cloned locally.

This keeps the system:

* reproducible
* local
* free
* safe
* independent of GitHub APIs

Do not introduce GitHub authentication or paid services.

---

# 3. Preserve repository state

The validation process must:

* detect uncommitted changes before execution
* avoid destroying user work
* checkout Commit A
* run the test repeatedly
* checkout Commit B
* run the same test repeatedly
* restore the original repository state afterward when safe

Reuse the existing Stage 2 repository-state handling wherever possible.

---

# 4. Reuse existing analysis stages

Do NOT implement a second PDG system.

The validation workflow should call the existing components:

* flakiness analyzer
* source parser
* PDG builder
* PDG differencer
* nondeterminism analyzer
* attribution engine
* report generator

Avoid duplicated logic.

---

# 5. Produce a structured validation result

Each real-world case should produce a JSON result containing at least:

* repository
* test
* commit_a
* commit_b
* commit_a_status
* commit_b_status
* transition
* number_of_runs
* pass/fail counts
* nondeterminism summary
* top attributed source changes
* attribution scores
* confidence
* causal attribution status
* report path
* validation notes

The result must clearly distinguish:

**Static suspicion**

from

**Observed behavioral evidence**

and

**Causal attribution supported by the observed transition**

---

# 6. Create a validation-results directory

Use a structure similar to:

validation/
cases/
reports/
results/

Do not commit large cloned repositories into the project.

Only store:

* small case metadata
* JSON results
* generated HTML reports
* notes
* reproducibility information

---

# 7. Create a case manifest

Create a machine-readable case manifest, for example:

validation/cases.json

Each case should contain:

* case_id
* repository_name
* local_repository_path
* commit_a
* commit_b
* test
* expected_transition if independently established
* evidence_source/notes
* description

Do not fabricate expected transitions.

If a case has no independently established expected transition, mark it as:

"inconclusive"

rather than guessing.

---

# 8. Add validation tests

Add tests for the validation framework itself.

At minimum test:

1. valid repository + valid commits
2. invalid repository
3. invalid commit
4. invalid test
5. clean repository handling
6. repository restoration
7. JSON result generation
8. report generation
9. stable-to-flaky transition handling
10. inconclusive/non-flaky transition handling

Do not make the automated unit tests depend on internet access.

Use temporary local Git repositories for framework tests.

---

# 9. Add a reproducible evaluation script

Add a script such as:

scripts/run_validation.py

It should read the case manifest and run selected validation cases.

It must not require paid services.

It should produce a summary such as:

Case | Repository | Test | Transition | Top Change | Score | Confidence | Attribution

---

# 10. Update README

Add a section:

## Real-World Validation

Explain:

* how to clone a repository manually
* how to select historical commits
* how to run validation
* how results are recorded
* limitations
* how to interpret STABLE_TO_FLAKY
* why static suspicion is not equivalent to causal proof

Include one example command, but do not invent real repository/commit values.

---

# 11. Do not change Stage 7 scoring

Preserve the existing attribution score.

Do not:

* increase scores artificially
* hard-code repository-specific rules
* hard-code expected culprit lines
* force a particular ranking
* create special cases for known examples

If a real repository reveals a genuine limitation, document it first.

Only make a minimal algorithmic change if it is clearly justified and accompanied by a regression test.

---

# 12. Do not add ML or LLM analysis

The system must remain:

* static-analysis based
* explainable
* locally executable
* deterministic where possible

No:

* OpenAI API
* Gemini API
* Claude API
* embeddings
* vector database
* trained ML model

---

# 13. Research integrity

The validation framework must never state:

"the algorithm correctly identified the cause"

unless there is sufficient evidence.

Prefer language such as:

* "top attributed change"
* "static suspicion"
* "causal attribution supported"
* "causal attribution not established"
* "inconclusive"

This distinction is important for research validity.

---

# 14. Testing requirements

Run:

pytest -q

Do not finish until all existing tests pass.

Report the exact number of tests passed.

Do not remove or weaken existing tests.

---

# 15. Important scope restriction

Do NOT proceed to:

* patent drafting
* performance benchmarking
* large-scale dataset creation
* ML
* LLM integration
* automatic GitHub crawling
* UI development
* major architecture redesign

Those are later stages.

Stage 10 is specifically about making the existing system usable for controlled real-world historical validation.

---

# Final deliverables

At the end of Stage 10, the repository should contain:

* real-world validation command
* validation case manifest
* validation result format
* validation runner
* validation framework tests
* documentation
* all previous functionality preserved

Print a concise summary containing:

1. files created/modified
2. architecture changes
3. tests added
4. total tests passed
5. example command
6. known limitations

Do not claim that real-world cases were successfully validated unless they were actually executed.
