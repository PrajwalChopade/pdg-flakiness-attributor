# Stage 3 — Python Source Parser and Intermediate Representation

Implement **Stage 3 only** of the project:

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
* Repository state is safely restored after analysis.

Do not break Stage 1 or Stage 2.

---

# Objective

Build a **Python source-code parser** that converts Python source files into a structured intermediate representation suitable for later PDG construction.

The parser must preserve accurate source-code locations because later stages will need to connect:

**PDG nodes → source lines → Git diff hunks → suspicious code changes**

Do NOT implement PDG construction yet.

Do NOT implement PDG differencing yet.

Do NOT implement nondeterminism scoring yet.

Do NOT implement culprit attribution yet.

---

# Technology

Use:

* Python 3.11+
* Tree-sitter
* tree-sitter-python
* pytest
* standard Python libraries where possible

Add only the required dependencies to `requirements.txt`.

Do not introduce paid APIs, cloud services, LLM APIs, or machine-learning models.

Everything must run locally.

---

# 1. Parser module

Create a clean module for parsing Python source files.

Suggested structure:

src/
parser/
**init**.py
python_parser.py

You may choose a better structure if it fits the existing project, but keep the parser isolated from Stage 1 and Stage 2 logic.

The parser should:

1. Accept Python source text.
2. Parse it using Tree-sitter.
3. Detect syntax errors.
4. Traverse the syntax tree.
5. Extract useful program elements.
6. Preserve source locations.
7. Return a structured intermediate representation.

---

# 2. Intermediate Representation

Create a representation for program elements.

Each extracted element should contain at least:

* node_id
* node_type
* file_path
* start_line
* end_line
* start_column
* end_column
* source_text

Node IDs must be deterministic for the same source file.

Example conceptual representation:

{
"node_id": "calculator.py:assignment:3",
"node_type": "assignment",
"file_path": "calculator.py",
"start_line": 3,
"end_line": 3,
"start_column": 4,
"end_column": 14,
"source_text": "result = a + b"
}

Use a suitable Python representation such as dataclasses.

Keep the representation simple and serializable.

---

# 3. Elements to extract

At minimum, identify:

## Definitions

* functions
* classes

## Statements

* assignments
* return statements
* if statements
* for loops
* while loops
* try statements
* raise statements
* with statements

## Expressions / operations

* function calls
* binary operations
* comparisons

## Names

Where useful, identify variable/name references.

Do not attempt to build complete semantic analysis yet.

The purpose of this stage is to create reliable source-level elements with accurate locations.

---

# 4. Function information

For every Python function, record:

* function name
* start line
* end line
* parameters
* source text

Example:

def calculate(a, b):
result = a + b
return result

Should expose information conceptually similar to:

{
"name": "calculate",
"start_line": 1,
"end_line": 3,
"parameters": ["a", "b"]
}

Nested functions should also be handled.

---

# 5. Variable information

For assignments, identify:

* assigned variable/name
* assignment source location
* source text

Example:

result = a + b

Should identify:

assigned_name = "result"

Also identify useful variable references such as:

return result

and

print(result)

Do not attempt sophisticated data-flow analysis yet.

---

# 6. Function calls

Identify function calls.

For example:

time.sleep(0)

threading.Thread(...)

calculate(a, b)

For each call, record:

* called expression/name
* source location
* source text

Preserve enough information for a future stage to recognize calls related to nondeterminism.

Do not classify calls as nondeterministic in this stage.

---

# 7. Control structures

Extract control-flow-related syntax elements such as:

* if
* for
* while
* try
* with

Record their exact source locations.

For example:

if x > 10:
result = x

should produce an `if_statement` element and an `assignment` element.

Do not construct control-flow edges yet.

---

# 8. Source location accuracy

This is extremely important.

Tree-sitter uses zero-based positions internally.

The external representation should use:

**1-based line numbers**

Columns may remain zero-based or be converted consistently, but document the convention.

For example:

Tree-sitter line 0 → representation line 1.

Write tests specifically checking source-line accuracy.

This information will later be matched against Git diff hunks.

---

# 9. Source text

Every extracted element must preserve its source text.

For example:

Source:

result = a + b

The representation should contain:

"result = a + b"

For multi-line constructs, preserve the complete corresponding source text.

Do not normalize or rewrite the source text.

---

# 10. Syntax errors

The parser should detect malformed Python source.

Do not silently pretend malformed source is valid.

Return a structured parse result containing enough information to determine whether syntax errors occurred.

Add tests for:

* valid Python
* invalid Python
* empty source
* multi-line Python

Do not crash unexpectedly on malformed input.

---

# 11. Parsing repository files

Add functionality to parse a Python file from a repository.

The parser should accept a file path and return the same intermediate representation.

It should work with the existing example repository:

examples/sample_repo/

Do not modify Stage 1 Git analysis behavior.

Do not modify Stage 2 flakiness analysis behavior.

---

# 12. CLI

Add a small CLI command for manually testing the parser.

Use the existing project CLI architecture if one already exists.

Suggested usage:

python -m src.main parse --file ./examples/sample_repo/calculator.py

The command should print a readable structured representation.

Also support:

--json

Example:

python -m src.main parse --file ./examples/sample_repo/calculator.py --json

Output should be valid JSON.

Do not break the existing commands.

---

# 13. Tests

Create comprehensive Stage 3 tests.

At minimum test:

1. Simple function parsing
2. Function parameters
3. Function source location
4. Assignment extraction
5. Return extraction
6. Function-call extraction
7. If statement extraction
8. Loop extraction
9. Class extraction
10. Nested function handling
11. Multi-line source locations
12. Empty source
13. Invalid Python
14. Source-text preservation
15. 1-based line numbering
16. JSON serialization
17. Existing Stage 1 tests still pass
18. Existing Stage 2 tests still pass

Use small deterministic test cases.

Do not depend on randomness.

---

# 14. Test the actual sample repository

The parser should successfully parse the Python source involved in the existing flakiness demonstration.

It should be possible to see elements corresponding to things such as:

* threading
* Barrier
* Thread
* shared variables
* function calls
* sleep
* monotonic time

The parser does NOT need to understand that these are nondeterministic yet.

That classification belongs to a later stage.

---

# 15. Design for later PDG construction

Keep the representation extensible.

Later stages will need to create PDG nodes and edges such as:

* data dependency
* control dependency
* call relationships

Therefore, preserve:

* unique node IDs
* source locations
* source text
* parent/context information where practical
* function/class scope where practical

However:

**Do not create PDG edges in Stage 3.**

---

# 16. Quality requirements

Follow these rules:

* Keep code simple and readable.
* Use type hints where useful.
* Use dataclasses where appropriate.
* Avoid unnecessary abstractions.
* Do not duplicate parsing logic.
* Keep parser logic independent from CLI logic.
* Write tests before considering the stage complete.
* Do not silently change existing Stage 1/Stage 2 behavior.
* Do not fabricate test results.
* Do not claim patent novelty.
* Do not add features belonging to later stages.

---

# 17. Completion criteria

Stage 3 is complete only when:

1. Tree-sitter successfully parses Python source.
2. A structured intermediate representation is produced.
3. Functions, classes, assignments, returns, calls and major control structures are extracted.
4. Every extracted element has accurate source locations.
5. Source text is preserved.
6. Syntax errors are detectable.
7. JSON output works.
8. The parser CLI works.
9. Tests cover the required cases.
10. All Stage 1 and Stage 2 tests still pass.

At the end, run:

python -m pytest -q

Do not proceed to Stage 4.

After implementation, report:

* files created/modified
* dependencies added
* parser design
* CLI command
* number of tests passed
* any limitations

Remember:

**Stage 3 = Python source parsing + intermediate representation only.**

No PDG construction.
No PDG differencing.
No nondeterminism scoring.
No culprit attribution.
