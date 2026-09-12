import json
from pathlib import Path
import subprocess
import sys

from git import Repo

from src.attribution import attribute_commits
from src.report import build_report, generate_report, render_html_report, render_json_report, write_reports
from src.test_analyzer import CommitAnalysis, ComparisonResult, TestRun


def comparison(status_a: str = "STABLE", status_b: str = "FLAKY") -> ComparisonResult:
    run_a = TestRun(1, "PASS", 0, 0.01)
    run_b = TestRun(1, "PASS", 0, 0.01)
    analysis_a = CommitAnalysis("a", status_a, 1, 1 if status_a == "STABLE" else 0, 0 if status_a == "STABLE" else 1, 0.0 if status_a == "STABLE" else 1.0, (run_a,))
    analysis_b = CommitAnalysis("b", status_b, 1, 1 if status_b == "STABLE" else 0, 0 if status_b == "STABLE" else 1, 0.0 if status_b == "STABLE" else 1.0, (run_b,))
    return ComparisonResult(analysis_a, analysis_b, f"{status_a}_TO_{status_b}", "test_example.py::test_value")


def test_json_report_contains_top_candidate_and_evidence(tmp_path: Path) -> None:
    repo = Repo.init(tmp_path)
    source = tmp_path / "module.py"
    source.write_text("value = 1\n", encoding="utf-8")
    repo.index.add([str(source)])
    commit_a = repo.index.commit("a")
    source.write_text("value = 2\n", encoding="utf-8")
    repo.index.add([str(source)])
    commit_b = repo.index.commit("b")
    attribution = attribute_commits(tmp_path, commit_a.hexsha, commit_b.hexsha)

    report = build_report(comparison(), attribution)
    payload = json.loads(render_json_report(report))

    assert payload["report_version"] == "1.0"
    assert payload["most_likely_cause"]["file_path"] == "module.py"
    assert payload["most_likely_cause"]["diff_hunk"]
    assert payload["most_likely_cause"]["pdg_evidence"]


def test_html_report_escapes_repository_content() -> None:
    report = {
        "report_version": "1.0",
        "test": {"name": "test_<script>", "commit_a": "a&", "commit_b": "b\""},
        "transition": {"from": "STABLE", "to": "FLAKY", "status": "STABLE_TO_FLAKY"},
        "most_likely_cause": {"file_path": "x<&.py", "start_line": 1, "end_line": 1, "source_text": "<script>alert(1)</script>", "attribution_score": 0.8, "confidence": "HIGH", "grouped_pdg_evidence": [], "diff_hunk": {}},
        "nondeterminism": [],
        "explanation": "safe < explanation",
        "related_suspicious_changes": [],
        "attribution_candidates": [],
    }

    output = render_html_report(report)

    assert "<script>alert(1)</script>" not in output
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in output
    assert "x&lt;&amp;.py" in output


def test_empty_and_non_flaky_transitions_are_reported() -> None:
    empty_attribution = type("EmptyAttribution", (), {"candidates": (), "commit_a": "a", "commit_b": "b"})()

    stable_report = build_report(comparison("STABLE", "STABLE"), empty_attribution)
    failed_report = build_report(comparison("FAILED", "FAILED"), empty_attribution)

    assert stable_report["most_likely_cause"] is None
    assert stable_report["transition"]["status"] == "STABLE_TO_STABLE"
    assert "does not establish" in failed_report["explanation"]


def test_causal_attribution_supported_only_for_stable_to_flaky() -> None:
    empty_attribution = type("EmptyAttribution", (), {"candidates": (), "commit_a": "a", "commit_b": "b"})()

    supported = build_report(comparison("STABLE", "FLAKY"), empty_attribution)
    stable = build_report(comparison("STABLE", "STABLE"), empty_attribution)
    recovered = build_report(comparison("FLAKY", "STABLE"), empty_attribution)
    failed = build_report(comparison("FAILED", "FAILED"), empty_attribution)

    assert supported["causal_attribution"]["status"] == "SUPPORTED"
    assert supported["static_suspicion_label"] == "Most Likely Source Change"
    assert stable["causal_attribution"]["status"] == "NOT_ESTABLISHED"
    assert recovered["causal_attribution"]["status"] == "NOT_ESTABLISHED"
    assert failed["causal_attribution"]["status"] == "NOT_ESTABLISHED"
    assert stable["static_suspicion_label"] == "Most Suspicious Source Change (Static Analysis)"


def test_non_flaky_html_uses_static_suspicion_and_causal_warning() -> None:
    empty_attribution = type("EmptyAttribution", (), {"candidates": (), "commit_a": "a", "commit_b": "b"})()
    report = build_report(comparison("STABLE", "STABLE"), empty_attribution)

    html = render_html_report(report)

    assert "Most Suspicious Source Change (Static Analysis)" in html
    assert "Causal Attribution" in html
    assert "NOT_ESTABLISHED" in html
    assert "does not establish" in html


def test_output_files_are_created(tmp_path: Path) -> None:
    report = build_report(comparison(), type("EmptyAttribution", (), {"candidates": (), "commit_a": "a", "commit_b": "b"})())

    paths = write_reports(report, tmp_path, "both")

    assert {path.suffix for path in paths} == {".json", ".html"}
    assert all(path.exists() for path in paths)


def test_generate_report_runs_existing_pipeline(tmp_path: Path) -> None:
    repo = Repo.init(tmp_path)
    source = tmp_path / "test_example.py"
    source.write_text("def test_value():\n    assert True\n", encoding="utf-8")
    repo.index.add([str(source)])
    commit_a = repo.index.commit("a")
    source.write_text("def test_value():\n    assert True\n# changed\n", encoding="utf-8")
    repo.index.add([str(source)])
    commit_b = repo.index.commit("b")

    report = generate_report(tmp_path, commit_a.hexsha, commit_b.hexsha, "test_example.py::test_value", 1, 10)

    assert report["test"]["name"] == "test_example.py::test_value"
    assert report["transition"]["status"] == "STABLE_TO_STABLE"


def test_report_cli_writes_requested_formats(tmp_path: Path) -> None:
    repo = Repo.init(tmp_path / "repo")
    source = tmp_path / "repo" / "test_example.py"
    source.write_text("def test_value():\n    assert True\n", encoding="utf-8")
    repo.index.add([str(source)])
    commit_a = repo.index.commit("a")
    source.write_text("def test_value():\n    assert True\n# changed\n", encoding="utf-8")
    repo.index.add([str(source)])
    commit_b = repo.index.commit("b")
    output = tmp_path / "output"

    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "src.main",
            "report",
            "--repo",
            str(repo.working_tree_dir),
            "--commit-a",
            commit_a.hexsha,
            "--commit-b",
            commit_b.hexsha,
            "--test",
            "test_example.py::test_value",
            "--runs",
            "1",
            "--format",
            "both",
            "--output",
            str(output),
        ],
        capture_output=True,
        text=True,
        check=False,
    )

    assert completed.returncode == 0
    assert (output / "flakiness-attribution.json").exists()
    assert (output / "flakiness-attribution.html").exists()