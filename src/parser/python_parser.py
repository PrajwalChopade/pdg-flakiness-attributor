"""Tree-sitter Python parser and source-level intermediate representation."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from tree_sitter import Language, Node, Parser
import tree_sitter_python


EXTRACTED_NODE_TYPES = {
    "function_definition",
    "class_definition",
    "assignment",
    "return_statement",
    "if_statement",
    "for_statement",
    "while_statement",
    "try_statement",
    "raise_statement",
    "with_statement",
    "call",
    "binary_operator",
    "comparison_operator",
    "identifier",
}


@dataclass(frozen=True)
class ProgramElement:
    """One source element extracted from a Python syntax tree."""

    node_id: str
    node_type: str
    file_path: str
    start_line: int
    end_line: int
    start_column: int
    end_column: int
    source_text: str
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ParseResult:
    """Parsed elements and syntax diagnostics for one source file."""

    file_path: str
    source_text: str
    elements: tuple[ProgramElement, ...]
    has_syntax_errors: bool
    syntax_errors: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "file_path": self.file_path,
            "source_text": self.source_text,
            "elements": [element.to_dict() for element in self.elements],
            "has_syntax_errors": self.has_syntax_errors,
            "syntax_errors": list(self.syntax_errors),
        }


class PythonParser:
    """Parse Python source using Tree-sitter without building dependency edges."""

    def __init__(self) -> None:
        self._parser = Parser(Language(tree_sitter_python.language()))

    def parse(self, source_text: str, file_path: str = "<string>") -> ParseResult:
        source_bytes = source_text.encode("utf-8")
        tree = self._parser.parse(source_bytes)
        elements: list[ProgramElement] = []
        counters: dict[str, int] = {}

        def visit(node: Node, scope: tuple[str, ...] = ()) -> None:
            next_scope = scope
            if node.type in {"function_definition", "class_definition"}:
                name_node = node.child_by_field_name("name")
                if name_node is not None:
                    next_scope = (*scope, self._node_text(name_node, source_bytes))
            if node.type in EXTRACTED_NODE_TYPES:
                index = counters.get(node.type, 0) + 1
                counters[node.type] = index
                element_scope = next_scope if node.type in {"function_definition", "class_definition"} and scope else scope
                elements.append(
                    self._element(node, file_path, source_bytes, index, element_scope)
                )
            for child in node.children:
                visit(child, next_scope)

        visit(tree.root_node)
        syntax_errors = tuple(self._syntax_errors(tree.root_node, source_bytes))
        return ParseResult(
            file_path=file_path,
            source_text=source_text,
            elements=tuple(elements),
            has_syntax_errors=tree.root_node.has_error,
            syntax_errors=syntax_errors,
        )

    @staticmethod
    def _node_text(node: Node, source_bytes: bytes) -> str:
        return source_bytes[node.start_byte : node.end_byte].decode("utf-8", errors="replace")

    def _element(
        self,
        node: Node,
        file_path: str,
        source_bytes: bytes,
        index: int,
        scope: tuple[str, ...],
    ) -> ProgramElement:
        metadata: dict[str, Any] = {}
        if node.type in {"function_definition", "class_definition"}:
            name_node = node.child_by_field_name("name")
            metadata["name"] = self._node_text(name_node, source_bytes) if name_node else ""
            if node.type == "function_definition":
                parameters = node.child_by_field_name("parameters")
                metadata["parameters"] = self._parameter_names(parameters, source_bytes)
        elif node.type == "assignment":
            left = node.child_by_field_name("left")
            metadata["assigned_name"] = self._node_text(left, source_bytes) if left else ""
        elif node.type == "call":
            function = node.child_by_field_name("function")
            metadata["called_expression"] = self._node_text(function, source_bytes) if function else ""
        elif node.type == "identifier":
            metadata["name"] = self._node_text(node, source_bytes)

        scope_text = ".".join(scope)
        node_id = f"{file_path}:{node.type}:{index}"
        if scope_text:
            node_id = f"{file_path}:{scope_text}:{node.type}:{index}"
        return ProgramElement(
            node_id=node_id,
            node_type=node.type,
            file_path=file_path,
            start_line=node.start_point[0] + 1,
            end_line=node.end_point[0] + 1,
            start_column=node.start_point[1],
            end_column=node.end_point[1],
            source_text=self._node_text(node, source_bytes),
            metadata=metadata,
        )

    def _parameter_names(self, node: Node | None, source_bytes: bytes) -> list[str]:
        if node is None:
            return []
        names: list[str] = []
        for descendant in self._descendants(node):
            if descendant.type in {"identifier", "pattern"}:
                names.append(self._node_text(descendant, source_bytes))
        return names

    def _syntax_errors(self, node: Node, source_bytes: bytes) -> list[str]:
        errors: list[str] = []
        for descendant in self._descendants(node):
            if descendant.type == "ERROR" or descendant.is_missing:
                text = self._node_text(descendant, source_bytes)
                errors.append(
                    f"{descendant.type} at line {descendant.start_point[0] + 1}: {text!r}"
                )
        return errors

    @staticmethod
    def _descendants(node: Node):
        for child in node.children:
            yield child
            yield from PythonParser._descendants(child)


def parse_source(source_text: str, file_path: str = "<string>") -> ParseResult:
    """Parse Python source text into the Stage 3 intermediate representation."""
    return PythonParser().parse(source_text, file_path)


def parse_file(file_path: str | Path) -> ParseResult:
    """Read and parse a UTF-8 Python source file."""
    path = Path(file_path)
    return parse_source(path.read_text(encoding="utf-8-sig"), path.as_posix())