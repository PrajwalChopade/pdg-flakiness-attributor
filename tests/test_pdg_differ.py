import json
from pathlib import Path

from git import Repo

from src.parser import parse_source
from src.pdg import build_pdg, build_pdg_from_source
import pytest

from src.git_analysis import RepositoryAnalysisError
from src.pdg.differ import diff_commits, diff_pdgs


def test_identical_pdgs_have_no_changes() -> None:
    graph = build_pdg_from_source("x = 1\n", "same.py")

    result = diff_pdgs(graph, graph, "a", "b")

    assert result.to_dict()["added_nodes"] == []
    assert result.to_dict()["removed_nodes"] == []
    assert result.to_dict()["modified_nodes"] == []
    assert result.to_dict()["added_edges"] == []
    assert result.to_dict()["removed_edges"] == []
    assert result.to_dict()["modified_edges"] == []


def test_added_removed_and_modified_nodes_are_detected() -> None:
    before = build_pdg_from_source("x = 1\n", "example.py")
    after = build_pdg_from_source("x = 2\ny = x\n", "example.py")

    result = diff_pdgs(before, after)

    assert any(change.after["source_text"] == "y = x" for change in result.added_nodes)
    assert any(change.before["source_text"] == "x = 1" for change in result.modified_nodes)
    assert all(change.after["file_path"] == "example.py" for change in result.added_nodes)

    removed = diff_pdgs(after, before)
    assert any(change.before["source_text"] == "y = x" for change in removed.removed_nodes)


def test_edge_changes_use_matched_nodes_and_preserve_metadata() -> None:
    before = build_pdg_from_source("x = 1\nreturn x\n", "example.py")
    after = build_pdg_from_source("x = 1\ny = x\nreturn y\n", "example.py")

    result = diff_pdgs(before, after, "a", "b")

    assert result.added_edges
    edge = result.added_edges[0]
    assert edge.source["file_path"] == "example.py"
    assert "start_line" in edge.source
    assert edge.edge_type == "data"


def test_edge_type_modification_is_explicit() -> None:
    before = build_pdg_from_source("x = 1\nreturn x\n", "example.py")
    after = build_pdg_from_source("x = 1\nreturn x\n", "example.py")
    source, target = before.edges[0]["source"], before.edges[0]["target"]
    after.graph[source][target]["type"] = "control"

    result = diff_pdgs(before, after)

    assert len(result.modified_edges) == 1
    assert result.modified_edges[0].before_type == "data"
    assert result.modified_edges[0].after_type == "control"
    assert not result.added_edges
    assert not result.removed_edges


def test_matching_survives_line_shifts_and_generated_id_changes() -> None:
    before = build_pdg_from_source("x = 1\nreturn x\n", "example.py")
    after = build_pdg_from_source("\n\nx = 1\nreturn x\n", "example.py")
    import networkx as nx

    relabeling = {node_id: f"generated:{node_id}" for node_id in after.graph.nodes}
    after.graph = nx.relabel_nodes(after.graph, relabeling)
    for node_id, node in after.graph.nodes(data=True):
        node["node_id"] = node_id

    result = diff_pdgs(before, after)

    assert not result.added_nodes
    assert not result.removed_nodes
    assert not result.modified_nodes


def test_location_only_change_is_not_a_modified_node() -> None:
    before = build_pdg_from_source("value = 1\n", "example.py")
    after = build_pdg_from_source("\nvalue = 1\n", "example.py")

    result = diff_pdgs(before, after)

    assert not result.modified_nodes


def test_column_only_change_is_not_a_modified_node() -> None:
    before = build_pdg_from_source("value = 1\n", "example.py")
    after = build_pdg_from_source("value = 1\n", "example.py")
    assignment = next(node_id for node_id, node in after.graph.nodes(data=True) if node["node_type"] == "assignment")
    after.graph.nodes[assignment]["start_column"] = 4
    after.graph.nodes[assignment]["end_column"] = 13

    result = diff_pdgs(before, after)

    assert not result.modified_nodes


def test_semantic_text_and_type_changes_are_modified_nodes() -> None:
    before = build_pdg_from_source("value = 1\n", "example.py")
    changed_text = build_pdg_from_source("value = 2\n", "example.py")
    changed_type = build_pdg_from_source("value = 1\n", "example.py")
    assignment_id = next(
        node_id for node_id, node in changed_type.graph.nodes(data=True) if node["node_type"] == "assignment"
    )
    changed_type.graph.nodes[assignment_id]["node_type"] = "expression_statement"

    text_result = diff_pdgs(before, changed_text)
    type_result = diff_pdgs(before, changed_type)

    assert text_result.modified_nodes
    assert type_result.modified_nodes


def test_multiple_files_and_added_removed_files() -> None:
    before = build_pdg_from_source("x = 1\n", "a.py")
    before_b = build_pdg_from_source("y = 2\n", "b.py")
    after = build_pdg_from_source("x = 1\n", "a.py")
    after_c = build_pdg_from_source("z = 3\n", "c.py")

    result = diff_pdgs([before, before_b], [after, after_c])

    assert any(change.after["file_path"] == "c.py" for change in result.added_nodes)
    assert any(change.before["file_path"] == "b.py" for change in result.removed_nodes)


def test_deterministic_json_serialization() -> None:
    source = "def f(value):\n    result = value + 1\n    return result\n"
    first = diff_pdgs(build_pdg_from_source(source, "x.py"), build_pdg_from_source(source, "x.py")).to_dict()
    second = diff_pdgs(build_pdg_from_source(source, "x.py"), build_pdg_from_source(source, "x.py")).to_dict()

    assert first == second
    assert json.loads(json.dumps(first)) == first


def test_invalid_source_cannot_be_compared() -> None:
    before = build_pdg_from_source("x = 1\n")
    invalid = parse_source("def broken(:\n")

    try:
        build_pdg(invalid)
    except ValueError:
        pass
    else:
        raise AssertionError("invalid source unexpectedly produced a PDG")
    assert before.nodes


def test_commit_integration_restores_original_head(tmp_path: Path) -> None:
    repo = Repo.init(tmp_path)
    source = tmp_path / "module.py"
    source.write_text("x = 1\n", encoding="utf-8")
    repo.index.add([str(source)])
    commit_a = repo.index.commit("a")
    source.write_text("x = 1\ny = x\n", encoding="utf-8")
    repo.index.add([str(source)])
    commit_b = repo.index.commit("b")
    original = repo.head.commit.hexsha

    result = diff_commits(tmp_path, commit_a.hexsha, commit_b.hexsha)

    assert result.commit_a == commit_a.hexsha
    assert result.commit_b == commit_b.hexsha
    assert result.added_nodes
    assert repo.head.commit.hexsha == original
    assert not repo.head.is_detached


def test_invalid_commit_and_dirty_repository_are_rejected(tmp_path: Path) -> None:
    repo = Repo.init(tmp_path)
    source = tmp_path / "module.py"
    source.write_text("x = 1\n", encoding="utf-8")
    repo.index.add([str(source)])
    commit = repo.index.commit("initial")

    with pytest.raises(RepositoryAnalysisError, match="Could not resolve commit"):
        diff_commits(tmp_path, "missing", commit.hexsha)

    source.write_text("x = 2\n", encoding="utf-8")
    repo.index.add([str(source)])
    second_commit = repo.index.commit("second")
    (tmp_path / "dirty.txt").write_text("not committed", encoding="utf-8")
    with pytest.raises(RepositoryAnalysisError, match="uncommitted changes"):
        diff_commits(tmp_path, commit.hexsha, second_commit.hexsha)


def test_sample_repository_integration() -> None:
    result = diff_commits("examples/sample_repo", "6de595a", "ebfe583")

    assert result.added_nodes
    assert any(
        change.after["metadata"].get("called_expression") == "threading.Thread"
        for change in result.added_nodes + result.modified_nodes
        if change.after is not None
    )