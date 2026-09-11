import json
from pathlib import Path

from src.parser import parse_file, parse_source


def elements_of(source: str, node_type: str, file_path: str = "example.py"):
    return [element for element in parse_source(source, file_path).elements if element.node_type == node_type]


def test_simple_function_parameters_and_location() -> None:
    result = parse_source("def calculate(a, b):\n    total = a + b\n    return total\n", "calculator.py")
    function = elements_of(result.source_text, "function_definition", "calculator.py")[0]

    assert function.node_id == "calculator.py:function_definition:1"
    assert function.start_line == 1
    assert function.end_line == 3
    assert function.start_column == 0
    assert function.metadata == {"name": "calculate", "parameters": ["a", "b"]}
    assert function.source_text == "def calculate(a, b):\n    total = a + b\n    return total"


def test_assignments_returns_and_references() -> None:
    result = parse_source("result = value\nreturn result\n", "example.py")
    assignments = [element for element in result.elements if element.node_type == "assignment"]
    returns = [element for element in result.elements if element.node_type == "return_statement"]
    names = [element for element in result.elements if element.node_type == "identifier"]

    assert assignments[0].metadata["assigned_name"] == "result"
    assert assignments[0].source_text == "result = value"
    assert returns[0].start_line == 2
    assert any(name.metadata["name"] == "result" for name in names)


def test_calls_binary_operations_and_comparisons() -> None:
    result = parse_source("value = calculate(a, b) + 1\nif value > 2:\n    print(value)\n")
    assert len(elements_of(result.source_text, "call")) == 2
    calls = [element for element in result.elements if element.node_type == "call"]
    assert calls[0].metadata["called_expression"] == "calculate"
    assert calls[1].metadata["called_expression"] == "print"
    assert len(elements_of(result.source_text, "binary_operator")) == 1
    assert len(elements_of(result.source_text, "comparison_operator")) == 1


def test_control_structures_and_class_are_extracted() -> None:
    source = """class Worker:
    def run(self, items):
        for item in items:
            while item:
                if item > 1:
                    raise ValueError(item)
                item = item - 1
        try:
            with open('x') as handle:
                return handle.read()
        except ValueError:
            return None
"""
    result = parse_source(source, "worker.py")
    types = {element.node_type for element in result.elements}

    assert {"class_definition", "function_definition", "for_statement", "while_statement", "if_statement", "try_statement", "raise_statement", "with_statement"} <= types


def test_nested_function_has_scope_in_deterministic_id() -> None:
    result = parse_source("def outer():\n    def inner():\n        return 1\n    return inner()\n", "nested.py")
    functions = [element for element in result.elements if element.node_type == "function_definition"]

    assert [element.metadata["name"] for element in functions] == ["outer", "inner"]
    assert functions[1].node_id.startswith("nested.py:outer.inner:function_definition:")
    assert functions[1].start_line == 2
    assert functions[1].end_line == 3


def test_empty_and_invalid_source_are_reported() -> None:
    empty = parse_source("")
    invalid = parse_source("def broken(:\n")

    assert empty.elements == ()
    assert not empty.has_syntax_errors
    assert invalid.has_syntax_errors
    assert invalid.syntax_errors


def test_multiline_source_locations_and_text_preservation() -> None:
    source = "value = (\n    first +\n    second\n)\n"
    result = parse_source(source, "multi.py")
    assignment = next(element for element in result.elements if element.node_type == "assignment")

    assert assignment.start_line == 1
    assert assignment.end_line == 4
    assert assignment.source_text == source.rstrip("\n")


def test_json_serialization() -> None:
    result = parse_source("x = 1\n", "json.py")

    payload = json.dumps(result.to_dict())
    decoded = json.loads(payload)
    assert decoded["elements"][0]["node_type"] == "assignment"
    assert decoded["elements"][0]["start_line"] == 1


def test_sample_repository_file_parses() -> None:
    result = parse_file(Path("examples/sample_repo/test_calculator.py"))
    calls = [element.metadata.get("called_expression") for element in result.elements if element.node_type == "call"]

    assert not result.has_syntax_errors
    assert "threading.Barrier" in calls
    assert "threading.Thread" in calls
    assert "time.sleep" in calls
    assert "time.monotonic_ns" in calls