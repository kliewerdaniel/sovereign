"""Tests for the knowledge graph module."""

import pytest
from sovereign.memory.knowledge_graph import SovereignKnowledgeGraph


@pytest.fixture
def kg():
    return SovereignKnowledgeGraph({})


def test_add_node(kg):
    node = kg.add_node("CONCEPT", "Test concept", "doc-1", confidence=0.9)
    assert node.id in kg.nodes
    assert node.label == "CONCEPT"
    assert node.content == "Test concept"
    assert node.confidence == 0.9


def test_add_edge(kg):
    n1 = kg.add_node("CONCEPT", "Node 1", "doc-1")
    n2 = kg.add_node("CONCEPT", "Node 2", "doc-1")
    edge = kg.add_edge(n1.id, n2.id, "RELATED_TO", weight=0.8)
    assert edge is not None
    assert edge.relationship == "RELATED_TO"
    assert edge.weight == 0.8


def test_add_edge_missing_nodes(kg):
    result = kg.add_edge("nonexistent-1", "nonexistent-2", "RELATED_TO")
    assert result is None


def test_find_reasoning_path(kg):
    n1 = kg.add_node("CONCEPT", "A", "doc-1")
    n2 = kg.add_node("CONCEPT", "B", "doc-1")
    n3 = kg.add_node("CONCEPT", "C", "doc-1")
    kg.add_edge(n1.id, n2.id, "CAUSES")
    kg.add_edge(n2.id, n3.id, "CAUSES")
    path = kg.find_reasoning_path(n1.id, n3.id)
    assert len(path) == 3
    assert path[0].id == n1.id
    assert path[2].id == n3.id


def test_find_reasoning_path_no_path(kg):
    n1 = kg.add_node("CONCEPT", "A", "doc-1")
    n2 = kg.add_node("CONCEPT", "B", "doc-1")
    path = kg.find_reasoning_path(n1.id, n2.id)
    assert path == []


def test_temporal_decay(kg):
    n1 = kg.add_node("CONCEPT", "A", "doc-1", confidence=1.0)
    kg.apply_temporal_decay(0.95)
    assert kg.nodes[n1.id].confidence == 0.95


def test_prune_low_confidence(kg):
    n1 = kg.add_node("CONCEPT", "A", "doc-1", confidence=0.05)
    n2 = kg.add_node("CONCEPT", "B", "doc-1", confidence=0.9)
    pruned = kg.prune_low_confidence_nodes(threshold=0.1)
    assert n1.id in pruned
    assert n2.id not in pruned
    assert n1.id not in kg.nodes


def test_export_subgraph(kg):
    n1 = kg.add_node("CONCEPT", "A", "doc-1")
    n2 = kg.add_node("CONCEPT", "B", "doc-1")
    kg.add_edge(n1.id, n2.id, "RELATED_TO")
    export = kg.export_subgraph([n1.id, n2.id])
    assert len(export["nodes"]) == 2
    assert len(export["edges"]) == 1
    assert "exported_at" in export