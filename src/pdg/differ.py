"""PDG differencing for Stage 5."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

from git import Repo
from git.exc import BadName

from ..git_analysis import RepositoryAnalysisError, load_repository, validate_commits
from ..parser import parse_source
from .builder import PDGConstructionError, build_pdg
from .graph import PDG


@dataclass(frozen=True)
class NodeChange:
    change_type: str
    before: dict[str, Any] | None = None
    after: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return {"change_type": self.change_type, "before": self.before, "after": self.after}


@dataclass(frozen=True)
class EdgeChange:
    change_type: str
    edge_type: str | None = None
    before_type: str | None = None
    after_type: str | None = None
    source: dict[str, Any] | None = None
    target: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        result: dict[str, Any] = {"change_type": self.change_type}
        if self.edge_type is not None:
            result["edge_type"] = self.edge_type
        if self.before_type is not None:
            result["before_type"] = self.before_type
        if self.after_type is not None:
            result["after_type"] = self.after_type
        result["source"] = self.source
        result["target"] = self.target
        return result


@dataclass(frozen=True)
class PDGDiff:
    commit_a: str
    commit_b: str
    added_nodes: tuple[NodeChange, ...] = ()
    removed_nodes: tuple[NodeChange, ...] = ()
    modified_nodes: tuple[NodeChange, ...] = ()
    added_edges: tuple[EdgeChange, ...] = ()
    removed_edges: tuple[EdgeChange, ...] = ()
    modified_edges: tuple[EdgeChange, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "commit_a": self.commit_a,
            "commit_b": self.commit_b,
            "added_nodes": [change.to_dict() for change in self.added_nodes],
            "removed_nodes": [change.to_dict() for change in self.removed_nodes],
            "modified_nodes": [change.to_dict() for change in self.modified_nodes],
            "added_edges": [change.to_dict() for change in self.added_edges],
            "removed_edges": [change.to_dict() for change in self.removed_edges],
            "modified_edges": [change.to_dict() for change in self.modified_edges],
        }


def _normalized_text(node: dict[str, Any]) -> str:
    return re.sub(r"\s+", " ", node.get("source_text", "")).strip()


def _semantic_key(node: dict[str, Any]) -> tuple[Any, ...]:
    metadata = node.get("metadata", {})
    return (
        node.get("file_path"),
        node.get("node_type"),
        metadata.get("name"),
        metadata.get("assigned_name"),
        metadata.get("called_expression"),
        _normalized_text(node),
    )


def _structural_key(node: dict[str, Any]) -> tuple[Any, ...]:
    metadata = node.get("metadata", {})
    return (
        node.get("file_path"),
        node.get("node_type"),
        metadata.get("name"),
        metadata.get("assigned_name"),
        metadata.get("called_expression"),
    )


def _identity_key(node: dict[str, Any]) -> tuple[Any, ...]:
    """Match a semantically stable source element even if its type changed."""
    metadata = node.get("metadata", {})
    return (
        node.get("file_path"),
        metadata.get("name"),
        metadata.get("assigned_name"),
        metadata.get("called_expression"),
        _normalized_text(node),
    )


def _position_key(node: dict[str, Any]) -> tuple[Any, ...]:
    return (
        node.get("file_path"),
        node.get("node_type"),
        node.get("start_line", 0),
        node.get("start_column", 0),
        node.get("node_id", ""),
    )


def _semantic_node_data(node: dict[str, Any]) -> dict[str, Any]:
    """Return node data whose changes represent semantic modification."""
    return {
        key: value
        for key, value in node.items()
        if key not in {
            "node_id",
            "start_line",
            "end_line",
            "start_column",
            "end_column",
        }
    }


def match_nodes(
    pdg_a: Iterable[PDG], pdg_b: Iterable[PDG]
) -> tuple[dict[str, str], dict[str, str]]:
    """Match nodes by semantic identity, then stable source position."""
    nodes_a = [node for graph in pdg_a for node in graph.nodes]
    nodes_b = [node for graph in pdg_b for node in graph.nodes]
    remaining_a = {node["node_id"]: node for node in nodes_a}
    remaining_b = {node["node_id"]: node for node in nodes_b}
    matches: dict[str, str] = {}

    for key_function in (_semantic_key, _structural_key, _identity_key):
        groups_a: dict[tuple[Any, ...], list[dict[str, Any]]] = {}
        groups_b: dict[tuple[Any, ...], list[dict[str, Any]]] = {}
        for node in remaining_a.values():
            groups_a.setdefault(key_function(node), []).append(node)
        for node in remaining_b.values():
            groups_b.setdefault(key_function(node), []).append(node)
        for key in sorted(set(groups_a) & set(groups_b), key=repr):
            candidates_a = sorted(groups_a[key], key=_position_key)
            candidates_b = sorted(groups_b[key], key=_position_key)
            for node_a, node_b in zip(candidates_a, candidates_b):
                matches[node_a["node_id"]] = node_b["node_id"]
                remaining_a.pop(node_a["node_id"])
                remaining_b.pop(node_b["node_id"])

    return matches, {node_id: node_id for node_id in remaining_b}


def _node_map(graphs: Iterable[PDG]) -> dict[str, dict[str, Any]]:
    return {node["node_id"]: node for graph in graphs for node in graph.nodes}


def _edge_map(graphs: Iterable[PDG]) -> dict[tuple[str, str], dict[str, Any]]:
    return {
        (edge["source"], edge["target"]): edge
        for graph in graphs
        for edge in graph.edges
    }


def _edge_endpoints(edge: dict[str, Any], nodes: dict[str, dict[str, Any]]) -> tuple[dict[str, Any], dict[str, Any]]:
    return nodes[edge["source"]], nodes[edge["target"]]


def diff_pdgs(pdg_a: PDG | Iterable[PDG], pdg_b: PDG | Iterable[PDG], commit_a: str = "", commit_b: str = "") -> PDGDiff:
    """Compare one or more PDGs and preserve endpoint source metadata."""
    graphs_a = [pdg_a] if isinstance(pdg_a, PDG) else list(pdg_a)
    graphs_b = [pdg_b] if isinstance(pdg_b, PDG) else list(pdg_b)
    nodes_a = _node_map(graphs_a)
    nodes_b = _node_map(graphs_b)
    matches, _ = match_nodes(graphs_a, graphs_b)
    reverse_matches = {node_b: node_a for node_a, node_b in matches.items()}

    added_nodes = [NodeChange("added_node", after=nodes_b[node_id]) for node_id in sorted(set(nodes_b) - set(reverse_matches))]
    removed_nodes = [NodeChange("removed_node", before=nodes_a[node_id]) for node_id in sorted(set(nodes_a) - set(matches))]
    modified_nodes = []
    for node_a_id, node_b_id in sorted(matches.items()):
        if _semantic_node_data(nodes_a[node_a_id]) != _semantic_node_data(nodes_b[node_b_id]):
            modified_nodes.append(NodeChange("modified_node", before=nodes_a[node_a_id], after=nodes_b[node_b_id]))

    edges_a = _edge_map(graphs_a)
    edges_b = _edge_map(graphs_b)
    matched_edge_keys_a = {(source, target): (matches.get(source), matches.get(target)) for source, target in edges_a}
    added_edges: list[EdgeChange] = []
    removed_edges: list[EdgeChange] = []
    modified_edges: list[EdgeChange] = []
    consumed_b: set[tuple[str, str]] = set()
    for (source_a, target_a), edge_a in sorted(edges_a.items()):
        source_b, target_b = matched_edge_keys_a[(source_a, target_a)]
        edge_b = edges_b.get((source_b, target_b)) if source_b and target_b else None
        source_node = nodes_a[source_a]
        target_node = nodes_a[target_a]
        if edge_b is None:
            removed_edges.append(EdgeChange("removed_edge", edge_type=edge_a["type"], source=source_node, target=target_node))
        else:
            consumed_b.add((source_b, target_b))
            if edge_a["type"] != edge_b["type"]:
                modified_edges.append(
                    EdgeChange(
                        "modified_edge",
                        before_type=edge_a["type"],
                        after_type=edge_b["type"],
                        source=source_node,
                        target=target_node,
                    )
                )
    for (source_b, target_b), edge_b in sorted(edges_b.items()):
        if (source_b, target_b) in consumed_b:
            continue
        source_node, target_node = _edge_endpoints(edge_b, nodes_b)
        added_edges.append(EdgeChange("added_edge", edge_type=edge_b["type"], source=source_node, target=target_node))

    return PDGDiff(
        commit_a=commit_a,
        commit_b=commit_b,
        added_nodes=tuple(added_nodes),
        removed_nodes=tuple(removed_nodes),
        modified_nodes=tuple(modified_nodes),
        added_edges=tuple(added_edges),
        removed_edges=tuple(removed_edges),
        modified_edges=tuple(modified_edges),
    )


def build_commit_pdgs(repo: Repo, commit: str) -> list[PDG]:
    """Build one PDG per Python file at a commit using Git blobs."""
    try:
        resolved = repo.commit(commit)
    except (BadName, ValueError) as exc:
        raise RepositoryAnalysisError(f"Could not resolve commit '{commit}'.") from exc
    paths = repo.git.ls_tree("-r", "--name-only", resolved.hexsha).splitlines()
    graphs: list[PDG] = []
    for path in sorted(path for path in paths if path.endswith(".py")):
        source = repo.git.show(f"{resolved.hexsha}:{path}")
        parsed = parse_source(source, path)
        try:
            graphs.append(build_pdg(parsed))
        except PDGConstructionError as exc:
            raise PDGConstructionError(f"Cannot build PDG for {path} at {resolved.hexsha}: {exc}") from exc
    return graphs


def diff_commits(repo_path: str | Path, commit_a: str, commit_b: str) -> PDGDiff:
    """Build and compare all Python-file PDGs at two commits safely."""
    repo = load_repository(repo_path)
    try:
        resolved_a, resolved_b = validate_commits(repo, commit_a, commit_b)
    except RepositoryAnalysisError:
        raise
    if repo.is_dirty(untracked_files=True):
        raise RepositoryAnalysisError("Repository has uncommitted changes; PDG differencing stopped safely.")
    original_sha = repo.head.commit.hexsha
    original_branch = None if repo.head.is_detached else repo.active_branch.name
    try:
        pdgs_a = build_commit_pdgs(repo, resolved_a.hexsha)
        pdgs_b = build_commit_pdgs(repo, resolved_b.hexsha)
        return diff_pdgs(pdgs_a, pdgs_b, resolved_a.hexsha, resolved_b.hexsha)
    finally:
        if original_branch is None:
            repo.git.checkout(original_sha)
        else:
            repo.git.checkout(original_branch)