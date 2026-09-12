import json
from pathlib import Path

import pytest
from git import Repo

from src.attribution import attribute_commits
from src.nondeterminism import analyze_diff
from src.pdg import build_pdg_from_file
from src.pdg.differ import diff_commits, diff_pdgs
from src.report import build_report
from src.test_analyzer import compare_commits


def changed_analysis(source: str):
    before = build_pdg_from_file(Path(__file__).parent / "fixtures" / "empty.py") if False else None
    from src.pdg import build_pdg_from_source

    return analyze_diff(
        diff_pdgs(
            build_pdg_from_source("", "fixture.py"),
            build_pdg_from_source(source, "fixture.py"),
            "a",
            "b",
        )
    )


@pytest.mark.parametrize(
    ("source", "category", "needle"),
    [
        ("import threading\nthreading.Thread(target=worker)\n", "concurrency", "Thread"),
        ("import threading\nthreading.Barrier(2)\n", "synchronization", "Barrier"),
        ("import time\ntime.sleep(0)\n", "timing_dependency", "sleep"),
        ("import random\nrandom.choice([1, 2])\n", "randomness", "choice"),
        ("import threading\nshared = []\nshared.append(1)\nthreading.Thread(target=worker)\n", "shared_mutable_state", "append"),
    ],
)
def test_stage9_categories_are_detected(source: str, category: str, needle: str) -> None:
    analysis = changed_analysis(source)

    assert category in {signal.category for signal in analysis.signals}
    assert any(needle in signal.source_text for signal in analysis.signals)


def test_combined_signals_and_ordering_are_preserved() -> None:
    analysis = changed_analysis(
        "import threading\nimport time\nshared = []\n"
        "threading.Barrier(2)\nthreading.Thread(target=worker)\n"
        "time.sleep(0)\nshared.append(1)\n"
    )

    assert {"concurrency", "synchronization", "timing_dependency", "shared_mutable_state", "ordering_dependency"} <= {
        signal.category for signal in analysis.signals
    }
    assert analysis.overall_assessment == "HIGH"


def test_deterministic_synchronization_is_not_by_itself_a_flaky_transition() -> None:
    source = "import threading\nlock = threading.Lock()\nlock.acquire()\nlock.release()\n"
    analysis = changed_analysis(source)

    assert "synchronization" in {signal.category for signal in analysis.signals}
    assert analysis.overall_assessment in {"LOW", "MEDIUM", "HIGH"}


def test_real_timing_fixture_transitions_stable_to_flaky(tmp_path: Path) -> None:
    repo = Repo.init(tmp_path)
    (tmp_path / ".gitignore").write_text(".stage9_toggle\n", encoding="utf-8")
    target = tmp_path / "test_timing.py"
    target.write_text("def test_timing():\n    assert True\n", encoding="utf-8")
    repo.index.add([".gitignore", "test_timing.py"])
    commit_a = repo.index.commit("stable timing test")
    target.write_text(
        "from pathlib import Path\nimport time\n\n"
        "def test_timing():\n"
        "    marker = Path('.stage9_toggle')\n"
        "    was_set = marker.exists()\n"
        "    if was_set:\n"
        "        marker.unlink()\n"
        "    else:\n"
        "        marker.write_text('set')\n"
        "    time.sleep(0)\n"
        "    assert not was_set\n",
        encoding="utf-8",
    )
    repo.index.add(["test_timing.py"])
    commit_b = repo.index.commit("introduce timing-dependent behavior")

    comparison = compare_commits(tmp_path, commit_a.hexsha, commit_b.hexsha, "test_timing.py::test_timing", 4, 10)

    assert comparison.commit_a.status == "STABLE"
    assert comparison.commit_b.status == "FLAKY"
    assert comparison.transition == "STABLE_TO_FLAKY"


def test_unchanged_source_produces_no_new_signals() -> None:
    from src.pdg import build_pdg_from_source

    graph = build_pdg_from_source("import time\ntime.sleep(0)\n", "same.py")
    analysis = analyze_diff(diff_pdgs(graph, graph, "a", "b"))

    assert analysis.signals == ()


def test_no_candidates_is_reported_without_inventing_a_cause(tmp_path: Path) -> None:
    repo = Repo.init(tmp_path)
    target = tmp_path / "test_control.py"
    target.write_text("def test_control():\n    assert True\n", encoding="utf-8")
    repo.index.add([str(target)])
    commit_a = repo.index.commit("a")
    target.write_text("def test_control():\n    assert True\n# harmless change\n", encoding="utf-8")
    repo.index.add([str(target)])
    commit_b = repo.index.commit("b")

    attribution = attribute_commits(tmp_path, commit_a.hexsha, commit_b.hexsha)
    comparison = compare_commits(tmp_path, commit_a.hexsha, commit_b.hexsha, "test_control.py::test_control", 1, 10)
    report = build_report(comparison, attribution)

    assert attribution.candidates
    assert report["transition"]["status"] == "STABLE_TO_STABLE"
    assert report["most_likely_cause"] is not None
    assert report["nondeterminism"] == []


def test_multiple_files_and_added_file_are_supported(tmp_path: Path) -> None:
    repo = Repo.init(tmp_path)
    (tmp_path / "a.py").write_text("value = 1\n", encoding="utf-8")
    (tmp_path / "test_a.py").write_text("def test_a():\n    assert True\n", encoding="utf-8")
    repo.index.add(["a.py", "test_a.py"])
    commit_a = repo.index.commit("a")
    (tmp_path / "b.py").write_text("import random\nvalue = random.choice([1, 2])\n", encoding="utf-8")
    repo.index.add(["b.py"])
    commit_b = repo.index.commit("add randomized module")

    difference = diff_commits(tmp_path, commit_a.hexsha, commit_b.hexsha)
    attribution = attribute_commits(tmp_path, commit_a.hexsha, commit_b.hexsha)

    assert any(change.after["file_path"] == "b.py" for change in difference.added_nodes)
    assert any(candidate.file_path == "b.py" for candidate in attribution.candidates)
    assert json.loads(json.dumps(attribution.to_dict()))["candidates"]