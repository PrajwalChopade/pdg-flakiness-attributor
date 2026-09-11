from pathlib import Path

import pytest
from git import Repo

from src.test_analyzer import (
    FAIL,
    FAILED,
    FLAKY,
    FlakinessAnalysisError,
    PASS,
    STABLE,
    analyze_commit,
    classify_results,
    compare_commits,
    execute_test,
)


@pytest.fixture
def pytest_repo(tmp_path: Path) -> tuple[Repo, str, str]:
    repo = Repo.init(tmp_path)
    target = tmp_path / "test_target.py"
    target.write_text("def test_target():\n    assert True\n", encoding="utf-8")
    repo.index.add([str(target)])
    commit_a = repo.index.commit("stable")
    target.write_text("def test_target():\n    assert True\n\n# commit B\n", encoding="utf-8")
    repo.index.add([str(target)])
    commit_b = repo.index.commit("changed")
    return repo, commit_a.hexsha, commit_b.hexsha


def test_execute_test_records_pass(tmp_path: Path) -> None:
    target = tmp_path / "test_target.py"
    target.write_text("def test_target():\n    assert True\n", encoding="utf-8")

    result = execute_test(tmp_path, "test_target.py::test_target", 1, 10)

    assert result.status == PASS
    assert result.exit_code == 0
    assert result.run_number == 1


def test_execute_test_records_fail(tmp_path: Path) -> None:
    target = tmp_path / "test_target.py"
    target.write_text("def test_target():\n    assert False\n", encoding="utf-8")

    result = execute_test(tmp_path, "test_target.py::test_target", 1, 10)

    assert result.status == FAIL
    assert result.exit_code != 0
    assert result.failure_output


@pytest.mark.parametrize(
    ("statuses", "expected"),
    [
        ([PASS, PASS, PASS, PASS], STABLE),
        ([PASS, FAIL, PASS, FAIL], FLAKY),
        ([FAIL, FAIL, FAIL, FAIL], FAILED),
    ],
)
def test_classify_results(statuses: list[str], expected: str) -> None:
    assert classify_results(statuses) == expected


def test_analyze_commit_reports_failure_rate(tmp_path: Path) -> None:
    repo = Repo.init(tmp_path)
    target = tmp_path / "test_target.py"
    target.write_text("def test_target():\n    assert False\n", encoding="utf-8")
    repo.index.add([str(target)])
    commit = repo.index.commit("failing")

    result = analyze_commit(tmp_path, commit.hexsha, "test_target.py::test_target", 3)

    assert result.status == FAILED
    assert result.total_runs == 3
    assert result.passes == 0
    assert result.failures == 3
    assert result.failure_rate == 1.0


def test_compare_commits_restores_original_head(pytest_repo: tuple[Repo, str, str]) -> None:
    repo, commit_a, commit_b = pytest_repo
    original_head = repo.head.commit.hexsha

    result = compare_commits(tmp_path := Path(repo.working_tree_dir), commit_a, commit_b, "test_target.py::test_target", 2)

    assert result.commit_a.status == STABLE
    assert result.commit_b.status == STABLE
    assert result.transition == "STABLE_TO_STABLE"
    assert repo.head.commit.hexsha == original_head
    assert not repo.head.is_detached


def test_invalid_commit_raises_clear_error(pytest_repo: tuple[Repo, str, str]) -> None:
    repo, _, commit_b = pytest_repo

    with pytest.raises(FlakinessAnalysisError, match="Could not resolve commits"):
        compare_commits(repo.working_tree_dir, "missing", commit_b, "test_target.py::test_target", 1)


def test_invalid_test_target_raises_clear_error(pytest_repo: tuple[Repo, str, str]) -> None:
    repo, commit_a, commit_b = pytest_repo

    with pytest.raises(FlakinessAnalysisError, match="Invalid pytest target"):
        compare_commits(repo.working_tree_dir, commit_a, commit_b, "missing.py::test_missing", 1)


def test_uncommitted_changes_stop_analysis(pytest_repo: tuple[Repo, str, str]) -> None:
    repo, commit_a, commit_b = pytest_repo
    dirty_file = Path(repo.working_tree_dir) / "uncommitted.txt"
    dirty_file.write_text("do not overwrite", encoding="utf-8")

    with pytest.raises(FlakinessAnalysisError, match="uncommitted changes"):
        compare_commits(repo.working_tree_dir, commit_a, commit_b, "test_target.py::test_target", 1)
