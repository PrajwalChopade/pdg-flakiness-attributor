"""Conservative source-level PDG construction from the Stage 3 IR."""

from __future__ import annotations

from pathlib import Path

from ..parser import ParseResult, ProgramElement, parse_file, parse_source
from .graph import PDG


DATA_CONSUMERS = {
    "return_statement",
    "call",
    "binary_operator",
    "comparison_operator",
    "raise_statement",
    "if_statement",
    "for_statement",
    "while_statement",
    "with_statement",
}
CONTROL_TYPES = {"if_statement", "for_statement", "while_statement", "try_statement"}


class PDGConstructionError(ValueError):
    """Raised when a PDG cannot be built from a parse result."""


class PDGBuilder:
    """Build a deterministic, intra-file PDG without interprocedural analysis."""

    def build(self, parsed: ParseResult) -> PDG:
        if parsed.has_syntax_errors:
            details = "; ".join(parsed.syntax_errors) or "syntax error"
            raise PDGConstructionError(f"Cannot build PDG from invalid Python: {details}")

        pdg = PDG(parsed.file_path)
        elements = list(parsed.elements)
        for element in elements:
            pdg.add_element(element)

        self._add_data_dependencies(pdg, elements)
        self._add_control_dependencies(pdg, elements)
        self._add_call_dependencies(pdg, elements)
        return pdg

    def _add_data_dependencies(self, pdg: PDG, elements: list[ProgramElement]) -> None:
        definitions: dict[tuple[str, str], ProgramElement] = {}
        for element in sorted(elements, key=self._position):
            if element.node_type == "function_definition":
                self._register_parameters(element, elements, definitions)
                continue

            if element.node_type == "assignment":
                self._add_assignment_dependencies(pdg, element, elements, definitions)
                assigned_name = element.metadata.get("assigned_name", "")
                if assigned_name:
                    definitions[(self._scope(element, elements), assigned_name)] = element
                continue

            if element.node_type in DATA_CONSUMERS:
                self._add_consumer_dependencies(pdg, element, elements, definitions)

    def _add_assignment_dependencies(
        self,
        pdg: PDG,
        assignment: ProgramElement,
        elements: list[ProgramElement],
        definitions: dict[tuple[str, str], ProgramElement],
    ) -> None:
        expressions = self._root_expressions(assignment, elements)
        for expression in expressions:
            self._add_expression_dependencies(pdg, expression, elements, definitions)
            pdg.add_dependency(expression.node_id, assignment.node_id, "data")

    def _add_consumer_dependencies(
        self,
        pdg: PDG,
        consumer: ProgramElement,
        elements: list[ProgramElement],
        definitions: dict[tuple[str, str], ProgramElement],
    ) -> None:
        if consumer.node_type in {"call", "binary_operator", "comparison_operator"}:
            self._add_expression_dependencies(pdg, consumer, elements, definitions)
            return
        for identifier in self._direct_identifiers(consumer, elements):
            self._link_use(pdg, identifier, consumer, elements, definitions)

    def _add_expression_dependencies(
        self,
        pdg: PDG,
        expression: ProgramElement,
        elements: list[ProgramElement],
        definitions: dict[tuple[str, str], ProgramElement],
    ) -> None:
        for identifier in self._direct_identifiers(expression, elements):
            self._link_use(pdg, identifier, expression, elements, definitions)
        for nested in self._root_expressions(expression, elements):
            self._add_expression_dependencies(pdg, nested, elements, definitions)
            pdg.add_dependency(nested.node_id, expression.node_id, "data")

    def _register_parameters(
        self,
        function: ProgramElement,
        elements: list[ProgramElement],
        definitions: dict[tuple[str, str], ProgramElement],
    ) -> None:
        parameter_names = set(function.metadata.get("parameters", []))
        for identifier in elements:
            if (
                identifier.node_type == "identifier"
                and identifier.start_line == function.start_line
                and identifier.metadata.get("name") in parameter_names
                and self._within(identifier, function)
            ):
                definitions[(function.node_id, identifier.metadata["name"])] = identifier

    def _link_use(
        self,
        pdg: PDG,
        identifier: ProgramElement,
        consumer: ProgramElement,
        elements: list[ProgramElement],
        definitions: dict[tuple[str, str], ProgramElement],
    ) -> None:
        name = identifier.metadata.get("name", "")
        definition = definitions.get((self._scope(consumer, elements), name))
        if definition is not None:
            pdg.add_dependency(definition.node_id, identifier.node_id, "data")
        pdg.add_dependency(identifier.node_id, consumer.node_id, "data")

    def _root_expressions(self, parent: ProgramElement, elements: list[ProgramElement]) -> list[ProgramElement]:
        expressions = [
            element
            for element in elements
            if element.node_type in {"call", "binary_operator", "comparison_operator"}
            and self._within(element, parent)
        ]
        return [
            expression
            for expression in expressions
            if not any(self._within(expression, other) for other in expressions if expression != other)
        ]

    def _direct_identifiers(self, parent: ProgramElement, elements: list[ProgramElement]) -> list[ProgramElement]:
        identifiers = [
            element
            for element in elements
            if element.node_type == "identifier" and self._within(element, parent)
        ]
        return [
            identifier
            for identifier in identifiers
            if not any(self._within(identifier, expression) for expression in self._root_expressions(parent, elements))
        ]

    def _add_control_dependencies(self, pdg: PDG, elements: list[ProgramElement]) -> None:
        controls = [element for element in elements if element.node_type in CONTROL_TYPES]
        for control in controls:
            for element in elements:
                if element.node_id == control.node_id or element.node_type in CONTROL_TYPES:
                    continue
                if self._nested_in(element, control):
                    pdg.add_dependency(control.node_id, element.node_id, "control")

    def _add_call_dependencies(self, pdg: PDG, elements: list[ProgramElement]) -> None:
        functions = {
            element.metadata.get("name"): element
            for element in elements
            if element.node_type == "function_definition" and element.metadata.get("name")
        }
        for call in (element for element in elements if element.node_type == "call"):
            called_expression = call.metadata.get("called_expression", "")
            target = functions.get(called_expression)
            if target is not None:
                pdg.add_dependency(call.node_id, target.node_id, "call")

    def _scope(self, element: ProgramElement, elements: list[ProgramElement]) -> str:
        functions = [item for item in elements if item.node_type == "function_definition" and self._within(element, item)]
        if not functions:
            return "<module>"
        return min(functions, key=lambda item: (item.end_line - item.start_line, item.start_line)).node_id

    @staticmethod
    def _within(element: ProgramElement, parent: ProgramElement) -> bool:
        if element.node_id == parent.node_id:
            return False
        element_start = (element.start_line, element.start_column)
        parent_start = (parent.start_line, parent.start_column)
        element_end = (element.end_line, element.end_column)
        parent_end = (parent.end_line, parent.end_column)
        return parent_start <= element_start and element_end <= parent_end

    @staticmethod
    def _nested_in(element: ProgramElement, control: ProgramElement) -> bool:
        return PDGBuilder._within(element, control)

    @staticmethod
    def _position(element: ProgramElement) -> tuple[int, int, str]:
        return element.start_line, element.start_column, element.node_id


def build_pdg(parsed: ParseResult) -> PDG:
    """Build a PDG from a Stage 3 parse result."""
    return PDGBuilder().build(parsed)


def build_pdg_from_source(source_text: str, file_path: str = "<string>") -> PDG:
    """Parse Python source and build its PDG."""
    return build_pdg(parse_source(source_text, file_path))


def build_pdg_from_file(file_path: str | Path) -> PDG:
    """Parse a UTF-8 Python file and build its PDG."""
    return build_pdg(parse_file(file_path))