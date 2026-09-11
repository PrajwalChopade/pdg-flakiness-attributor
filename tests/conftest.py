from pathlib import Path

import pytest
from git import Repo


@pytest.fixture
def git_fixture(tmp_path: Path) -> tuple[Repo, str, str]:
    repo = Repo.init(tmp_path)
    source = tmp_path / "example.py"
    source.write_text("def value():\n    return 1\n", encoding="utf-8")
    repo.index.add([str(source)])
    commit_a = repo.index.commit("stable")
    source.write_text("def value():\n    result = 2\n    return result\n", encoding="utf-8")
    repo.index.add([str(source)])
    commit_b = repo.index.commit("changed")
    return repo, commit_a.hexsha, commit_b.hexsha