"""Knowledge graph: typed, directional, provenance-tracked relational memory."""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any
from datetime import datetime
import uuid

import networkx as nx


@dataclass
class KGNode:
    """A typed, provenance-tracked node in the sovereign knowledge graph."""
    id: str
    label: str
    content: str
    source_document_id: str
    confidence: float = 1.0
    access_count: int = 0
    decay_coefficient: float = 0.95
    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    last_accessed_at: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class KGEdge:
    """A typed, weighted, traceable relationship in the sovereign knowledge graph."""
    id: str
    source_id: str
    target_id: str
    relationship: str
    weight: float = 1.0
    established_by: str = "system"
    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    metadata: Dict[str, Any] = field(default_factory=dict)


class SovereignKnowledgeGraph:
    """Dual-substrate knowledge graph: persistent Neo4j with NetworkX in-memory layer."""

    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.in_memory_graph = nx.DiGraph()
        self.nodes: Dict[str, KGNode] = {}
        self.edges: List[KGEdge] = []
        self._neo4j_driver = None
        self._init_neo4j()

    def _init_neo4j(self):
        try:
            from neo4j import GraphDatabase
            self._neo4j_driver = GraphDatabase.driver(
                self.config.get("neo4j_uri", "bolt://localhost:7687"),
                auth=(
                    self.config.get("neo4j_user", "neo4j"),
                    self.config.get("neo4j_password", "sovereign"),
                ),
            )
        except Exception:
            self._neo4j_driver = None

    def add_node(
        self,
        label: str,
        content: str,
        source_document_id: str,
        confidence: float = 1.0,
        metadata: Optional[Dict] = None,
    ) -> KGNode:
        node = KGNode(
            id=str(uuid.uuid4()),
            label=label,
            content=content,
            source_document_id=source_document_id,
            confidence=confidence,
            metadata=metadata or {},
        )
        self.nodes[node.id] = node
        self.in_memory_graph.add_node(
            node.id, label=label, content=content, confidence=confidence
        )
        if self._neo4j_driver:
            self._persist_node_to_neo4j(node)
        return node

    def add_edge(
        self,
        source_id: str,
        target_id: str,
        relationship: str,
        weight: float = 1.0,
        established_by: str = "system",
    ) -> Optional[KGEdge]:
        if source_id not in self.nodes or target_id not in self.nodes:
            return None
        edge = KGEdge(
            id=str(uuid.uuid4()),
            source_id=source_id,
            target_id=target_id,
            relationship=relationship,
            weight=weight,
            established_by=established_by,
        )
        self.edges.append(edge)
        self.in_memory_graph.add_edge(
            source_id, target_id, relationship=relationship, weight=weight
        )
        if self._neo4j_driver:
            self._persist_edge_to_neo4j(edge)
        return edge

    def find_reasoning_path(
        self,
        source_id: str,
        target_id: str,
        relationship_filter: Optional[List[str]] = None,
    ) -> List[KGNode]:
        try:
            path_ids = nx.shortest_path(self.in_memory_graph, source_id, target_id)
            path_nodes = [self.nodes[nid] for nid in path_ids if nid in self.nodes]
            if relationship_filter:
                path_nodes = self._filter_path_by_relationship(path_ids, relationship_filter)
            for node in path_nodes:
                node.access_count += 1
                node.last_accessed_at = datetime.utcnow().isoformat()
            return path_nodes
        except (nx.NetworkXNoPath, nx.NodeNotFound):
            return []

    def apply_temporal_decay(self, decay_factor: float = 0.95):
        for node in self.nodes.values():
            if node.last_accessed_at is None:
                node.confidence *= decay_factor
                node.confidence = max(0.01, node.confidence)

    def prune_low_confidence_nodes(self, threshold: float = 0.1) -> List[str]:
        pruned_ids = []
        nodes_to_prune = [nid for nid, node in self.nodes.items() if node.confidence < threshold]
        for nid in nodes_to_prune:
            self.in_memory_graph.remove_node(nid)
            pruned_ids.append(nid)
            del self.nodes[nid]
        return pruned_ids

    def export_subgraph(self, node_ids: List[str]) -> Dict[str, Any]:
        subgraph_nodes = {nid: self.nodes[nid] for nid in node_ids if nid in self.nodes}
        subgraph_edges = [
            e for e in self.edges if e.source_id in node_ids and e.target_id in node_ids
        ]
        return {
            "nodes": [vars(n) for n in subgraph_nodes.values()],
            "edges": [vars(e) for e in subgraph_edges],
            "exported_at": datetime.utcnow().isoformat(),
        }

    def _filter_path_by_relationship(
        self, path_ids: List[str], allowed_relationships: List[str]
    ) -> List[KGNode]:
        filtered = []
        for i in range(len(path_ids) - 1):
            edge_data = self.in_memory_graph.get_edge_data(path_ids[i], path_ids[i + 1])
            if edge_data and edge_data.get("relationship") in allowed_relationships:
                if path_ids[i] in self.nodes:
                    filtered.append(self.nodes[path_ids[i]])
        return filtered

    def _persist_node_to_neo4j(self, node: KGNode):
        with self._neo4j_driver.session() as session:
            session.run(
                "MERGE (n:Node {id: $id}) "
                "SET n.label = $label, n.content = $content, "
                "n.source_document_id = $source_document_id, "
                "n.confidence = $confidence, n.created_at = $created_at",
                id=node.id,
                label=node.label,
                content=node.content,
                source_document_id=node.source_document_id,
                confidence=node.confidence,
                created_at=node.created_at,
            )

    def _persist_edge_to_neo4j(self, edge: KGEdge):
        with self._neo4j_driver.session() as session:
            session.run(
                "MATCH (a:Node {id: $source_id}), (b:Node {id: $target_id}) "
                f"MERGE (a)-[r:{edge.relationship} {{id: $edge_id}}]->(b) "
                "SET r.weight = $weight, r.established_by = $established_by",
                source_id=edge.source_id,
                target_id=edge.target_id,
                edge_id=edge.id,
                weight=edge.weight,
                established_by=edge.established_by,
            )