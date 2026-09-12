"""Stage 6 nondeterminism signal detection and explainable scoring."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Iterable

from .git_analysis import RepositoryAnalysisError
from .pdg.differ import PDGDiff, diff_commits


CATEGORY_WEIGHTS = {
    "concurrency": 0.95,
    "synchronization": 0.80,
    "shared_mutable_state": 0.90,
    "timing_dependency": 0.90,
    "randomness": 0.90,
    "ordering_dependency": 0.95,
}
ASSESSMENT_THRESHOLDS = ((0.67, "HIGH"), (0.34, "MEDIUM"), (0.0, "LOW"))


@dataclass(frozen=True)
class NondeterminismSignal:
    category: str
    score: float
    file_path: str
    start_line: int
    end_line: int
    start_column: int
    end_column: int
    source_text: str
    node_type: str
    evidence: str
    introduced: bool

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class NondeterminismAnalysis:
    commit_a: str
    commit_b: str
    overall_score: float
    overall_assessment: str
    signals: tuple[NondeterminismSignal, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "commit_a": self.commit_a,
            "commit_b": self.commit_b,
            "overall_score": self.overall_score,
            "overall_assessment": self.overall_assessment,
            "signals": [signal.to_dict() for signal in self.signals],
        }


def _node(change: Any) -> dict[str, Any] | None:
    return change.after if change.after is not None else None


def _text(node: dict[str, Any]) -> str:
    return node.get("source_text", "")


def _changed_nodes(diff: PDGDiff) -> list[tuple[dict[str, Any], bool]]:
    nodes: list[tuple[dict[str, Any], bool]] = []
    nodes.extend((change.after, True) for change in diff.added_nodes if change.after is not None)
    nodes.extend((change.after, False) for change in diff.modified_nodes if change.after is not None)
    return nodes


def _make_signal(node: dict[str, Any], category: str, evidence: str, introduced: bool) -> NondeterminismSignal:
    return NondeterminismSignal(
        category=category,
        score=CATEGORY_WEIGHTS[category],
        file_path=node["file_path"],
        start_line=node["start_line"],
        end_line=node["end_line"],
        start_column=node["start_column"],
        end_column=node["end_column"],
        source_text=_text(node),
        node_type=node["node_type"],
        evidence=evidence,
        introduced=introduced,
    )


def _has_any(text: str, patterns: Iterable[str]) -> bool:
    return any(re.search(pattern, text, re.IGNORECASE) for pattern in patterns)


def analyze_diff(diff: PDGDiff) -> NondeterminismAnalysis:
    """Detect and score nondeterministic indicators in Commit B PDG changes."""
    candidates = _changed_nodes(diff)
    signals: list[NondeterminismSignal] = []
    seen: set[tuple[str, str, str, int, int]] = set()

    def add(node: dict[str, Any], category: str, evidence: str, introduced: bool) -> None:
        key = (category, node["file_path"], _text(node), node["start_line"], node["end_line"])
        if key not in seen:
            seen.add(key)
            signals.append(_make_signal(node, category, evidence, introduced))

    concurrency_patterns = (
        r"threading\.Thread", r"ThreadPoolExecutor", r"ProcessPoolExecutor",
        r"concurrent\.futures", r"multiprocessing", r"asyncio", r"\bawait\b",
        r"\basync\s+def\b", r"\.start\s*\(", r"\.join\s*\(", r"task\s*\(",
    )
    synchronization_patterns = (
        r"threading\.(?:Lock|RLock|Semaphore|Event|Condition|Barrier)",
        r"\b(?:Lock|RLock|Semaphore|Event|Condition|Barrier)\s*\(",
        r"\.(?:acquire|release|wait|notify)\s*\(",
    )
    timing_patterns = (r"time\.(?:sleep|time|monotonic|monotonic_ns)\s*\(", r"datetime\.(?:now|utcnow)\s*\(")
    randomness_patterns = (r"random\.(?:random|randint|choice|randrange)\s*\(", r"numpy\.random", r"np\.random", r"secrets\.")

    for node, introduced in candidates:
        text = _text(node)
        is_async_definition = node["node_type"] == "function_definition" and re.match(r"\s*async\s+def\b", text)
        if (node["node_type"] == "call" and _has_any(text, concurrency_patterns)) or is_async_definition:
            add(node, "concurrency", "Source construct creates or coordinates concurrent execution.", introduced)
        if node["node_type"] == "call" and _has_any(text, synchronization_patterns):
            add(node, "synchronization", "Source construct coordinates concurrent execution with synchronization.", introduced)
        if node["node_type"] == "call" and _has_any(text, timing_patterns):
            add(node, "timing_dependency", "Outcome or scheduling depends on a clock or sleep operation.", introduced)
        if node["node_type"] == "call" and _has_any(text, randomness_patterns):
            add(node, "randomness", "Source construct obtains a randomized value or selection.", introduced)
        if node["node_type"] == "assignment" and re.search(r"\.append\s*\(|\+=|-=|\*=|\[.*\]\s*=", text):
            add(node, "shared_mutable_state", "Assignment mutates a potentially shared container or value.", introduced)
        if node["node_type"] == "call" and re.search(r"\.(?:append|extend|update|add)\s*\(", text):
            add(node, "shared_mutable_state", "Call mutates a potentially shared container.", introduced)

    concurrency_present = any(signal.category == "concurrency" for signal in signals)
    shared_present = any(signal.category == "shared_mutable_state" for signal in signals)
    timing_present = any(signal.category == "timing_dependency" for signal in signals)
    if concurrency_present and shared_present:
        source = next(signal for signal in signals if signal.category == "shared_mutable_state")
        add(
            {
                "file_path": source.file_path,
                "start_line": source.start_line,
                "end_line": source.end_line,
                "start_column": source.start_column,
                "end_column": source.end_column,
                "source_text": source.source_text,
                "node_type": source.node_type,
            },
            "ordering_dependency",
            "Concurrent execution and shared mutation indicate order-sensitive state.",
            source.introduced,
        )
    if concurrency_present and timing_present:
        source = next(signal for signal in signals if signal.category == "timing_dependency")
        add(
            {
                "file_path": source.file_path,
                "start_line": source.start_line,
                "end_line": source.end_line,
                "start_column": source.start_column,
                "end_column": source.end_column,
                "source_text": source.source_text,
                "node_type": source.node_type,
            },
            "ordering_dependency",
            "Concurrent execution combined with timing evidence suggests scheduling sensitivity.",
            source.introduced,
        )

    category_scores = {category: max((signal.score for signal in signals if signal.category == category), default=0.0) for category in CATEGORY_WEIGHTS}
    overall_score = round(sum(category_scores.values()) / sum(CATEGORY_WEIGHTS.values()), 6)
    overall_assessment = next(label for threshold, label in ASSESSMENT_THRESHOLDS if overall_score >= threshold)
    return NondeterminismAnalysis(diff.commit_a, diff.commit_b, overall_score, overall_assessment, tuple(signals))


def analyze_commits(repo_path: str | Path, commit_a: str, commit_b: str) -> NondeterminismAnalysis:
    """Build the existing Stage 5 PDG diff and analyze only its changed Commit B elements."""
    return analyze_diff(diff_commits(repo_path, commit_a, commit_b))