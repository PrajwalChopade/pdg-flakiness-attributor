"""Stage 10 validation of the existing pipeline on already-cloned repositories."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .attribution import attribute_commits
from .report import build_report, write_reports
from .test_analyzer import ComparisonResult, compare_commits


@dataclass(frozen=True)
class RealWorldValidationResult:
    repository: str
    test: str
    commit_a: str
    commit_b: str
    commit_a_status: str
    commit_b_status: str
    transition: str
    number_of_runs: int
    commit_a_passes: int
    commit_a_failures: int
    commit_b_passes: int
    commit_b_failures: int
    nondeterminism: list[dict[str, Any]]
    top_attributed_changes: list[dict[str, Any]]
    causal_attribution_status: str
    report_path: str | None
    validation_notes: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "repository": self.repository,
            "test": self.test,
            "commit_a": self.commit_a,
            "commit_b": self.commit_b,
            "commit_a_status": self.commit_a_status,
            "commit_b_status": self.commit_b_status,
            "transition": self.transition,
            "number_of_runs": self.number_of_runs,
            "commit_a_passes": self.commit_a_passes,
            "commit_a_failures": self.commit_a_failures,
            "commit_b_passes": self.commit_b_passes,
            "commit_b_failures": self.commit_b_failures,
            "nondeterminism": self.nondeterminism,
            "top_attributed_changes": self.top_attributed_changes,
            "causal_attribution_status": self.causal_attribution_status,
            "report_path": self.report_path,
            "validation_notes": self.validation_notes,
        }


def validate_real_repository(
    repo_path: str | Path,
    commit_a: str,
    commit_b: str,
    test_target: str,
    runs: int,
    timeout_seconds: float = 30.0,
    output_dir: str | Path | None = None,
    top_k: int = 5,
) -> RealWorldValidationResult:
    """Run existing Stage 2, 6, 7, and 8 components against a local clone."""
    path = Path(repo_path).resolve()
    comparison = compare_commits(path, commit_a, commit_b, test_target, runs, timeout_seconds)
    attribution = attribute_commits(path, commit_a, commit_b, top_k=top_k)
    report = build_report(comparison, attribution, related_limit=max(0, top_k - 1))

    report_path: str | None = None
    if output_dir is not None:
        paths = write_reports(report, output_dir, "both")
        report_path = str(paths[0].resolve()) if paths else None

    notes = (
        "Causal attribution is supported only for an observed STABLE_TO_FLAKY transition; "
        "static suspicion and attribution scores are not proof of root cause."
    )
    return RealWorldValidationResult(
        repository=str(path),
        test=test_target,
        commit_a=comparison.commit_a.commit,
        commit_b=comparison.commit_b.commit,
        commit_a_status=comparison.commit_a.status,
        commit_b_status=comparison.commit_b.status,
        transition=comparison.transition,
        number_of_runs=runs,
        commit_a_passes=comparison.commit_a.passes,
        commit_a_failures=comparison.commit_a.failures,
        commit_b_passes=comparison.commit_b.passes,
        commit_b_failures=comparison.commit_b.failures,
        nondeterminism=report["nondeterminism"],
        top_attributed_changes=report["attribution_candidates"][:top_k],
        causal_attribution_status=report["causal_attribution"]["status"],
        report_path=report_path,
        validation_notes=notes,
    )


def run_manifest(
    manifest_path: str | Path,
    selected_case: str | None = None,
    output_dir: str | Path = "validation/results",
    timeout_seconds: float = 30.0,
) -> list[RealWorldValidationResult]:
    """Run cases from a JSON manifest; no repositories are downloaded."""
    manifest_file = Path(manifest_path)
    cases = json.loads(manifest_file.read_text(encoding="utf-8"))
    if isinstance(cases, dict):
        cases = cases.get("cases", [])
    results = []
    for case in cases:
        if selected_case and case["case_id"] != selected_case:
            continue
        result = validate_real_repository(
            case["local_repository_path"],
            case["commit_a"],
            case["commit_b"],
            case["test"],
            case["runs"],
            timeout_seconds,
            Path(output_dir) / case["case_id"],
        )
        Path(output_dir).mkdir(parents=True, exist_ok=True)
        (Path(output_dir) / f"{case['case_id']}.json").write_text(
            json.dumps(result.to_dict(), indent=2), encoding="utf-8"
        )
        results.append(result)
    return results