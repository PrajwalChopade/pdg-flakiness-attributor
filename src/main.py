"""Command-line entry point for Stage 1 Git analysis."""

from __future__ import annotations

import argparse
import json

from .git_analysis import RepositoryAnalysisError, extract_diff_hunks, load_repository
from .parser import parse_file
from .pdg import build_pdg_from_file
from .pdg.builder import PDGConstructionError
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