---

agent: 'agent'
description: 'Implement Stage 1 Git repository and diff analysis'
-----------------------------------------------------------------

Implement ONLY Stage 1 of the PDG Flakiness Attribution project.

## Goal

Build the Git repository analysis foundation.

The system must accept:

* local repository path
* Commit A
* Commit B

and analyze the changes between the two commits.

## Requirements

Implement:

1. Git repository loading using GitPython.
2. Commit validation.
3. Changed file detection.
4. Git diff extraction.
5. Diff-hunk extraction.
6. Source line mapping for changed hunks.
7. A clean Python data structure representing each diff hunk.

Each hunk should contain at minimum:

* file path
* old start line
* old line count
* new start line
* new line count
* changed source text
* commit B identifier

## CLI

Create a simple command such as:

python -m src.main diff 
--repo ./examples/sample_repo 
--commit-a <commit-a> 
--commit-b <commit-b>

The command should produce readable terminal output.

Also provide JSON output support if practical.

## Tests

Create automated tests for:

* repository loading
* commit validation
* changed-file detection
* diff extraction
* diff-hunk parsing

## Important

Do NOT implement:

* PDG
* Tree-sitter
* flakiness detection
* nondeterminism scoring
* culprit scoring

Those belong to later stages.

After implementation:

1. Run the tests.
2. Fix any errors.
3. Show the final project structure.
4. Explain what was implemented.
5. Give exact commands to run Stage 1.

Do not proceed to Stage 2.
