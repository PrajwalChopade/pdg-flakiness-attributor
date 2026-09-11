"""Serializable NetworkX representation of a program dependence graph."""

from __future__ import annotations

from typing import Any

import networkx as nx

from ..parser import ProgramElement


class PDG:
    """Directed graph whose nodes are source elements and edges are dependencies."""

    def __init__(self, file_path: str) -> None:
        self.file_path = file_path
        self.graph = nx.DiGraph()

    def add_element(self, element: ProgramElement) -> None:
        self.graph.add_node(element.node_id, **element.to_dict())

    def add_dependency(self, source: str, target: str, dependency_type: str) -> None:
        if dependency_type not in {"data", "control", "call"}:
            raise ValueError(f"Unsupported dependency type: {dependency_type}")
        self.graph.add_edge(source, target, type=dependency_type)

    @property
    def nodes(self) -> list[dict[str, Any]]:
        return [self.graph.nodes[node_id] for node_id in sorted(self.graph.nodes)]

    @property
    def edges(self) -> list[dict[str, str]]:
        return [
            {"source": source, "target": target, "type": attributes["type"]}
            for source, target, attributes in sorted(
                self.graph.edges(data=True), key=lambda item: (item[0], item[1], item[2]["type"])
            )
        ]

    def to_dict(self) -> dict[str, Any]:
        return {"file_path": self.file_path, "nodes": self.nodes, "edges": self.edges}

    def to_networkx(self) -> nx.DiGraph:
        return self.graph.copy()
