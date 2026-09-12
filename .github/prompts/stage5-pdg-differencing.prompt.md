# Stage 5 — PDG Differencing Between Commit A and Commit B

Implement **Stage 5 only** of the project:

**PDG-Based Automated Attribution of Test Flakiness to Source-Code Changes**

## Current project status

Stage 1 is complete:

* Git repository analysis works.
* Commit A and Commit B can be compared.
* Changed files and diff hunks are extracted.
* Changed source lines are mapped.

Stage 2 is complete:

* A target pytest test can be executed repeatedly.
* Commit A and Commit B can be tested separately.
* Tests are classified as STABLE, FLAKY, or FAILED.
* STABLE_TO_FLAKY transition is detected.
* Test execution results are stored in structured JSON.

Stage 3 is complete:

* Python source is parsed using Tree-sitter.
* Functions, classes, assignments, returns, calls, identifiers, and control structures are extracted.
* Source locations and source text are preserved.

Stage 4 is complete:

* A static Program Dependence Graph (PDG) can be constructed.
* PDG nodes preserve source metadata.
* Data, control, and call edges are represented.
* PDG JSON serialization works.
* The Stage 4 test suite passes.

Do not break any existing functionality.

---

# Objective

Implement a **PDG differencing engine** that compares the PDG of Commit A with the PDG of Commit B.

The purpose is to detect structural changes in program dependencies introduced between the two commits.

The output must identify:

* added PDG nodes
* removed PDG nodes
* added dependency edges
* removed dependency edges
* changed structural relationships where they can be reliably identified

Every detected change must preserve source-location information.

This output will later be consumed by the nondeterminism analysis and culprit-attribution stages.

---

# VERY IMPORTANT SCOPE RESTRICTION

Implement ONLY PDG differencing.

Do NOT implement:

* nondeterminism detection
* nondeterminism scoring
* flaky-test attribution
* culprit ranking
* source-hunk ranking
* final culprit reports
* machine learning
* embeddings
* LLM/API calls
* probabilistic scoring

Those belong to later stages.

---

# Core design

The differencer should conceptually perform:

```text
Commit A
   ↓
Source A
   ↓
PDG A
   │
   │
   │ PDG DIFFERENCE
   │
   ▼
PDG B
   ↑
Source B
   ↑
Commit B
```

The result should describe what structurally changed between the two graphs.

---

# 1. Differencing module

Create a dedicated module.

Suggested structure:

src/
pdg/
differ.py

You may choose a better structure if appropriate.

Keep differencing separate from:

* Stage 1 Git analysis
* Stage 2 flakiness analysis
* Stage 3 parsing
* Stage 4 PDG construction

Reuse the existing PDG builder rather than duplicating PDG logic.

---

# 2. Inputs

The differencer should accept two PDGs:

```text
pdg_a
pdg_b
```

They represent:

* PDG of Commit A
* PDG of Commit B

The differencer must not assume that node IDs are identical across commits.

A source edit may change:

* line numbers
* source text
* AST structure
* node IDs

Therefore do NOT perform a naive comparison using only the complete node ID.

---

# 3. Node matching

Implement deterministic node matching between PDG A and PDG B.

Matching should use stable source-level characteristics where available.

Potential matching information includes:

* file path
* node type
* function/scope
* source text
* normalized source text
* source location
* semantic metadata such as function name or assigned variable

Do NOT rely exclusively on line number.

Do NOT rely exclusively on node ID.

The matching strategy should be deterministic and documented.

---

# 4. Node identity

Distinguish between:

### Added node

A meaningful node exists in B but no corresponding node exists in A.

### Removed node

A meaningful node exists in A but no corresponding node exists in B.

### Matched node

A node in A corresponds to a node in B.

For matched nodes, determine whether important metadata changed.

---

# 5. Modified nodes

A node can be structurally modified without being completely removed and recreated.

For matched nodes, detect meaningful changes such as:

* node type changed
* source text changed
* metadata changed
* source range changed

Represent these explicitly.

Example:

```json
{
  "change_type": "modified_node",
  "before": {
    "node_id": "...",
    "node_type": "call",
    "source_text": "foo(x)"
  },
  "after": {
    "node_id": "...",
    "node_type": "call",
    "source_text": "foo(y)"
  }
}
```

Preserve both sides' source locations.

Do not report harmless formatting differences as structural changes unless they actually affect the parsed representation.

---

# 6. Edge differencing

Compare dependency edges after node matching.

Every edge contains:

* source
* target
* dependency type

At minimum support:

```text
data
control
call
```

Detect:

### Added edge

A dependency exists in B but not A.

### Removed edge

A dependency exists in A but not B.

For example:

```text
node X --data--> node Y
```

existing only in B should become:

```json
{
  "change_type": "added_edge",
  "edge_type": "data",
  "source": "...",
  "target": "..."
}
```

Use matched-node identities when comparing edges.

Do not consider different generated node IDs alone to mean an edge changed if the underlying nodes are matched.

---

# 7. Edge type changes

If two matched nodes remain connected but the dependency type changes:

```text
A → B : data
A → B : control
```

represent this as an explicit edge modification.

Example:

```json
{
  "change_type": "modified_edge",
  "before_type": "data",
  "after_type": "control",
  "source": "...",
  "target": "..."
}
```

Do not report it simultaneously as an unrelated added and removed edge if it can be represented clearly as a modification.

---

# 8. Source location preservation

Every graph change must retain:

* file path
* start line
* end line
* source text
* node type where available

For an added edge, include source metadata for both endpoint nodes.

For a removed edge, include source metadata from Commit A.

For a modified node, preserve metadata from both A and B.

This is essential for the later mapping:

```text
PDG change
    ↓
source line
    ↓
Git diff hunk
```

---

# 9. Diff result structure

Create a structured result such as:

```json
{
  "commit_a": "...",
  "commit_b": "...",
  "added_nodes": [],
  "removed_nodes": [],
  "modified_nodes": [],
  "added_edges": [],
  "removed_edges": [],
  "modified_edges": []
}
```

The exact schema can be improved if needed, but it must be:

* deterministic
* JSON serializable
* easy for later stages to consume

Do not include probabilistic scores yet.

---

# 10. File-level comparison

Support comparing PDGs for multiple Python files.

If Commit A contains:

```text
a.py
b.py
```

and Commit B contains:

```text
a.py
b.py
c.py
```

then:

* `c.py` should result in added nodes.
* Removed files should result in removed nodes.
* Existing files should be compared normally.

Do not compare unrelated files as though they were the same file.

---

# 11. Integration with Git commits

Add functionality to build PDGs from Commit A and Commit B directly.

The high-level operation should be:

```text
repository
   ↓
commit A source
   ↓
PDG A

repository
   ↓
commit B source
   ↓
PDG B

PDG A + PDG B
   ↓
PDG differencer
   ↓
PDG diff
```

Use the existing Git analysis infrastructure where possible.

Do not duplicate Stage 1 repository handling unnecessarily.

Safely handle repository checkout/restoration.

If the working tree contains uncommitted changes, fail safely rather than overwriting them.

---

# 12. CLI

Extend the existing CLI.

Add a command similar to:

```powershell
python -m src.main pdg-diff `
  --repo ./examples/sample_repo `
  --commit-a 6de595a `
  --commit-b ebfe583
```

Also support:

```powershell
python -m src.main pdg-diff `
  --repo ./examples/sample_repo `
  --commit-a 6de595a `
  --commit-b ebfe583 `
  --json
```

Do not break existing commands:

```text
parse
pdg
flakiness
```

---

# 13. Important comparison requirement

Do not make the differencer equivalent to ordinary Git diff.

Git diff already tells us:

```text
which source lines changed
```

Stage 5 must tell us:

```text
which program dependencies changed
```

For example:

```text
Git diff:
    line 15 changed

PDG diff:
    new data dependency:
        node A → node B

    new control dependency:
        node C → node D
```

The PDG difference is the important new information.

---

# 14. Test cases

Create dedicated Stage 5 tests.

At minimum test:

1. Identical PDGs produce an empty diff.
2. Added node is detected.
3. Removed node is detected.
4. Modified node is detected.
5. Added data edge is detected.
6. Removed data edge is detected.
7. Added control edge is detected.
8. Removed control edge is detected.
9. Added call edge is detected.
10. Edge type modification is detected.
11. Node matching works when line numbers change.
12. Node matching works when generated node IDs change.
13. Source metadata is preserved.
14. Multiple files are handled.
15. Added file is handled.
16. Removed file is handled.
17. Deterministic output.
18. JSON serialization.
19. Integration with Commit A and Commit B.
20. Existing Stage 1 tests still pass.
21. Existing Stage 2 tests still pass.
22. Existing Stage 3 tests still pass.
23. Existing Stage 4 tests still pass.

Use deterministic synthetic PDGs for most unit tests.

Use the real sample repository for integration tests.

---

# 15. Test the actual flaky example

Use the existing sample repository:

```text
examples/sample_repo/
```

Compare:

```text
Commit A = 6de595a
Commit B = ebfe583
```

The differencer should identify structural changes introduced in Commit B.

The result should retain source locations associated with those changes.

The flaky example contains concurrency/timing-related constructs including:

* threading.Barrier
* threading.Thread
* shared state
* time.sleep
* time.monotonic_ns

Do not classify these as nondeterministic yet.

Simply report their structural PDG changes if they differ between the commits.

---

# 16. Determinism

Running:

```powershell
python -m src.main pdg-diff ...
```

twice on the same commits must produce equivalent output.

Ensure deterministic:

* node matching
* node ordering
* edge ordering
* change ordering
* JSON serialization

Sort output where necessary.

---

# 17. Empty and identical cases

If Commit A and Commit B contain identical Python source:

```text
added_nodes = []
removed_nodes = []
modified_nodes = []
added_edges = []
removed_edges = []
modified_edges = []
```

The tool should report an empty structural difference.

Do not treat different Git commit hashes as evidence of a PDG change.

---

# 18. Error handling

Handle:

* invalid repository
* invalid Commit A
* invalid Commit B
* missing source files
* invalid Python
* parser errors
* checkout failures
* uncommitted repository state

Do not silently produce an incorrect PDG difference.

---

# 19. Performance

Keep the implementation suitable for small and medium repositories.

Avoid unnecessary repeated parsing.

Build each commit's PDG once per comparison.

Do not prematurely optimize.

---

# 20. Quality requirements

Follow these rules:

* Keep code readable.
* Use type hints where useful.
* Keep matching logic deterministic.
* Separate node matching from edge differencing.
* Reuse Stage 4 PDG structures.
* Preserve source metadata.
* Do not duplicate Stage 1/3/4 logic unnecessarily.
* Do not fabricate test results.
* Do not claim patent novelty.
* Do not implement future stages.

---

# 21. Completion criteria

Stage 5 is complete only when:

1. PDG A can be built from Commit A.
2. PDG B can be built from Commit B.
3. Nodes can be matched deterministically.
4. Added nodes are detected.
5. Removed nodes are detected.
6. Modified nodes are detected.
7. Added edges are detected.
8. Removed edges are detected.
9. Modified edge types are detected.
10. Source metadata is preserved.
11. Multiple files are supported.
12. JSON output works.
13. CLI works.
14. Results are deterministic.
15. The real sample repository can be compared.
16. All previous tests still pass.

At the end run:

```powershell
python -m pytest -q
```

Then run:

```powershell
python -m src.main pdg-diff `
  --repo ./examples/sample_repo `
  --commit-a 6de595a `
  --commit-b ebfe583 `
  --json
```

After implementation report:

* files created/modified
* node matching strategy
* edge matching strategy
* change types supported
* CLI command
* actual sample-repository PDG difference summary
* number of tests passed
* known limitations

Remember:

**Stage 5 = PDG differencing only.**

No nondeterminism detection.
No nondeterminism scoring.
No culprit ranking.
No diff-hunk attribution.
No final flaky-test explanation.
