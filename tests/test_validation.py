import json
from pathlib import Path

import pytest
from git import Repo

from src.test_analyzer import FlakinessAnalysisError
from src.validation import run_manifest, validate_real_repository


@pytest.fixture
def validation_repo(tmp_path: Path) -> tuple[Repo, str, str]:
    repo = Repo.init(tmp_path)
    (tmp_path / ".gitignore").write_text(".toggle\n", encoding="utf-8")
    target = tmp_path / "test_example.py"
    target.write_text("def test_value():\n    assert True\n", encoding="utf-8")
    repo.index.add([".gitignore", "test_example.py"])
    commit_a = repo.index.commit("stable")
    target.write_text("def test_value():\n    assert True\n# changed\n", encoding="utf-8")
    repo.index.add(["test_example.py"])
    commit_b = repo.index.commit("changed")
    return repo, commit_a.hexsha, commit_b.hexsha


def test_valid_validation_result_and_restoration(validation_repo: tuple[Repo, str, str], tmp_path: Path) -> None:
    repo, commit_a, commit_b = validation_repo
    original = repo.head.commit.hexsha

    result = validate_real_repository(repo.working_tree_dir, commit_a, commit_b, "test_example.py::test_value", 1, 10, tmp_path / "reports")

    assert result.repository == str(Path(repo.working_tree_dir).resolve())
    assert result.transition == "STABLE_TO_STABLE"
    assert result.causal_attribution_status == "NOT_ESTABLISHED"
    assert result.report_path is not None
    assert Path(result.report_path).exists()
    assert repo.head.commit.hexsha == original


def test_invalid_repository_and_commit(validation_repo: tuple[Repo, str, str], tmp_path: Path) -> None:
    repo, _, commit_b = validation_repo

    with pytest.raises((ValueError, FlakinessAnalysisError)):
        validate_real_repository(tmp_path / "missing", "a", "b", "test.py::test", 1)
    with pytest.raises(FlakinessAnalysisError):
        validate_real_repository(repo.working_tree_dir, "missing", commit_b, "test_example.py::test_value", 1)


def test_invalid_test_target(validation_repo: tuple[Repo, str, str]) -> None:
    repo, commit_a, commit_b = validation_repo

    with pytest.raises(FlakinessAnalysisError, match="Invalid pytest target"):
        validate_real_repository(repo.working_tree_dir, commit_a, commit_b, "missing.py::test_missing", 1)


def test_dirty_repository_is_rejected(validation_repo: tuple[Repo, str, str]) -> None:
    repo, commit_a, commit_b = validation_repo
    (Path(repo.working_tree_dir) / "dirty.txt").write_text("uncommitted", encoding="utf-8")

    with pytest.raises(FlakinessAnalysisError, match="uncommitted changes"):
        validate_real_repository(repo.working_tree_dir, commit_a, commit_b, "test_example.py::test_value", 1)


def test_result_is_json_serializable(validation_repo: tuple[Repo, str, str]) -> None:
    repo, commit_a, commit_b = validation_repo

    result = validate_real_repository(repo.working_tree_dir, commit_a, commit_b, "test_example.py::test_value", 1)
    payload = json.loads(json.dumps(result.to_dict()))

    assert payload["commit_a_status"] == "STABLE"
    assert "validation_notes" in payload


def test_manifest_runner_and_inconclusive_case(tmp_path: Path, validation_repo: tuple[Repo, str, str]) -> None:
    repo, commit_a, commit_b = validation_repo
    manifest = tmp_path.parent / "stage10-cases.json"
    manifest.write_text(
        json.dumps({"cases": [{"case_id": "local", "local_repository_path": repo.working_tree_dir, "commit_a": commit_a, "commit_b": commit_b, "test": "test_example.py::test_value", "runs": 1}]}),
        encoding="utf-8",
    )

    output_dir = tmp_path.parent / "stage10-results"
    results = run_manifest(manifest, output_dir=output_dir)

    assert len(results) == 1
    assert (output_dir / "local.json").exists()
    assert results[0].causal_attribution_status == "NOT_ESTABLISHED"