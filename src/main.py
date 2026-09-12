"""Command-line entry point for Stage 1 Git analysis."""

from __future__ import annotations

import argparse
import json

from .git_analysis import RepositoryAnalysisError, extract_diff_hunks, load_repository
from .parser import parse_file
from .pdg import build_pdg_from_file, diff_commits
from .pdg.builder import PDGConstructionError
from .nondeterminism import analyze_commits
from .attribution import attribute_commits
from .report import generate_report, write_reports
from .validation import validate_real_repository
from .test_analyzer import FlakinessAnalysisError, compare_commits


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Analyze changes between two Git commits.")
    subparsers = parser.add_subparsers(dest="command", required=True)
    diff_parser = subparsers.add_parser("diff", help="extract changed files and diff hunks")
    diff_parser.add_argument("--repo", required=True, help="local Git repository path")
    diff_parser.add_argument("--commit-a", required=True, help="stable/base commit")
    diff_parser.add_argument("--commit-b", required=True, help="changed/target commit")
    diff_parser.add_argument("--json", action="store_true", help="emit JSON output")
    flakiness_parser = subparsers.add_parser("flakiness", help="analyze repeated pytest outcomes")
    flakiness_parser.add_argument("--repo", required=True, help="local Git repository path")
    flakiness_parser.add_argument("--commit-a", required=True, help="stable/base commit")
    flakiness_parser.add_argument("--commit-b", required=True, help="changed/target commit")
    flakiness_parser.add_argument("--test", required=True, dest="test_target", help="pytest target")
    flakiness_parser.add_argument("--runs", required=True, type=int, help="runs per commit")
    flakiness_parser.add_argument("--timeout", type=float, default=30.0, help="seconds per run")
    flakiness_parser.add_argument("--json", action="store_true", help="emit JSON output")
    parse_parser = subparsers.add_parser("parse", help="parse a Python source file")
    parse_parser.add_argument("--file", required=True, dest="file_path", help="Python source file")
    parse_parser.add_argument("--json", action="store_true", help="emit JSON output")
    pdg_parser = subparsers.add_parser("pdg", help="build a Python program dependence graph")
    pdg_parser.add_argument("--file", required=True, dest="file_path", help="Python source file")
    pdg_parser.add_argument("--json", action="store_true", help="emit JSON output")
    pdg_diff_parser = subparsers.add_parser("pdg-diff", help="compare PDGs between two commits")
    pdg_diff_parser.add_argument("--repo", required=True, help="local Git repository path")
    pdg_diff_parser.add_argument("--commit-a", required=True, help="base commit")
    pdg_diff_parser.add_argument("--commit-b", required=True, help="target commit")
    pdg_diff_parser.add_argument("--json", action="store_true", help="emit JSON output")
    nondeterminism_parser = subparsers.add_parser("nondeterminism", help="analyze nondeterminism in changed PDG constructs")
    nondeterminism_parser.add_argument("--repo", required=True, help="local Git repository path")
    nondeterminism_parser.add_argument("--commit-a", required=True, help="base commit")
    nondeterminism_parser.add_argument("--commit-b", required=True, help="target commit")
    nondeterminism_parser.add_argument("--json", action="store_true", help="emit JSON output")
    attribute_parser = subparsers.add_parser("attribute", help="rank changed source regions associated with flakiness")
    attribute_parser.add_argument("--repo", required=True, help="local Git repository path")
    attribute_parser.add_argument("--commit-a", required=True, help="base commit")
    attribute_parser.add_argument("--commit-b", required=True, help="target commit")
    attribute_parser.add_argument("--top-k", type=int, default=10, help="maximum candidates to return")
    attribute_parser.add_argument("--json", action="store_true", help="emit JSON output")
    report_parser = subparsers.add_parser("report", help="generate JSON and/or HTML attribution reports")
    report_parser.add_argument("--repo", required=True, help="local Git repository path")
    report_parser.add_argument("--commit-a", required=True, help="base commit")
    report_parser.add_argument("--commit-b", required=True, help="target commit")
    report_parser.add_argument("--test", required=True, dest="test_target", help="pytest target")
    report_parser.add_argument("--runs", required=True, type=int, help="runs per commit")
    report_parser.add_argument("--timeout", type=float, default=30.0, help="seconds per test run")
    report_parser.add_argument("--format", choices=("json", "html", "both"), default="both", dest="report_format")
    report_parser.add_argument("--output", default="reports", help="output directory or report stem")
    validation_parser = subparsers.add_parser("validate-real", help="validate an existing local repository")
    validation_parser.add_argument("--repo", required=True, help="already-cloned local Git repository")
    validation_parser.add_argument("--commit-a", required=True, help="base commit")
    validation_parser.add_argument("--commit-b", required=True, help="target commit")
    validation_parser.add_argument("--test", required=True, dest="test_target", help="pytest target")
    validation_parser.add_argument("--runs", required=True, type=int, help="runs per commit")
    validation_parser.add_argument("--timeout", type=float, default=30.0, help="seconds per test run")
    validation_parser.add_argument("--output", default="validation/results/manual", help="validation output directory")
    validation_parser.add_argument("--json", action="store_true", help="emit JSON result")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    try:
        if args.command == "parse":
            result = parse_file(args.file_path)
            if args.json:
                print(json.dumps(result.to_dict(), indent=2))
            else:
                print(f"File: {result.file_path}")
                print(f"Syntax errors: {result.has_syntax_errors}")
                for element in result.elements:
                    print(
                        f"{element.node_id} {element.start_line}:{element.start_column}-"
                        f"{element.end_line}:{element.end_column} {element.source_text!r}"
                    )
            return 0
        if args.command == "pdg":
            graph = build_pdg_from_file(args.file_path)
            if args.json:
                print(json.dumps(graph.to_dict(), indent=2))
            else:
                print(f"File: {graph.file_path}")
                print(f"Nodes: {len(graph.nodes)}")
                print(f"Edges: {len(graph.edges)}")
                for edge in graph.edges:
                    print(f"{edge['source']} -{edge['type']}-> {edge['target']}")
            return 0
        if args.command == "pdg-diff":
            result = diff_commits(args.repo, args.commit_a, args.commit_b)
            if args.json:
                print(json.dumps(result.to_dict(), indent=2))
            else:
                print(f"Changes from {result.commit_a} to {result.commit_b}")
                for name in ("added_nodes", "removed_nodes", "modified_nodes", "added_edges", "removed_edges", "modified_edges"):
                    print(f"{name}: {len(getattr(result, name))}")
            return 0
        if args.command == "nondeterminism":
            result = analyze_commits(args.repo, args.commit_a, args.commit_b)
            if args.json:
                print(json.dumps(result.to_dict(), indent=2))
            else:
                print(f"Nondeterminism analysis: {result.commit_b}")
                print(f"Overall score: {result.overall_score:.3f}")
                print(f"Assessment: {result.overall_assessment}")
                for signal in result.signals:
                    print(f"[{signal.category}] {signal.file_path}:{signal.start_line}-{signal.end_line}")
                    print(f"  {signal.evidence}")
            return 0
        if args.command == "attribute":
            result = attribute_commits(args.repo, args.commit_a, args.commit_b, args.top_k)
            if args.json:
                print(json.dumps(result.to_dict(), indent=2))
            else:
                print(f"Flakiness attribution: {result.commit_a} -> {result.commit_b}")
                for candidate in result.candidates:
                    print(f"\n{candidate.rank}. {candidate.file_path}:{candidate.start_line}")
                    print(f"   {candidate.source_text}")
                    print(f"   Score: {candidate.attribution_score:.3f} ({candidate.confidence})")
                    for reason in candidate.reasons:
                        print(f"   - {reason}")
            return 0
        if args.command == "report":
            report = generate_report(
                args.repo,
                args.commit_a,
                args.commit_b,
                args.test_target,
                args.runs,
                args.timeout,
            )
            paths = write_reports(report, args.output, args.report_format)
            for path in paths:
                print(path)
            return 0
        if args.command == "validate-real":
            result = validate_real_repository(
                args.repo,
                args.commit_a,
                args.commit_b,
                args.test_target,
                args.runs,
                args.timeout,
                args.output,
            )
            if args.json:
                print(json.dumps(result.to_dict(), indent=2))
            else:
                print(f"Repository: {result.repository}")
                print(f"Test: {result.test}")
                print(f"Transition: {result.transition}")
                print(f"Causal attribution: {result.causal_attribution_status}")
                print(f"Report: {result.report_path}")
            return 0
        if args.command == "flakiness":
            result = compare_commits(
                args.repo, args.commit_a, args.commit_b, args.test_target, args.runs, args.timeout
            )
            if args.json:
                print(json.dumps(result.to_dict(), indent=2))
            else:
                print(f"Test: {result.test_target}")
                print(f"Commit A: {result.commit_a.commit} -> {result.commit_a.status}")
                print(f"Commit B: {result.commit_b.commit} -> {result.commit_b.status}")
                print(f"Transition: {result.transition}")
            return 0
        repo = load_repository(args.repo)
        hunks = extract_diff_hunks(repo, args.commit_a, args.commit_b)
    except (OSError, PDGConstructionError, RepositoryAnalysisError, FlakinessAnalysisError) as exc:
        print(f"Error: {exc}")
        return 2

    if args.json:
        print(json.dumps([hunk.to_dict() for hunk in hunks], indent=2))
        return 0

    print(f"Changes from {args.commit_a} to {args.commit_b}")
    print(f"Diff hunks: {len(hunks)}")
    for index, hunk in enumerate(hunks, start=1):
        print(f"\n{index}. {hunk.file_path} ({hunk.old_start_line},{hunk.old_line_count} -> {hunk.new_start_line},{hunk.new_line_count})")
        print(hunk.changed_source_text or "(no source lines)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())