# Stage 8 — Attribution Report Generation

## Objective

Implement Stage 8 of the project:

**PDG-Based Automated Attribution of Test Flakiness to Source-Code Changes**

Stage 1–7 are already implemented and tested.

Stage 7 currently produces structured attribution JSON containing:

* flaky-test transition information
* ranked source-code candidates
* attribution scores
* confidence levels
* nondeterminism signals
* PDG evidence
* grouped PDG evidence
* Git diff-hunk information
* source locations
* explanations/reasons

Stage 8 must convert this analysis into a clean, developer-facing attribution report.

The report must be generated in:

1. **JSON format** — structured machine-readable report
2. **HTML format** — human-readable report

Do not redesign or replace the Stage 7 attribution algorithm.

---

# Core Requirement

Build a reporting layer on top of the existing Stage 7 output.

The architecture should become:

Git repository
↓
Commit A / Commit B
↓
Flakiness analysis
↓
Source parsing
↓
PDG construction
↓
PDG differencing
↓
Nondeterminism analysis
↓
Flakiness attribution
↓
**Stage 8: Attribution Report**
↓
JSON + HTML

The report should answer:

> "Which source-code change is most likely responsible for the transition from stable to flaky, and what technical evidence supports that attribution?"

---

# Important Constraints

## 1. Preserve Stages 1–7

Do NOT rewrite or unnecessarily modify existing Stage 1–7 functionality.

Do NOT change:

* PDG construction
* PDG differencing
* nondeterminism categories
* attribution scoring logic
* Git diff analysis
* existing CLI behavior

Only make small compatibility changes if absolutely necessary.

All existing tests must continue to pass.

---

# 2. No ML or LLM

Do NOT introduce:

* machine learning
* embeddings
* LLM APIs
* OpenAI APIs
* cloud services
* paid APIs
* external inference services

The report must be generated deterministically from existing analysis results.

---

# 3. Report Must Be Explainable

Every important conclusion in the report must be traceable to existing evidence.

Do not generate unsupported explanations.

Do not claim that a candidate is definitely the root cause.

Use language such as:

* "most suspicious change"
* "most likely contributor"
* "evidence indicates"
* "likely responsible"
* "supported by"

Never claim:

* "proven root cause"
* "definitely caused the flakiness"

unless the existing evidence actually proves it.

---

# 4. JSON Report

Create a clean report schema rather than simply dumping the entire Stage 7 internal JSON.

The JSON report should contain a structure similar to:

{
"report_version": "1.0",
"test": {
"name": "...",
"commit_a": "...",
"commit_b": "..."
},
"transition": {
"from": "STABLE",
"to": "FLAKY",
"status": "STABLE_TO_FLAKY"
},
"most_likely_cause": {
"file_path": "...",
"start_line": 12,
"end_line": 12,
"source_text": "...",
"attribution_score": 0.929825,
"confidence": "HIGH"
},
"nondeterminism": [
{
"category": "...",
"score": 0.0
}
],
"explanation": "...",
"pdg_evidence": [...],
"diff_evidence": {...},
"related_suspicious_changes": [...]
}

You may improve the schema if the existing project architecture suggests a better design.

Keep the schema stable, clear, and easy to document.

---

# 5. Most Likely Cause

The report must identify the highest-ranked attribution candidate.

For example:

test_calculator.py:12

```
time.sleep(0)
```

The report should include:

* file path
* starting line
* ending line
* source text
* attribution score
* confidence
* relevant nondeterminism categories
* supporting evidence

Do not hard-code this example.

The report must work for arbitrary Stage 7 results.

---

# 6. Nondeterminism Summary

Summarize the nondeterminism signals associated with the top candidate.

Examples:

* concurrency
* synchronization
* shared_mutable_state
* timing_dependency
* randomness
* ordering_dependency

For each relevant category include its evidence score when available.

Avoid duplicating the same signal unnecessarily.

---

# 7. Explanation Generation

Generate a deterministic human-readable explanation from the evidence already available.

For example, if the top candidate:

* was introduced in Commit B
* directly overlaps a timing signal
* has PDG evidence
* is connected to other nondeterministic constructs

the explanation could be:

"The source change was introduced in Commit B and directly overlaps a timing-dependent nondeterminism signal. The corresponding PDG changes are connected to the nondeterministic execution path, increasing its attribution score."

The exact wording may be improved.

The explanation must be evidence-based.

Do not invent technical behavior that is not represented in the analysis data.

---

# 8. Related Suspicious Changes

Include a ranked list of additional suspicious changes.

For example:

1. test_calculator.py:13 — winner.append("first") — 0.929825
2. test_calculator.py:21 — threading.Thread(...) — 0.897436
3. test_calculator.py:22 — threading.Thread(...) — 0.897436

Do not include the primary candidate again.

Limit the default number of related candidates to approximately 5–10.

Make the number configurable if the existing architecture allows it.

---

# 9. PDG Evidence

The report should expose useful PDG evidence without dumping an unnecessarily huge internal graph.

Prefer the existing:

"grouped_pdg_evidence"

for the main human-readable report.

The detailed raw:

"pdg_evidence"

may remain available in the JSON report for traceability.

The HTML report should prioritize grouped evidence.

Show useful fields such as:

* evidence type
* node type
* source location
* record count
* source construct

Do not attempt to visualize a graph in Stage 8.

A graphical PDG visualization is outside the scope of this stage.

---

# 10. Git Diff Evidence

Show the relevant changed source location and diff information.

The report should identify:

* Commit A
* Commit B
* file path
* changed line range
* relevant source text

If practical, include the complete relevant diff hunk in an expandable HTML section.

Do not unnecessarily duplicate the same large diff hunk for every candidate.

---

# 11. HTML Report

Create a readable standalone HTML report.

The report should contain sections such as:

FLAKINESS ATTRIBUTION REPORT

Test

* test name
* Commit A
* Commit B

Transition

* STABLE → FLAKY

Most Likely Source Change

* file
* line
* source code
* score
* confidence

Why This Change Is Suspicious

* deterministic explanation

Nondeterminism Evidence

* categories
* scores
* evidence

PDG Evidence

* grouped PDG evidence

Related Suspicious Changes

* ranked table

Git Diff Evidence

* relevant diff

Detailed Evidence

* optional expandable raw JSON/evidence

The HTML should be:

* standalone
* readable in a normal browser
* usable without an internet connection
* generated entirely locally
* free of external CSS/JS dependencies

Simple embedded CSS is sufficient.

Do not spend excessive effort on visual design.

Prioritize clarity and technical usefulness.

---

# 12. HTML Safety

Source code and repository content may contain characters such as:

< > & " '

Properly HTML-escape all source text and repository-derived values before inserting them into HTML.

Do not create an HTML injection vulnerability.

---

# 13. CLI

Extend the existing CLI with a report command.

Preferred interface:

python -m src.main report 
--repo ./examples/sample_repo 
--commit-a 6de595a 
--commit-b ebfe583 
--test test_calculator.py::test_calculate 
--runs 20 
--timeout 10 
--format html

Also support:

--format json

and ideally:

--format both

If the existing CLI architecture makes a slightly different interface cleaner, follow the existing project conventions.

Do not break:

python -m src.main attribute ...

---

# 14. Output Location

Reports should be written to a predictable local directory such as:

reports/

For example:

reports/
├── flakiness-attribution.json
└── flakiness-attribution.html

Avoid overwriting unrelated reports if the existing project already has a report naming convention.

If appropriate, support an optional:

--output

argument.

Do not require a database or external service.

---

# 15. Reuse Existing Analysis

Do not duplicate the entire Stage 7 implementation inside Stage 8.

The preferred architecture is:

Stage 7
↓
Attribution result object / structured dictionary
↓
Stage 8 report builder
↓
JSON serializer
↓
HTML renderer

Create clean functions/classes where appropriate, for example:

build_attribution_report(...)
render_json_report(...)
render_html_report(...)
write_report(...)

Use the project's existing naming and architecture instead of blindly following these names.

---

# 16. Edge Cases

Handle at least these cases safely:

### Case 1 — Stable → Flaky

Generate the normal attribution report.

### Case 2 — Stable → Stable

Report that no flaky transition was detected.

Do not invent a culprit.

### Case 3 — Failed → Failed

Report that both versions consistently fail and that this is not classified as a flaky transition.

### Case 4 — Flaky → Stable

Report the transition correctly and avoid claiming that Commit B introduced the flakiness.

### Case 5 — No attribution candidates

Generate a valid report stating that no suspicious source-code change could be attributed from the available evidence.

### Case 6 — Missing optional evidence

The report should still be generated if:

* PDG evidence is empty
* nondeterminism evidence is empty
* diff evidence is limited

Do not crash because an optional field is absent.

### Case 7 — Multiple candidates with equal scores

Use a deterministic tie-breaking strategy.

Do not use randomness.

---

# 17. Tests

Add comprehensive Stage 8 tests.

At minimum test:

1. JSON report generation
2. HTML report generation
3. most-likely-cause extraction
4. transition extraction
5. nondeterminism summary
6. related suspicious changes
7. grouped PDG evidence
8. diff evidence
9. HTML escaping
10. empty attribution candidates
11. stable-to-stable case
12. failed-to-failed case
13. flaky-to-stable case
14. deterministic output
15. CLI report generation
16. output file creation

Use small deterministic fixtures where possible.

Do not make tests dependent on network access.

Do not make tests dependent on timing-sensitive flaky behavior unless the existing test infrastructure already handles it.

---

# 18. Regression Requirements

Run:

pytest -q

All existing tests from Stages 1–7 must continue passing.

Then run the Stage 8 CLI against the existing sample repository.

Use:

python -m src.main report 
--repo ./examples/sample_repo 
--commit-a 6de595a 
--commit-b ebfe583 
--test test_calculator.py::test_calculate 
--runs 20 
--timeout 10 
--format both

Inspect both generated reports.

Verify that the top candidate is derived from the actual Stage 7 output and is not hard-coded.

---

# 19. Do Not Add Stage 9 Functionality

This stage is ONLY report generation.

Do NOT implement:

* additional flaky patterns
* new nondeterminism categories
* real-repository benchmarking
* accuracy evaluation
* performance benchmarking
* machine learning
* automatic patch generation
* automatic bug fixing
* Stage 9 functionality
* patent documentation

Those belong to later stages.

---

# 20. Research Integrity

The report is an attribution based on static and dynamic evidence.

It must clearly distinguish:

Evidence
from
Inference.

Use wording such as:

"Most suspicious change"

rather than:

"Confirmed root cause."

The report should never fabricate:

* test results
* execution counts
* PDG relationships
* source-code behavior
* confidence
* causal claims

Everything displayed must originate from the actual analysis pipeline.

---

# 21. Final Verification

After implementation:

1. Run:

pytest -q

2. Run the Stage 8 report command.

3. Open the generated HTML report.

4. Verify:

   * test name is correct
   * Commit A/B are correct
   * transition is correct
   * top candidate is correct
   * score is taken from Stage 7
   * confidence is taken from Stage 7
   * nondeterminism categories are correct
   * PDG evidence is shown
   * diff evidence is shown
   * related candidates are shown
   * source text is escaped correctly
   * no external resources are required

5. Verify that existing Stage 7 output remains unchanged.

6. Report:

   * total number of tests passed
   * files/modules added or modified
   * CLI command used
   * generated report paths
   * example top attribution result
   * any edge cases tested
   * confirmation that no ML/LLM/cloud dependency was added

Do not proceed to Stage 9.

---

# Success Criteria

Stage 8 is complete when:

* Existing Stage 1–7 tests still pass.
* Stage 8 tests pass.
* A clean JSON attribution report is generated.
* A standalone HTML attribution report is generated.
* The report correctly identifies the top Stage 7 candidate.
* The report explains the attribution using existing evidence.
* PDG and Git diff evidence remain traceable.
* Related suspicious changes are included.
* Empty/alternative transition cases are handled safely.
* Output is deterministic.
* No external or paid service is required.
* No unsupported causal claims are made.

At the end, provide a concise implementation summary and test results.
