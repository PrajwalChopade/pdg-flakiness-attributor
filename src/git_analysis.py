"""Git repository and unified-diff analysis for Stage 1."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from git import Commit, Repo
from git.exc import BadName, InvalidGitRepositoryError, NoSuchPathError


class RepositoryAnalysisError(ValueError):
    """Raised when a repository or requested commits cannot be analyzed."""


@dataclass(frozen=True)
class DiffHunk:
    """A source-level change block from Commit A to Commit B."""

    file_path: str
    old_start_line: int
    old_line_count: int
    new_start_line: int
    new_line_count: int
    changed_source_text: str
    commit_b: str
    old_line_numbers: tuple[int, ...] = ()
    new_line_numbers: tuple[int, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable representation."""
        result = asdict(self)
        result["old_line_numbers"] = list(self.old_line_numbers)
        result["new_line_numbers"] = list(self.new_line_numbers)
        return result


_HUNK_HEADER = re.compile(
    r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@(?: .*)?$"
)


def load_repository(repo_path: str | Path) -> Repo:
    """Load a local Git repository or raise a useful analysis error."""
    path = Path(repo_path)
    try:
        return Repo(path)
    except (InvalidGitRepositoryError, NoSuchPathError) as exc:
        raise RepositoryAnalysisError(
            f"Not a valid Git repository: {path}"
        ) from exc


def validate_commits(repo: Repo, commit_a: str, commit_b: str) -> tuple[Commit, Commit]:
    """Resolve both commit references and ensure they identify different commits."""
    try:
        resolved_a = repo.commit(commit_a)
        resolved_b = repo.commit(commit_b)
    except (BadName, ValueError) as exc:
        raise RepositoryAnalysisError(
            f"Could not resolve commits '{commit_a}' and/or '{commit_b}'."
        ) from exc

    if resolved_a.hexsha == resolved_b.hexsha:
        raise RepositoryAnalysisError("Commit A and Commit B must be different commits.")
    return resolved_a, resolved_b


def extract_diff(repo: Repo, commit_a: str, commit_b: str):
    """Return GitPython file diffs from Commit A to Commit B."""
    resolved_a, resolved_b = validate_commits(repo, commit_a, commit_b)
    return resolved_a.diff(resolved_b, create_patch=True), resolved_b


def changed_files(repo: Repo, commit_a: str, commit_b: str) -> list[str]:
    """Return changed paths, using the new path for renames when available."""
    diffs, _ = extract_diff(repo, commit_a, commit_b)
    return [diff.b_path or diff.a_path for diff in diffs]


def _line_mappings(body: list[str], old_start: int, new_start: int) -> tuple[tuple[int, ...], tuple[int, ...]]:
    old_line = old_start
    new_line = new_start
    old_numbers: list[int] = []
    new_numbers: list[int] = []

    for line in body:
        if line.startswith("-"):
            old_numbers.append(old_line)
            old_line += 1
        elif line.startswith("+"):
            new_numbers.append(new_line)
            new_line += 1
        elif line.startswith(" "):
            old_line += 1
            new_line += 1
        elif line.startswith("\\"):
            continue
        else:
            raise RepositoryAnalysisError(f"Malformed diff hunk line: {line!r}")
    return tuple(old_numbers), tuple(new_numbers)


def parse_diff_hunks(patch: str, commit_b: str, file_path: str) -> list[DiffHunk]:
    """Parse unified diff hunks and map changed lines to source line numbers."""
    hunks: list[DiffHunk] = []
    current: re.Match[str] | None = None
    body: list[str] = []

    def finish() -> None:
        if current is None:
            return
        old_start = int(current.group(1))
        old_count = int(current.group(2) or 1)
        new_start = int(current.group(3))
        new_count = int(current.group(4) or 1)
        old_numbers, new_numbers = _line_mappings(body, old_start, new_start)
        hunks.append(
            DiffHunk(
                file_path=file_path,
                old_start_line=old_start,
                old_line_count=old_count,
                new_start_line=new_start,
                new_line_count=new_count,
                changed_source_text="\n".join(body).replace("\ufeff", ""),
                commit_b=commit_b,
                old_line_numbers=old_numbers,
                new_line_numbers=new_numbers,
            )
        )

    for line in patch.splitlines():
        match = _HUNK_HEADER.match(line)
        if match:
            finish()
            current = match
            body = []
        elif current is not None:
            body.append(line)
    finish()
    return hunks


def extract_diff_hunks(repo: Repo, commit_a: str, commit_b: str) -> list[DiffHunk]:
    """Extract all source hunks between two commits."""
    diffs, resolved_b = extract_diff(repo, commit_a, commit_b)
    result: list[DiffHunk] = []
    for diff in diffs:
        if not diff.diff:
            continue
        path = diff.b_path or diff.a_path
        patch = diff.diff.decode("utf-8", errors="replace").replace("\ufeff", "")
        result.extend(parse_diff_hunks(patch, resolved_b.hexsha, path))
    return result