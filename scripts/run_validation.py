"""Run selected Stage 10 cases from a local validation manifest."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.validation import run_manifest


def main() -> int:
    parser = argparse.ArgumentParser(description="Run real-world validation cases from a local manifest.")
    parser.add_argument("--manifest", default="validation/cases.json")
    parser.add_argument("--case", dest="selected_case")
    parser.add_argument("--output", default="validation/results")
    parser.add_argument("--timeout", type=float, default=30.0)
    args = parser.parse_args()
    results = run_manifest(args.manifest, args.selected_case, args.output, args.timeout)
    print("Case | Repository | Test | Transition | Top Change | Score | Confidence | Attribution")
    for result in results:
        top = result.top_attributed_changes[0] if result.top_attributed_changes else {}
        location = f"{top.get('file_path', '-')}:{top.get('start_line', '-')}"
        print(
            f"{result.repository} | {result.test} | {result.transition} | {location} | "
            f"{top.get('attribution_score', '-')} | {top.get('confidence', '-')} | "
            f"{result.causal_attribution_status}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())