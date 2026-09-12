"""Stage 7 explainable attribution of changed source regions."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .git_analysis import DiffHunk, extract_diff_hunks, load_repository
from .nondeterminism import NondeterminismAnalysis, NondeterminismSignal, analyze_diff
from .pdg.differ import EdgeChange, NodeChange, PDGDiff, diff_commits


ATTRIBUTION_WEIGHTS = {
    "diff_overlap": 0.25,
    "pdg_change": 0.20,
    "signal_strength": 0.20,
    "signal_overlap": 0.20,
    "pdg_connectivity": 0.10,
    "proximity": 0.05,
}
EVIDENCE_CATEGORY_CAPS = {
    "pdg_change": 1.0,
    "signal_strength": 1.0,
    "signal_overlap": 1.0,
    "pdg_connectivity": 1.0,
    "proximity": 1.0,
}
CONFIDENCE_THRESHOLDS = ((0.75, "HIGH"), (0.45, "MEDIUM"), (0.0, "LOW"))
CONFIDENCE_ORDER = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}


@dataclass(frozen=True)
class AttributionCandidate:
    rank: int
    file_path: str
    start_line: int
    end_line: int
    source_text: str
    attribution_score: float
    confidence: str
    reasons: tuple[str, ...]
    nondeterminism_signals: tuple[dict[str, Any], ...]
    pdg_evidence: tuple[dict[str, Any], ...]
    grouped_pdg_evidence: tuple[dict[str, Any], ...]
    diff_hunk: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        result = asdict(self)
        result["reasons"] = list(self.reasons)
        result["nondeterminism_signals"] = list(self.nondeterminism_signals)
        result["pdg_evidence"] = list(self.pdg_evidence)
        result["grouped_pdg_evidence"] = list(self.grouped_pdg_evidence)
        return result


@dataclass(frozen=True)
class AttributionResult:
    commit_a: str
    commit_b: str
    candidates: tuple[AttributionCandidate, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "commit_a": self.commit_a,
            "commit_b": self.commit_b,
            "candidates": [candidate.to_dict() for candidate in self.candidates],
        }


def _node(change: NodeChange) -> dict[str, Any] | None:
    return change.after or change.before


def _edge_nodes(change: EdgeChange | dict[str, Any]) -> tuple[dict[str, Any], ...]:
    if isinstance(change, dict):
        return tuple(node for node in (change.get("source"), change.get("target")) if node is not None)
    return tuple(node for node in (change.source, change.target) if node is not None)


def _hunk_dict(hunk: DiffHunk) -> dict[str, Any]:
    return hunk.to_dict()


def _changed_lines(hunk: DiffHunk) -> set[int]:
    return set(hunk.new_line_numbers) or set(range(hunk.new_start_line, hunk.new_start_line + hunk.new_line_count))


def _line_text(hunk: DiffHunk, line: int) -> str:
    current_line = hunk.new_start_line
    for raw_line in hunk.changed_source_text.splitlines():
        if raw_line.startswith("-"):
            continue
        if raw_line.startswith("+") or raw_line.startswith(" "):
            if current_line == line:
                return raw_line[1:]
            current_line += 1
    return hunk.changed_source_text


def _overlap(signal: NondeterminismSignal, line: int, hunk: DiffHunk) -> float:
    return 1.0 if signal.start_line <= line <= signal.end_line else (0.5 if signal.file_path == hunk.file_path and line in range(hunk.new_start_line, hunk.new_start_line + hunk.new_line_count) else 0.0)


def _node_at_line(node: dict[str, Any], file_path: str, line: int) -> bool:
    if node.get("file_path") != file_path or not node["start_line"] <= line <= node["end_line"]:
        return False
    return node.get("node_type") not in {"function_definition", "class_definition"} or node["start_line"] == line


def _signal_strength(signals: tuple[NondeterminismSignal, ...]) -> float:
    """Aggregate distinct signal categories with bounded diminishing returns."""
    category_scores = {
        category: max(signal.score for signal in signals if signal.category == category)
        for category in {signal.category for signal in signals}
    }
    total = sum(category_scores.values())
    return total / (1.0 + total)


def _aggregate_evidence(
    evidence: tuple[dict[str, Any], ...], file_path: str, line: int
) -> tuple[dict[str, Any], ...]:
    """Collapse all PDG records for one candidate source construct into one summary."""
    if not evidence:
        return ()
    evidence_types = sorted(
        {
            item.get("edge_type") or item.get("change_type", "")
            for item in evidence
        }
    )
    node_types = sorted(
        {
            item["node"]["node_type"]
            for item in evidence
            if item["kind"] == "node"
        }
        | {
            endpoint["node_type"]
            for item in evidence
            if item["kind"] == "edge"
            for endpoint in _edge_nodes(item)
        }
    )
    return ({
        "kind": "source_construct",
        "file_path": file_path,
        "start_line": line,
        "end_line": line,
        "record_count": len(evidence),
        "evidence_types": evidence_types,
        "node_types": node_types,
    },)


def attribute_diff(diff: PDGDiff, hunks: list[DiffHunk], analysis: NondeterminismAnalysis) -> AttributionResult:
    """Rank changed hunk regions using Stage 5 and Stage 6 evidence."""
    changed_nodes = [(_node(change), change.change_type) for change in diff.added_nodes + diff.modified_nodes if _node(change)]
    changed_edges = list(diff.added_edges) + list(diff.modified_edges)
    candidates: list[AttributionCandidate] = []

    for hunk in hunks:
        for line in sorted(_changed_lines(hunk)):
            hunk_signals = tuple(
                signal for signal in analysis.signals
                if signal.file_path == hunk.file_path
                and signal.start_line in range(hunk.new_start_line, hunk.new_start_line + hunk.new_line_count)
            )
            signals = tuple(signal for signal in hunk_signals if signal.start_line <= line <= signal.end_line)
            node_evidence = tuple(
                {"change_type": change_type, "node": node, "kind": "node"}
                for node, change_type in changed_nodes
                if _node_at_line(node, hunk.file_path, line)
            )
            edge_evidence = tuple(
                {"change_type": edge.change_type, "edge_type": edge.edge_type or edge.after_type or edge.before_type, "source": edge.source, "target": edge.target, "kind": "edge"}
                for edge in changed_edges
                if any(_node_at_line(node, hunk.file_path, line) for node in _edge_nodes(edge))
            )
            detailed_pdg_evidence = node_evidence + edge_evidence
            grouped_pdg_evidence = _aggregate_evidence(detailed_pdg_evidence, hunk.file_path, line)
            direct_overlap = max((_overlap(signal, line, hunk) for signal in signals), default=0.0)
            signal_strength = _signal_strength(signals)
            signal_overlap = direct_overlap
            connected = 1.0 if any(
                abs(node["start_line"] - signal.start_line) <= 1
                for evidence in detailed_pdg_evidence
                for node in ((evidence["node"],) if evidence["kind"] == "node" else _edge_nodes(evidence))
                for signal in signals
            ) else (0.5 if grouped_pdg_evidence and signals else 0.0)
            proximity = max((1.0 / (1.0 + abs(signal.start_line - line)) for signal in hunk_signals), default=0.0)
            features = {
                "diff_overlap": 1.0 if line in _changed_lines(hunk) else 0.0,
                "pdg_change": min(EVIDENCE_CATEGORY_CAPS["pdg_change"], float(bool(grouped_pdg_evidence))),
                "signal_strength": min(EVIDENCE_CATEGORY_CAPS["signal_strength"], signal_strength),
                "signal_overlap": min(EVIDENCE_CATEGORY_CAPS["signal_overlap"], signal_overlap),
                "pdg_connectivity": min(EVIDENCE_CATEGORY_CAPS["pdg_connectivity"], connected),
                "proximity": min(EVIDENCE_CATEGORY_CAPS["proximity"], proximity),
            }
            score = round(sum(ATTRIBUTION_WEIGHTS[name] * value for name, value in features.items()), 6)
            if not grouped_pdg_evidence and not signals:
                score = round(ATTRIBUTION_WEIGHTS["diff_overlap"], 6)
            reasons = ["Source line was introduced or changed in Commit B."]
            if grouped_pdg_evidence:
                reasons.append("Changed PDG node or edge evidence overlaps this source region.")
            for signal in signals:
                reasons.append(f"Overlaps {signal.category} nondeterminism signal.")
            if connected:
                reasons.append("Changed PDG evidence is connected or nearby to nondeterministic evidence.")
            confidence = next(label for threshold, label in CONFIDENCE_THRESHOLDS if score >= threshold)
            candidates.append(
                AttributionCandidate(
                    rank=0,
                    file_path=hunk.file_path,
                    start_line=line,
                    end_line=line,
                    source_text=_line_text(hunk, line),
                    attribution_score=score,
                    confidence=confidence,
                    reasons=tuple(reasons),
                    nondeterminism_signals=tuple(signal.to_dict() for signal in signals),
                    pdg_evidence=tuple(detailed_pdg_evidence),
                    grouped_pdg_evidence=tuple(grouped_pdg_evidence),
                    diff_hunk=_hunk_dict(hunk),
                )
            )

    ranked = sorted(
        candidates,
        key=lambda candidate: (
            -candidate.attribution_score,
            CONFIDENCE_ORDER[candidate.confidence],
            candidate.file_path,
            candidate.start_line,
            candidate.end_line,
        ),
    )
    return AttributionResult(
        commit_a=diff.commit_a,
        commit_b=diff.commit_b,
        candidates=tuple(
            AttributionCandidate(**{**candidate.to_dict(), "rank": rank})
            for rank, candidate in enumerate(ranked, start=1)
        ),
    )


def attribute_commits(repo_path: str | Path, commit_a: str, commit_b: str, top_k: int = 10) -> AttributionResult:
    """Run Stages 1, 5, and 6, then rank changed source regions."""
    repository = load_repository(repo_path)
    diff = diff_commits(repo_path, commit_a, commit_b)
    analysis = analyze_diff(diff)
    hunks = extract_diff_hunks(repository, commit_a, commit_b)
    result = attribute_diff(diff, hunks, analysis)
    return AttributionResult(result.commit_a, result.commit_b, result.candidates[: max(0, top_k)])