# PDG-Based Automated Attribution of Test Flakiness to Source-Code Changes

## Project Purpose

This project implements a local software engineering research prototype for:

"PDG-Based Automated Attribution of Test Flakiness to Source-Code Changes."

The system investigates a transition where:

* Commit A contains a stable test.
* Commit B contains the same test exhibiting flaky behavior.
* The system analyzes the differences between the two versions.
* Program Dependency Graphs (PDGs) are constructed for the relevant code.
* PDG differences are analyzed.
* Newly introduced dependencies associated with nondeterministic behavior are identified.
* Suspicious dependency changes are mapped back to Git diff hunks.
* Changed hunks are ranked using an explainable culprit score.
* The system produces an attribution report.

## Important Conceptual Boundary

This project is NOT simply a flaky-test detector.

It is NOT simply a tool for identifying which commit is responsible.

The specific technical focus is:

PDG Differencing
→ Nondeterminism-Aware Dependency Analysis
→ Source-Line Mapping
→ Git Diff-Hunk Attribution
→ Ranked Culprit Changes

Do not claim that this mechanism is proven novel or patentable. Use terms such as "proposed approach", "prototype", and "potential contribution".

## Technology Stack

Use:

* Python 3.11+
* GitPython
* Tree-sitter
* NetworkX
* pytest
* NumPy where appropriate
* Standard Python libraries
* JSON and HTML for reports

The system must run locally.

Do NOT introduce cloud APIs, paid APIs, machine learning, LLM APIs, Docker, Kubernetes, or external services unless explicitly requested.

## Development Philosophy

Build the system incrementally.

Never generate the entire project at once.

Before implementing a major module:

1. Explain its purpose.
2. Explain its inputs and outputs.
3. Explain important design decisions.
4. Implement the smallest reliable version.
5. Add tests.
6. Run the tests.
7. Fix errors.
8. Only then proceed to the next stage.

Prefer simple, readable, explainable implementations over unnecessarily complex code.

## Core Architecture

The intended architecture is:

Git Repository
→ Commit Selection
→ Test Execution & Flakiness Analysis
→ PDG Construction for Commit A
→ PDG Construction for Commit B
→ PDG Difference Engine
→ Nondeterminism Risk Analyzer
→ Source-Code Change Mapper
→ Culprit Scoring Engine
→ Ranked Attribution Report

## PDG Requirements

Represent program elements as graph nodes.

Nodes should retain:

* unique identifier
* file path
* source line number
* statement/function information
* source snippet

Edges should retain:

* dependency type
* source node
* destination node

The initial prototype should support:

* data dependencies
* control dependencies where feasible
* function/call dependencies

Do not claim the prototype is a complete compiler-grade PDG.

## PDG Differencing

Compare:

PDG(A)

against:

PDG(B)

Identify:

* newly introduced nodes
* removed nodes
* newly introduced edges
* removed edges
* modified dependency relationships

Prioritize newly introduced dependency relationships in Commit B.

Every important PDG change must remain traceable to source-code locations.

## Nondeterminism Analysis

The initial heuristic categories are:

High risk:

* concurrency
* threading
* shared mutable state
* synchronization/timing

Medium-high risk:

* file I/O
* network I/O

Medium risk:

* external dependencies

Low risk:

* deterministic computation

These are prototype heuristics, not scientifically validated universal weights.

Keep the scoring configurable.

## Git Diff-Hunk Mapping

The system must establish:

PDG change
→ source node/edge
→ source line
→ Git diff
→ changed diff hunk

The final attribution should focus on source-code changes introduced in Commit B.

## Culprit Scoring

The score should be explainable.

Consider:

* dependency relevance
* nondeterminism risk
* relationship to target test
* whether the relevant source line was changed in Commit B

Do not use arbitrary opaque scores.

Store individual score components.

## Testing Requirements

Every major module must have automated tests.

Use small controlled examples before attempting large repositories.

The project should include an example repository where:

Commit A:
stable behavior

Commit B:
introduced nondeterministic behavior

The system should eventually identify the relevant changed hunk.

## Code Quality

Use:

* type hints where useful
* meaningful names
* small functions
* clear module boundaries
* useful error messages
* logging where appropriate
* no unnecessary abstractions

Do not silently swallow exceptions.

## Research Integrity

Do not fabricate experimental results.

Do not claim that an algorithm successfully identifies a culprit unless it has actually been tested.

Do not describe an approximation as a complete PDG.

Keep implementation limitations documented.

## Current Development Rule

Work only on the stage explicitly requested by the user.

Do not automatically implement future stages.
