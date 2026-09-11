import json
from pathlib import Path

import pytest

from src.pdg import build_pdg_from_file, build_pdg_from_source
from src.pdg.builder import PDGConstructionError


def edge_types(graph, node_type: str | None = None):
    return [
        edge
        for edge in graph.edges
        if node_type is None or node_type in edge["source"] or node_type in edge["target"]
    ]


def test_graph_creation_and_source_metadata() -> None:
    graph = build_pdg_from_source("x = 1\n", "example.py")

    assert graph.file_path == "example.py"
    assert graph.graph.number_of_nodes() == 2
    assignment = next(node for node in graph.nodes if node["node_type"] == "assignment")
    assert assignment["start_line"] == 1
    assert assignment["source_text"] == "x = 1"


def test_assignment_data_dependency_and_return_dependency() -> None:
    graph = build_pdg_from_source("x = 10\ny = x + 5\nreturn y\n", "example.py")
    assignment_nodes = [node for node in graph.nodes if node["node_type"] == "assignment"]
    return_node = next(node for node in graph.nodes if node["node_type"] == "return_statement")
    edges = graph.edges

    x_definition = next(node for node in assignment_nodes if node["source_text"] == "x = 10")
    y_definition = next(node for node in assignment_nodes if node["source_text"] == "y = x + 5")
    y_expression = next(node for node in graph.nodes if node["node_type"] == "binary_operator")
    y_use = next(node for node in graph.nodes if node["node_type"] == "identifier" and node["source_text"] == "y" and node["start_line"] == 3)
    x_use = next(node for node in graph.nodes if node["node_type"] == "identifier" and node["source_text"] == "x" and node["start_line"] == 2)
    assert x_definition["node_id"] in {edge["source"] for edge in edges if edge["target"] == x_use["node_id"]}
    assert x_use["node_id"] in {edge["source"] for edge in edges if edge["target"] == y_expression["node_id"]}
    assert {edge["source"] for edge in edges if edge["target"] == y_use["node_id"]} == {y_definition["node_id"]}
    assert {edge["source"] for edge in edges if edge["target"] == return_node["node_id"]} == {y_use["node_id"]}
    assert not any(edge["source"] == y_definition["node_id"] and edge["target"] == return_node["node_id"] for edge in edges)


def test_parameters_feed_expression_and_expression_feeds_assignment() -> None:
    graph = build_pdg_from_source("def calculate(a, b):\n    result = a + b\n    return result\n", "calculator.py")
    expression = next(node for node in graph.nodes if node["node_type"] == "binary_operator")
    assignment = next(node for node in graph.nodes if node["node_type"] == "assignment")
    parameter_uses = [
        node
        for node in graph.nodes
        if node["node_type"] == "identifier" and node["start_line"] == 2 and node["source_text"] in {"a", "b"}
    ]

    incoming = {(edge["source"], edge["target"], edge["type"]) for edge in graph.edges}
    assert all((use["node_id"], expression["node_id"], "data") in incoming for use in parameter_uses)
    assert (expression["node_id"], assignment["node_id"], "data") in incoming
    assert (assignment["node_id"], expression["node_id"], "data") not in incoming


def test_reassignment_uses_latest_definition() -> None:
    graph = build_pdg_from_source("x = 1\nx = 2\nreturn x\n")
    assignments = [node for node in graph.nodes if node["node_type"] == "assignment"]
    return_node = next(node for node in graph.nodes if node["node_type"] == "return_statement")
    use = next(node for node in graph.nodes if node["node_type"] == "identifier" and node["start_line"] == 3)
    sources = [edge["source"] for edge in graph.edges if edge["target"] == use["node_id"]]

    assert assignments[1]["node_id"] in sources
    assert assignments[0]["node_id"] not in sources
    assert any(edge["source"] == use["node_id"] and edge["target"] == return_node["node_id"] for edge in graph.edges)


def test_if_and_loop_control_dependencies() -> None:
    source = """if condition:
    value = 1
for item in items:
    value = item
"""
    graph = build_pdg_from_source(source)
    controls = [node for node in graph.nodes if node["node_type"] in {"if_statement", "for_statement"}]
    control_edges = [edge for edge in graph.edges if edge["type"] == "control"]

    assert len(controls) == 2
    assert any(edge["source"] == controls[0]["node_id"] for edge in control_edges)
    assert any(edge["source"] == controls[1]["node_id"] for edge in control_edges)


def test_local_function_call_resolves_and_external_call_does_not() -> None:
    source = """def calculate(value):
    return value

result = calculate(1)
print(result)
"""
    graph = build_pdg_from_source(source, "calls.py")
    calls = [node for node in graph.nodes if node["node_type"] == "call"]
    call_edges = [edge for edge in graph.edges if edge["type"] == "call"]

    assert {call["metadata"]["called_expression"] for call in calls} == {"calculate", "print"}
    calculate_call = next(call for call in calls if call["metadata"]["called_expression"] == "calculate")
    calculate_definition = next(node for node in graph.nodes if node["node_type"] == "function_definition")
    assert {edge["target"] for edge in call_edges} == {calculate_definition["node_id"]}
    assert calculate_call["node_id"] in {edge["source"] for edge in call_edges}


def test_call_argument_flows_to_call_and_call_flows_to_assignment() -> None:
    graph = build_pdg_from_source("result = foo(value)\n", "calls.py")
    call = next(node for node in graph.nodes if node["node_type"] == "call")
    assignment = next(node for node in graph.nodes if node["node_type"] == "assignment")
    value = next(node for node in graph.nodes if node["node_type"] == "identifier" and node["source_text"] == "value")
    edge_set = {(edge["source"], edge["target"], edge["type"]) for edge in graph.edges}

    assert (value["node_id"], call["node_id"], "data") in edge_set
    assert (call["node_id"], assignment["node_id"], "data") in edge_set
    assert not any(edge["type"] == "call" for edge in graph.edges)


def test_function_scopes_do_not_cross_connect() -> None:
    source = """x = 10
def first():
    x = 20
    return x
def second():
    return x
"""
    graph = build_pdg_from_source(source)
    returns = [node for node in graph.nodes if node["node_type"] == "return_statement"]
    edges_to_returns = [edge for edge in graph.edges if edge["target"] in {node["node_id"] for node in returns}]

    assert any("first" in edge["source"] for edge in edges_to_returns)
    assert not any("first:assignment" in edge["source"] and "second" in edge["target"] for edge in edges_to_returns)


def test_serialization_and_determinism() -> None:
    source = "def f(x):\n    y = x + 1\n    return y\n"
    first = build_pdg_from_source(source, "same.py").to_dict()
    second = build_pdg_from_source(source, "same.py").to_dict()

    assert first == second
    assert json.loads(json.dumps(first)) == first


def test_invalid_python_is_rejected() -> None:
    with pytest.raises(PDGConstructionError, match="invalid Python"):
        build_pdg_from_source("def broken(:\n")


def test_empty_source_builds_empty_graph() -> None:
    graph = build_pdg_from_source("", "empty.py")

    assert graph.nodes == []
    assert graph.edges == []


def test_sample_repository_pdg() -> None:
    graph = build_pdg_from_file(Path("examples/sample_repo/test_calculator.py"))
    calls = {node["metadata"].get("called_expression") for node in graph.nodes if node["node_type"] == "call"}

    assert "threading.Barrier" in calls
    assert "threading.Thread" in calls
    assert "time.sleep" in calls
    assert "time.monotonic_ns" in calls