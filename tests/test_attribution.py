import json
from pathlib import Path
import subprocess
import sys
from dataclasses import replace

from git import Repo

from src.attribution import ATTRIBUTION_WEIGHTS, attribute_commits, attribute_diff
from src.nondeterminism import analyze_diff
from src.pdg import build_pdg_from_source
from src.pdg.differ import diff_pdgs


def make_analysis(before: str, after: str, file_path: str = "example.py"):
    graph_a = build_pdg_from_source(before, file_path)
    graph_b = build_pdg_from_source(after, file_path)
    diff = diff_pdgs(graph_a, graph_b, "a", "b")
    return diff, analyze_diff(diff)


def test_direct_signal_overlap_is_strong_and_preserves_hunk() -> None:
    diff, analysis = make_analysis("value = 1\n", "import time\nvalue = time.sleep(0)\n")
    from src.git_analysis import DiffHunk

    result = attribute_diff(
        diff,
        [DiffHunk("example.py", 1, 1, 1, 2, "+import time\n+value = time.sleep(0)", "b", (1, 2), (1, 2))],
        analysis,
    )

    assert result.candidates
    candidate = next(candidate for candidate in result.candidates if candidate.start_line == 2)
    assert candidate.attribution_score > ATTRIBUTION_WEIGHTS["diff_overlap"]
    assert candidate.diff_hunk["file_path"] == "example.py"
    assert candidate.nondeterminism_signals


def test_unrelated_changed_line_scores_lower_than_signal_line() -> None:
    diff, analysis = make_analysis("value = 1\n", "value = time.sleep(0)\nother = 2\n")
    from src.git_analysis import DiffHunk

    result = attribute_diff(
        diff,
        [DiffHunk("example.py", 1, 1, 1, 2, "+value = time.sleep(0)\n+other = 2", "b", (1,), (1, 2))],
        analysis,
    )
    candidates = {candidate.start_line: candidate for candidate in result.candidates}

    assert candidates[1].attribution_score > candidates[2].attribution_score


def test_pdg_evidence_and_signal_reasons_are_recorded() -> None:
    diff, analysis = make_analysis("value = 1\n", "value = time.sleep(0)\n")
    from src.git_analysis import DiffHunk

    result = attribute_diff(
        diff,
        [DiffHunk("example.py", 1, 1, 1, 1, "+value = time.sleep(0)", "b", (1,), (1,))],
        analysis,
    )
    candidate = result.candidates[0]

    assert candidate.pdg_evidence
    assert candidate.reasons
    assert any("timing_dependency" in reason for reason in candidate.reasons)


def test_candidate_scores_are_normalized_and_ranking_is_deterministic() -> None:
    diff, analysis = make_analysis("value = 1\n", "import threading\nthreading.Thread(target=worker)\n")
    from src.git_analysis import DiffHunk

    hunks = [DiffHunk("example.py", 1, 1, 1, 2, "+import threading\n+threading.Thread(target=worker)", "b", (1,), (1, 2))]
    first = attribute_diff(diff, hunks, analysis)
    second = attribute_diff(diff, hunks, analysis)

    assert first.to_dict() == second.to_dict()
    assert all(0.0 <= candidate.attribution_score <= 1.0 for candidate in first.candidates)
    assert [candidate.rank for candidate in first.candidates] == list(range(1, len(first.candidates) + 1))


def test_duplicate_pdg_evidence_is_grouped_before_scoring() -> None:
    diff, analysis = make_analysis("value = 1\n", "value = time.sleep(0)\n")
    duplicated = replace(diff, added_nodes=diff.added_nodes + diff.added_nodes)
    from src.git_analysis import DiffHunk

    result = attribute_diff(
        duplicated,
        [DiffHunk("example.py", 1, 1, 1, 1, "+value = time.sleep(0)", "b", (1,), (1,))],
        analysis,
    )

    evidence = result.candidates[0].pdg_evidence
    grouped_evidence = result.candidates[0].grouped_pdg_evidence
    assert len(evidence) > len(grouped_evidence)
    assert len(grouped_evidence) == 1
    assert grouped_evidence[0]["kind"] == "source_construct"
    assert grouped_evidence[0]["record_count"] == len(evidence)
    assert len(result.candidates[0].to_dict()["pdg_evidence"]) == len(evidence)


def test_pdgevidence_density_does_not_change_construct_score() -> None:
    diff, analysis = make_analysis("value = 1\n", "value = time.sleep(0)\n")
    duplicated = replace(diff, added_nodes=diff.added_nodes * 10)
    from src.git_analysis import DiffHunk

    hunk = DiffHunk("example.py", 1, 1, 1, 1, "+value = time.sleep(0)", "b", (1,), (1,))
    single = attribute_diff(diff, [hunk], analysis)
    dense = attribute_diff(duplicated, [hunk], analysis)

    assert dense.candidates[0].attribution_score == single.candidates[0].attribution_score
    assert dense.candidates[0].grouped_pdg_evidence[0]["record_count"] > single.candidates[0].grouped_pdg_evidence[0]["record_count"]


def test_candidates_are_sorted_by_final_score_descending() -> None:
    diff, analysis = make_analysis("value = 1\n", "value = time.sleep(0)\nother = 2\n")
    from src.git_analysis import DiffHunk

    result = attribute_diff(
        diff,
        [DiffHunk("example.py", 1, 1, 1, 2, "+value = time.sleep(0)\n+other = 2", "b", (1,), (1, 2))],
        analysis,
    )
    scores = [candidate.attribution_score for candidate in result.candidates]

    assert scores == sorted(scores, reverse=True)
    assert all(candidate.rank == index for index, candidate in enumerate(result.candidates, 1))


def test_multiple_direct_signal_categories_outweigh_one_related_signal() -> None:
    diff, analysis = make_analysis(
        "value = 1\n",
        "import threading\nimport time\nthreading.Thread(target=worker)\ntime.sleep(0)\n",
    )
    from src.git_analysis import DiffHunk

    result = attribute_diff(
        diff,
        [DiffHunk("example.py", 1, 1, 1, 4, "+import threading\n+import time\n+threading.Thread(target=worker)\n+time.sleep(0)", "b", (1,), (1, 2, 3, 4))],
        analysis,
    )
    thread_candidate = next(candidate for candidate in result.candidates if candidate.start_line == 3)
    timing_candidate = next(candidate for candidate in result.candidates if candidate.start_line == 4)

    assert timing_candidate.attribution_score > thread_candidate.attribution_score


def test_ranking_uses_confidence_then_location_for_ties() -> None:
    diff, analysis = make_analysis("value = 1\n", "first = 2\nsecond = 3\n")
    from src.git_analysis import DiffHunk

    result = attribute_diff(
        diff,
        [DiffHunk("example.py", 1, 1, 1, 2, "+first = 2\n+second = 3", "b", (1,), (1, 2))],
        analysis,
    )

    assert [(candidate.file_path, candidate.start_line, candidate.end_line) for candidate in result.candidates] == [
        ("example.py", 1, 1),
        ("example.py", 2, 2),
    ]


def test_large_hunk_uses_exact_changed_lines_for_overlap() -> None:
    diff, analysis = make_analysis(
        "value = 1\n",
        "header = 1\ncontext = 2\nvalue = time.sleep(0)\ncontext = 3\nother = 4\n",
    )
    from src.git_analysis import DiffHunk

    result = attribute_diff(
        diff,
        [
            DiffHunk(
                "example.py",
                1,
                1,
                1,
                5,
                "+header = 1\n context = 2\n+value = time.sleep(0)\n context = 3\n+other = 4",
                "b",
                (1,),
                (1, 3, 5),
            )
        ],
        analysis,
    )
    candidates = {candidate.start_line: candidate for candidate in result.candidates}

    assert candidates[3].nondeterminism_signals
    assert candidates[3].attribution_score > candidates[5].attribution_score


def test_control_change_does_not_outrank_direct_nondeterministic_change() -> None:
    diff, analysis = make_analysis("value = 1\n", "value = time.sleep(0)\nresult = 2 + 2\n")
    from src.git_analysis import DiffHunk

    result = attribute_diff(
        diff,
        [DiffHunk("example.py", 1, 1, 1, 2, "+value = time.sleep(0)\n+result = 2 + 2", "b", (1,), (1, 2))],
        analysis,
    )

    assert result.candidates[0].start_line == 1
    assert result.candidates[0].nondeterminism_signals


def test_commit_integration_and_json_output(tmp_path: Path) -> None:
    repo = Repo.init(tmp_path)
    source = tmp_path / "test_sample.py"
    source.write_text("value = 1\n", encoding="utf-8")
    repo.index.add([str(source)])
    commit_a = repo.index.commit("stable")
    source.write_text("import time\nvalue = time.sleep(0)\n", encoding="utf-8")
    repo.index.add([str(source)])
    commit_b = repo.index.commit("timing")

    result = attribute_commits(tmp_path, commit_a.hexsha, commit_b.hexsha)
    payload = json.loads(json.dumps(result.to_dict()))

    assert payload["commit_a"] == commit_a.hexsha
    assert payload["candidates"]
    assert result.candidates[0].diff_hunk["file_path"] == "test_sample.py"


def test_sample_repository_produces_ranked_candidates() -> None:
    result = attribute_commits("examples/sample_repo", "6de595a", "ebfe583", top_k=5)

    assert result.candidates
    assert result.candidates[0].rank == 1
    assert result.candidates[0].attribution_score >= result.candidates[-1].attribution_score
    assert any(candidate.nondeterminism_signals for candidate in result.candidates)


def test_attribute_cli_returns_json() -> None:
    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "src.main",
            "attribute",
            "--repo",
            "examples/sample_repo",
            "--commit-a",
            "6de595a",
            "--commit-b",
            "ebfe583",
            "--top-k",
            "2",
            "--json",
        ],
        capture_output=True,
        text=True,
        check=False,
    )

    assert completed.returncode == 0
    payload = json.loads(completed.stdout)
    assert len(payload["candidates"]) == 2
    assert payload["candidates"][0]["rank"] == 1