# Stage 5 Refinement — Semantic PDG Node Matching

We already have Stage 5 of the project implemented and all existing tests pass.

Project:
"PDG-Based Automated Attribution of Test Flakiness to Source-Code Changes"

Do NOT redesign Stage 5 and do NOT implement Stage 6.

## Problem

The current PDG differencing logic sometimes reports a node as `modified_node` when only its source location changed.

For example, if a source statement moves from line 10 to line 11 but its source text, node type, enclosing scope, and semantic meaning remain unchanged, it should NOT be classified as a modified node.

Line and column changes alone must not cause a semantic modification.

## Required refinement

Inspect the existing Stage 5 node matching and modification logic.

Improve matching so that semantic identity is prioritized over source location.

Use this priority when matching nodes:

1. File path
2. Enclosing function/class/scope when available
3. Node type
4. Normalized source text
5. Meaningful semantic metadata
6. Relative AST/context information if already available
7. Line/column only as a final tie-breaker

Do NOT use absolute line number or column as the primary identity of a node.

## Modification rule

After two nodes are matched:

* If only start/end line changed → unchanged
* If only start/end column changed → unchanged
* If only source location changed → unchanged
* If source text changed → modified
* If node type changed → modified
* If meaningful semantic metadata changed → modified
* If the node's semantic structure changed → modified

Preserve the existing output format.

## Important

Do not remove existing functionality.

Do not change PDG edge differencing.

Do not implement nondeterminism detection.

Do not implement culprit scoring.

Do not implement diff-hunk attribution.

Do not add ML, embeddings, LLM APIs, or external services.

Keep the implementation deterministic and local.

## Tests

First inspect the existing Stage 5 tests.

Keep every existing test passing.

Add regression tests for:

1. Same node, same source, different line → unchanged
2. Same node, same source, different column → unchanged
3. Same node, changed source text → modified
4. Same node, changed node type → modified
5. Same semantic node after several lines were inserted before it → unchanged
6. Existing generated node IDs changing between commits must not automatically create modified nodes if the semantic node is unchanged

Run:

python -m pytest -q

Then run the real sample repository comparison:

python -m src.main pdg-diff --repo ./examples/sample_repo --commit-a 6de595a --commit-b ebfe583 --json

Review the output and confirm that harmless location shifts are no longer reported as semantic modifications.

## Implementation style

Make the smallest safe change necessary.

Do not rewrite unrelated Stage 5 code.

Reuse existing helper functions and data structures where possible.

After implementation, report:

* files changed
* matching logic changed
* tests added
* total tests passed
* whether the sample PDG diff became cleaner
* any remaining false `modified_node` cases
