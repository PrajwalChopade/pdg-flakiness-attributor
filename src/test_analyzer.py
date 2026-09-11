"""Repeated pytest execution and flakiness classification for Stage 2."""

from __future__ import annotations

import subprocess
import sys
import time
from dataclasses import asdict, dataclass
import os
from pathlib import Path
from typing import Iterable

from git import Repo
from git.exc import BadName

from .git_analysis import RepositoryAnalysisError, load_repository, validate_commits

PASS = "PASS"
FAIL = "FAIL"
STABLE = "STABLE"
FLAKY = "FLAKY"
FAILED = "FAILED"


class FlakinessAnalysisError(ValueError):
    """Raised when test execution cannot be performed safely."""


@dataclass(frozen=True)
class TestRun:
    run_number: int
    status: str
    exit_code: int
    duration_seconds: float
    failure_output: str | None = None
    __test__ = False

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True)
class CommitAnalysis:
    commit: str
    status: str
    total_runs: int
    passes: int
    failures: int
    failure_rate: float
    runs: tuple[TestRun, ...]

    def to_dict(self) -> dict[str, object]:
        result = asdict(self)
        result["runs"] = [run.to_dict() for run in self.runs]
        return result


@dataclass(frozen=True)
class ComparisonResult:
    commit_a: CommitAnalysis
    commit_b: CommitAnalysis
    transition: str
    test_target: str

    def to_dict(self) -> dict[str, object]:
        return {
            "commit_a": self.commit_a.to_dict(),
            "commit_b": self.commit_b.to_dict(),
            "transition": self.transition,
            "test_target": self.test_target,
        }


def classify_results(statuses: Iterable[str]) -> str:
    """Classify repeated outcomes using the Stage 2 prototype rule."""
    outcomes = list(statuses)
    if not outcomes:
        raise FlakinessAnalysisError("At least one test execution is required.")
    if all(status == PASS for status in outcomes):
        return STABLE
    if all(status == FAIL for status in outcomes):
        return FAILED
    if PASS in outcomes and FAIL in outcomes:
        return FLAKY
    raise FlakinessAnalysisError(f"Unknown test status: {outcomes!r}")


def execute_test(
    repo_path: str | Path,
    test_target: str,
    run_number: int,
    timeout_seconds: float,
) -> TestRun:
    """Execute one pytest target in a repository subprocess."""
    started = time.monotonic()
    command = [sys.executable, "-m", "pytest", test_target, "-q", "-p", "no:cacheprovider"]
    environment = os.environ.copy()
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    try:
        completed = subprocess.run(
            command,
            cwd=repo_path,
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            check=False,
            env=environment,
        )
        output = (completed.stdout + completed.stderr).strip()
        return TestRun(
            run_number=run_number,
            status=PASS if completed.returncode == 0 else FAIL,
            exit_code=completed.returncode,
            duration_seconds=time.monotonic() - started,
            failure_output=None if completed.returncode == 0 else output,
        )
    except FileNotFoundError as exc:
        raise FlakinessAnalysisError("Python or pytest could not be executed.") from exc
    except subprocess.TimeoutExpired as exc:
        return TestRun(
            run_number=run_number,
            status=FAIL,
            exit_code=-1,
            duration_seconds=time.monotonic() - started,
            failure_output=f"Test execution timed out after {timeout_seconds} seconds.",
        )


def _validate_test_target(repo_path: Path, test_target: str, timeout_seconds: float) -> None:
    command = [
        sys.executable,
        "-m",
        "pytest",
        "--collect-only",
        "-q",
        "-p",
        "no:cacheprovider",
        test_target,
    ]
    environment = os.environ.copy()
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    try:
        completed = subprocess.run(
            command,
            cwd=repo_path,
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            check=False,
            env=environment,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired) as exc:
        raise FlakinessAnalysisError(
            f"Could not validate pytest target '{test_target}'."
        ) from exc
    if completed.returncode != 0:
        output = (completed.stdout + completed.stderr).strip()
        raise FlakinessAnalysisError(
            f"Invalid pytest target '{test_target}': {output or 'collection failed'}"
        )


def analyze_commit(
    repo_path: str | Path,
    commit: str,
    test_target: str,
    runs: int,
    timeout_seconds: float = 30.0,
) -> CommitAnalysis:
    """Check out one commit, validate the target, and run it repeatedly."""
    if runs < 1:
        raise FlakinessAnalysisError("runs must be at least 1.")
    if timeout_seconds <= 0:
        raise FlakinessAnalysisError("timeout_seconds must be positive.")

    repo = load_repository(repo_path)
    try:
        target_commit = repo.commit(commit)
    except (BadName, ValueError) as exc:
        raise FlakinessAnalysisError(f"Could not resolve commit '{commit}'.") from exc
    if repo.is_dirty(untracked_files=True):
        raise FlakinessAnalysisError(
            "Repository has uncommitted changes; analysis stopped to protect the working tree."
        )

    original_sha = repo.head.commit.hexsha
    original_branch = None if repo.head.is_detached else repo.active_branch.name
    try:
        repo.git.checkout(target_commit.hexsha)
        repo_path = Path(repo.working_tree_dir or repo_path)
        _validate_test_target(repo_path, test_target, timeout_seconds)
        test_runs = tuple(
            execute_test(repo_path, test_target, run_number, timeout_seconds)
            for run_number in range(1, runs + 1)
        )
    except FlakinessAnalysisError:
        raise
    except Exception as exc:
        raise FlakinessAnalysisError(
            f"Could not analyze commit '{target_commit.hexsha}': {exc}"
        ) from exc
    finally:
        if original_branch is None:
            repo.git.checkout(original_sha)
        else:
            repo.git.checkout(original_branch)

    passes = sum(run.status == PASS for run in test_runs)
    failures = len(test_runs) - passes
    return CommitAnalysis(
        commit=target_commit.hexsha,
        status=classify_results(run.status for run in test_runs),
        total_runs=len(test_runs),
        passes=passes,
        failures=failures,
        failure_rate=failures / len(test_runs),
        runs=test_runs,
    )


def compare_commits(
    repo_path: str | Path,
    commit_a: str,
    commit_b: str,
    test_target: str,
    runs: int,
    timeout_seconds: float = 30.0,
) -> ComparisonResult:
    """Analyze Commit A and Commit B while preserving the original repository state."""
    repo = load_repository(repo_path)
    try:
        resolved_a, resolved_b = validate_commits(repo, commit_a, commit_b)
    except RepositoryAnalysisError as exc:
        raise FlakinessAnalysisError(str(exc)) from exc
    if repo.is_dirty(untracked_files=True):
        raise FlakinessAnalysisError(
            "Repository has uncommitted changes; analysis stopped to protect the working tree."
        )

    original_sha = repo.head.commit.hexsha
    original_branch = None if repo.head.is_detached else repo.active_branch.name
    try:
        analysis_a = analyze_commit(repo_path, resolved_a.hexsha, test_target, runs, timeout_seconds)
        analysis_b = analyze_commit(repo_path, resolved_b.hexsha, test_target, runs, timeout_seconds)
    finally:
        if original_branch is None:
            repo.git.checkout(original_sha)
        else:
            repo.git.checkout(original_branch)

    transition = f"{analysis_a.status}_TO_{analysis_b.status}"
    return ComparisonResult(analysis_a, analysis_b, transition, test_target)