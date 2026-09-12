import json

from src.nondeterminism import CATEGORY_WEIGHTS, analyze_commits, analyze_diff
from src.pdg import build_pdg_from_source
from src.pdg.differ import diff_pdgs


def analysis_for(source: str):
    before = build_pdg_from_source("", "example.py")
    after = build_pdg_from_source(source, "example.py")
    return analyze_diff(diff_pdgs(before, after, "a", "b"))


def categories(analysis):
    return {signal.category for signal in analysis.signals}


def test_detects_thread_and_barrier() -> None:
    analysis = analysis_for("import threading\nbarrier = threading.Barrier(2)\nthread = threading.Thread(target=work)\n")

    assert "concurrency" in categories(analysis)
    assert "synchronization" in categories(analysis)


def test_enclosing_function_is_not_reported_for_child_concurrency() -> None:
    analysis = analysis_for("import threading\ndef worker():\n    threading.Thread(target=run)\n")

    assert "concurrency" in categories(analysis)
    assert not any(
        signal.category == "concurrency" and signal.node_type == "function_definition"
        for signal in analysis.signals
    )


def test_detects_lock_acquire_and_release() -> None:
    analysis = analysis_for("lock = threading.Lock()\nlock.acquire()\nlock.release()\n")

    assert "synchronization" in categories(analysis)


def test_detects_timing_and_randomness() -> None:
    analysis = analysis_for("import random\nimport time\nvalue = random.random()\nnow = time.monotonic_ns()\ntime.sleep(0)\n")

    assert "timing_dependency" in categories(analysis)
    assert "randomness" in categories(analysis)


def test_detects_shared_state_and_ordering() -> None:
    analysis = analysis_for("import threading\nshared = []\ndef worker():\n    shared.append(1)\nthreading.Thread(target=worker)\n")

    assert "shared_mutable_state" in categories(analysis)
    assert "ordering_dependency" in categories(analysis)


def test_unrelated_deterministic_code_is_ignored() -> None:
    analysis = analysis_for("result = 2 + 2\n")

    assert analysis.signals == ()
    assert analysis.overall_score == 0.0
    assert analysis.overall_assessment == "LOW"


def test_unchanged_signal_is_not_reported() -> None:
    source = "import time\nvalue = time.monotonic()\n"
    graph = build_pdg_from_source(source, "example.py")
    analysis = analyze_diff(diff_pdgs(graph, graph, "a", "b"))

    assert analysis.signals == ()


def test_signal_source_metadata_and_evidence() -> None:
    analysis = analysis_for("import time\nvalue = time.sleep(0)\n")
    signal = next(signal for signal in analysis.signals if signal.category == "timing_dependency")

    assert signal.file_path == "example.py"
    assert signal.start_line == 2
    assert signal.source_text == "time.sleep(0)"
    assert signal.evidence
    assert signal.introduced is True


def test_score_is_normalized_and_categories_are_grouped() -> None:
    source = """import threading
import time
shared = []
threading.Thread(target=worker)
threading.Thread(target=worker)
threading.Barrier(2)
shared.append(1)
time.sleep(0)
time.monotonic_ns()
"""
    analysis = analysis_for(source)

    assert 0.0 <= analysis.overall_score <= 1.0
    assert analysis.overall_score == round(sum(CATEGORY_WEIGHTS[category] for category in categories(analysis)) / sum(CATEGORY_WEIGHTS.values()), 6)
    assert len([signal for signal in analysis.signals if signal.category == "concurrency"]) < 3


def test_json_serialization() -> None:
    analysis = analysis_for("import threading\nthreading.Thread(target=worker)\n")

    payload = json.loads(json.dumps(analysis.to_dict()))
    assert payload["signals"][0]["file_path"] == "example.py"
    assert "overall_score" in payload


def test_sample_repository_analysis() -> None:
    analysis = analyze_commits("examples/sample_repo", "6de595a", "ebfe583")
    detected = categories(analysis)

    assert {"concurrency", "synchronization", "shared_mutable_state", "timing_dependency", "ordering_dependency"} <= detected
    assert analysis.overall_assessment == "HIGH"