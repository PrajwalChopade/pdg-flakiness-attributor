from pathlib import Path

import pytest
from git import Repo

from src.git_analysis import (
    DiffHunk,
    RepositoryAnalysisError,
    changed_files,
    extract_diff,
    extract_diff_hunks,
    load_repository,
    parse_diff_hunks,
    validate_commits,
)


def test_load_repository(git_fixture: tuple[Repo, str, str], tmp_path: Path) -> None:
    repo, _, _ = git_fixture
    assert load_repository(tmp_path).working_tree_dir == repo.working_tree_dir


def test_validate_commits(git_fixture: tuple[Repo, str, str]) -> None:
    repo, commit_a, commit_b = git_fixture
    resolved_a, resolved_b = validate_commits(repo, commit_a, commit_b)
    assert resolved_a.hexsha == commit_a
    assert resolved_b.hexsha == commit_b
    with pytest.raises(RepositoryAnalysisError):
        validate_commits(repo, "missing", commit_b)


def test_changed_files_and_diff_extraction(git_fixture: tuple[Repo, str, str]) -> None:
    repo, commit_a, commit_b = git_fixture
    assert changed_files(repo, commit_a, commit_b) == ["example.py"]
    diffs, resolved_b = extract_diff(repo, commit_a, commit_b)
    assert len(diffs) == 1
    assert resolved_b.hexsha == commit_b
    assert b"result = 2" in diffs[0].diff


def test_parse_diff_hunks_maps_changed_lines() -> None:
    patch = "@@ -1,2 +1,3 @@ def value():\n def value():\n-    return 1\n+    result = 2\n+    return result"
    hunks = parse_diff_hunks(patch, "commit-b", "example.py")
    assert hunks == [
        DiffHunk(
            file_path="example.py",
            old_start_line=1,
            old_line_count=2,
            new_start_line=1,
            new_line_count=3,
            changed_source_text=" def value():\n-    return 1\n+    result = 2\n+    return result",
            commit_b="commit-b",
            old_line_numbers=(2,),
            new_line_numbers=(2, 3),
        )
    ]


def test_parse_diff_hunks_removes_utf8_bom_from_source_text() -> None:
    patch = "@@ -1 +1 @@\n-old()\n+\ufeffnew()"

    hunks = parse_diff_hunks(patch, "commit-b", "example.py")

    assert "\ufeff" not in hunks[0].changed_source_text
    assert hunks[0].changed_source_text == "-old()\n+new()"


def test_extract_diff_hunks(git_fixture: tuple[Repo, str, str]) -> None:
    repo, commit_a, commit_b = git_fixture
    hunks = extract_diff_hunks(repo, commit_a, commit_b)
    assert len(hunks) == 1
    assert hunks[0].file_path == "example.py"
    assert hunks[0].commit_b == commit_b
    assert hunks[0].new_line_numbers == (2, 3)