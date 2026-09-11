# Stage 4 — Program Dependence Graph Construction

Implement **Stage 4 only** of the project:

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
* Functions, classes, assignments, returns, calls, identifiers, and major control structures are extracted.
* Source locations and source text are preserved.
* The parser produces a structured intermediate representation.
* JSON output works.

Do not break any existing functionality.

---

# Objective

Build a **Program Dependence Graph (PDG)** from the Stage 3 intermediate representation.

The PDG must represent important:

1. Data dependencies
2. Control dependencies
3. Function/call relationships where practical

The PDG will later be used to compare Commit A and Commit B and identify dependency changes associated with flaky behavior.

This stage is therefore foundational to the invention.

---

# VERY IMPORTANT SCOPE RESTRICTION

Implement ONLY PDG construction.

Do NOT implement:

* PDG differencing
* Commit A vs Commit B PDG comparison
* nondeterminism detection
* nondeterminism scoring
* flaky-test attribution
* culprit ranking
* Git diff-hunk attribution
* machine learning
* embeddings
* LLM/API calls

Those belong to later stages.

---

# Technology

Use the existing project stack.

Use:

* Python 3.11+
* Tree-sitter / Stage 3 parser
* NetworkX for graph representation
* pytest
* standard Python libraries where appropriate

Do not add unnecessary dependencies.

Everything must run locally.

---

# 1. PDG representation

Create a clean PDG module.

Suggested structure:

src/
pdg/
**init**.py
graph.py
builder.py

You may use a better structure if appropriate, but keep PDG construction separate from:

* Git analysis
* test execution
* CLI
* Stage 3 parsing

---

# 2. Graph model

Represent the PDG as a directed graph.

Use NetworkX.

Each graph node should correspond to a meaningful source-level program element.

Each node must preserve:

* node_id
* node_type
* file_path
* start_line
* end_line
* start_column
* end_column
* source_text
* function/scope information where available

Reuse the node IDs and source metadata produced by Stage 3 whenever possible.

Do not create meaningless duplicate nodes unless necessary.

---

# 3. Edge model

Every PDG edge must have an explicit dependency type.

At minimum support:

```text
data
control
call
```

For example:

```text
node_A --data--> node_B
node_C --control--> node_D
node_E --call--> node_F
```

Store the dependency type as an edge attribute such as:

```python
edge["type"] = "data"
```

The representation must be serializable.

---

# 4. Data dependencies

Implement basic static data-dependency analysis.

For example:

```python
def calculate(a, b):
    result = a + b
    return result
```

The graph should represent relationships conceptually similar to:

```text
a ──data──> a + b
b ──data──> a + b
a + b ──data──> result
result ──data──> return result
```

The exact node choices may differ depending on the Stage 3 representation, but the dependency relationships must be meaningful.

At minimum detect dependencies caused by:

* assignment
* variable use
* return expressions
* function-call arguments
* expressions using variables

Use a simple deterministic analysis.

Do not attempt full interprocedural static analysis.

---

# 5. Definition-use tracking

Implement a basic definition/use mechanism.

For each function scope:

1. Track where variables are assigned.
2. Track where variables are subsequently used.
3. Add data-dependency edges from relevant definitions to uses.

Example:

```python
x = 10
y = x + 5
return y
```

Should produce relationships similar to:

```text
x definition
     ↓
    use of x
     ↓
y definition
     ↓
return y
```

Handle simple reassignment:

```python
x = 1
x = 2
return x
```

The return should depend on the most recent relevant definition.

Keep the analysis conservative and deterministic.

---

# 6. Control dependencies

Implement basic control-dependency edges.

For:

```python
if condition:
    x = 1
else:
    x = 2
```

The assignments should have control dependency on the `if` condition/control node.

Similarly handle basic:

* if
* else
* elif
* for
* while
* try where practical

Example:

```text
if condition
   ├──control──> x = 1
   └──control──> x = 2
```

Do not attempt a complete compiler-grade control-flow analysis.

The goal is a reliable source-level PDG suitable for later comparison.

---

# 7. Function-call relationships

Represent function calls.

For:

```python
result = calculate(a, b)
```

where `calculate` is defined in the same source file, create a call relationship:

```text
call calculate ──call──> function calculate
```

If the called function cannot be resolved statically, preserve the call node but do not invent a target.

External calls such as:

```python
time.sleep(0)
threading.Thread(...)
```

should remain represented as call nodes.

Do not classify them as nondeterministic in this stage.

---

# 8. Scope handling

Keep function scopes separate for data-dependency analysis.

For example:

```python
x = 10

def foo():
    x = 20
    return x
```

Do not incorrectly connect the local `x` inside `foo()` to the global `x` unless there is an actual supported relationship.

Prioritize correctness over completeness.

---

# 9. Loops

Support basic loop dependencies.

Example:

```python
total = 0

for value in values:
    total = total + value

return total
```

The PDG should capture meaningful relationships involving:

* `value`
* `total`
* the loop/control node
* the final return

It is acceptable to use conservative dependency edges for loops.

Do not implement sophisticated fixed-point data-flow analysis.

---

# 10. Conditions

For:

```python
if x > 5:
    result = x
```

represent the relationship between:

```text
x
 ↓
condition
 ↓
result assignment
```

The condition should control the statements whose execution depends on it.

---

# 11. Sample repository

The PDG builder must work with:

```text
examples/sample_repo/
```

It should be able to build a PDG for the Python source involved in the Stage 2 flakiness demonstration.

The graph should contain nodes corresponding to source-level constructs such as:

* functions
* assignments
* calls
* identifiers/variable uses
* control structures
* return statements

For the flaky example, calls involving things such as:

* threading.Barrier
* threading.Thread
* time.sleep
* time.monotonic_ns

should appear as call/source nodes where they occur.

Do NOT assign special nondeterminism scores to them yet.

---

# 12. PDG serialization

Implement JSON serialization.

The output should contain something conceptually like:

```json
{
  "file_path": "calculator.py",
  "nodes": [
    {
      "node_id": "...",
      "node_type": "assignment",
      "start_line": 2,
      "end_line": 2,
      "source_text": "result = a + b"
    }
  ],
  "edges": [
    {
      "source": "...",
      "target": "...",
      "type": "data"
    }
  ]
}
```

Do not lose source-location metadata.

The JSON representation must be deterministic.

Running the same input twice should produce equivalent output.

---

# 13. CLI

Extend the existing CLI.

Add a command such as:

```powershell
python -m src.main pdg --file ./examples/sample_repo/calculator.py
```

And JSON mode:

```powershell
python -m src.main pdg --file ./examples/sample_repo/calculator.py --json
```

The existing Stage 1, Stage 2, and Stage 3 commands must continue to work.

Do not replace the existing CLI.

---

# 14. Tests

Create dedicated Stage 4 tests.

At minimum test:

1. Graph creation
2. Nodes contain source metadata
3. Assignment data dependency
4. Variable definition/use dependency
5. Return dependency
6. Function-call node creation
7. Resolvable local function call
8. Unresolved external call
9. If/control dependency
10. Loop/control dependency
11. Reassignment handling
12. Function scope separation
13. JSON serialization
14. Deterministic output
15. Sample repository PDG generation
16. Existing Stage 1 tests
17. Existing Stage 2 tests
18. Existing Stage 3 tests

Use small deterministic Python examples.

Do not rely on randomness.

---

# 15. Important correctness requirement

Do not simply connect every node to every other node.

The graph must contain **meaningful dependency relationships**.

For example:

```python
a = 10
b = 20
c = a + b
return c
```

There should be data relationships involving:

```text
a → c
b → c
c → return
```

but unrelated statements should not automatically be connected.

The purpose of the PDG is to capture program dependence, not merely program order.

---

# 16. Node and edge determinism

The same source code must produce the same:

* node IDs
* node metadata
* edge types
* serialized ordering

Sort nodes/edges before serialization if necessary.

This is important because later Stage 5 will compare PDGs from two commits.

---

# 17. Error handling

Handle:

* invalid Python
* missing file
* empty file
* parser errors

Do not silently construct an incorrect PDG from invalid source.

Return useful errors.

---

# 18. Performance

Keep the implementation suitable for small and medium Python repositories.

Do not prematurely optimize.

Avoid unnecessary repeated parsing.

Reuse the Stage 3 parser.

---

# 19. Quality requirements

Follow these rules:

* Keep code readable.
* Use type hints where useful.
* Use deterministic algorithms.
* Keep PDG construction separate from other stages.
* Reuse Stage 3 data structures.
* Do not duplicate parser logic.
* Do not modify Stage 1/2 behavior unnecessarily.
* Do not fabricate test results.
* Do not claim patent novelty.
* Do not implement future stages.

---

# 20. Completion criteria

Stage 4 is complete only when:

1. Python source can be converted into a PDG.
2. PDG nodes preserve source locations.
3. Data dependencies are represented.
4. Basic control dependencies are represented.
5. Function-call relationships are represented where resolvable.
6. External calls remain represented without invented targets.
7. JSON serialization works.
8. CLI works.
9. Output is deterministic.
10. Tests cover the required cases.
11. All previous Stage 1–3 tests still pass.

At the end, run:

```powershell
python -m pytest -q
```

Also manually run:

```powershell
python -m src.main pdg --file ./examples/sample_repo/calculator.py --json
```

After implementation, report:

* files created/modified
* dependencies added
* PDG design
* node types supported
* edge types supported
* CLI command
* number of tests passed
* any known limitations

Remember:

**Stage 4 = PDG construction only.**

No PDG differencing.
No nondeterminism analysis.
No culprit scoring.
No diff-hunk attribution.
