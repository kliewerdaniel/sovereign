# SOVEREIGN: Memory Layer Overview

## Purpose

The Memory Layer provides persistent, queryable knowledge storage across two complementary substrates: a semantic knowledge graph for relational reasoning and a vector store for dense similarity retrieval. Memory is what distinguishes SOVEREIGN from a stateless inference wrapper. It is the substrate that enables the system to learn, reason across sessions, and ground its outputs in evidence.

## Responsibility

- Ingest documents and extract structured knowledge
- Store and retrieve dense vector embeddings for semantic search
- Maintain a typed, directed knowledge graph with provenance tracking
- Provide temporal decay and pruning for memory lifecycle management
- Assemble context from both substrates for reasoning passes

## Scope Boundaries

The Memory Layer does NOT:
- Decide what to query (Orchestrator responsibility)
- Interpret retrieved content (Reasoning Layer responsibility)
- Generate embeddings (delegates to Ollama embedding model)
- Manage conversation history (Orchestrator responsibility)

---

## Dual-Substrate Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    MEMORY LAYER                              │
│                                                             │
│  ┌─────────────────────┐    ┌────────────────────────────┐  │
│  │   VECTOR STORE       │    │   KNOWLEDGE GRAPH          │  │
│  │   (ChromaDB/Qdrant)  │───▶│   (Neo4j/NetworkX)         │  │
│  │                      │    │                            │  │
│  │  • Dense embeddings  │    │  • Typed nodes             │  │
│  │  • Similarity search │    │  • Directional edges       │  │
│  │  • Document chunks   │    │  • Provenance tracking     │  │
│  │  • Metadata filters  │    │  • Multi-hop reasoning     │  │
│  │                      │    │  • Confidence decay        │  │
│  └─────────────────────┘    └────────────────────────────┘  │
│            │                           │                     │
│            └───────────┬───────────────┘                     │
│                        ▼                                     │
│              CONTEXT ASSEMBLER                               │
│              (Merges results for                             │
│               reasoning passes)                              │
└─────────────────────────────────────────────────────────────┘
```

### Substrate Relationship

The vector store feeds the knowledge graph, not the other way around.

```
Ingestion Pipeline:
  Document → Embed → Store in Vector DB → Extract Entities → Create KG Nodes → Link KG Edges

Retrieval Pipeline:
  Query → Vector Search (candidates) → KG Graph Construction → Reasoning Path Traversal → Context Assembly
```

**Why this direction?**

The vector store is a search index. It answers: "What documents are similar to this query?" It operates on dense representations where relational structure is implicit.

The knowledge graph is a model of understanding. It answers: "How do these concepts relate to each other?" It operates on explicit, typed, directional relationships.

Vector retrieval surfaces candidates. The knowledge graph determines how those candidates relate. The vector store finds. The knowledge graph understands.

---

## Data Flow

### Ingestion Flow

```
1. Document received (PDF, Markdown, text, JSON)
     │
     ▼
2. Chunking (if document exceeds embedding context window)
     │
     ▼
3. Embedding generation (via Ollama nomic-embed-text)
     │
     ▼
4. Vector store insertion (with metadata: source, doc_type, timestamp, provenance)
     │
     ▼
5. Entity extraction (via spaCy NER)
     │
     ▼
6. KG node creation (CONCEPT, CLAIM, DOCUMENT nodes)
     │
     ▼
7. KG edge creation (RELATED_TO, DERIVES_FROM, SUPPORTS)
     │
     ▼
8. Provenance linkage (all nodes reference source_document_id)
```

### Retrieval Flow

```
1. Query received
     │
     ▼
2. Query embedding (via Ollama nomic-embed-text)
     │
     ▼
3. Vector similarity search (top-k results with relevance scores)
     │
     ▼
4. Query-scoped graph construction:
   a. Create DOCUMENT nodes for each vector result
   b. Connect related documents with RELATED_TO edges
   c. Query existing KG for known relationships
     │
     ▼
5. Reasoning path traversal (if source/target nodes specified)
     │
     ▼
6. Context assembly:
   a. Format top vector results with source/relevance metadata
   b. Include reasoning paths if available
   c. Return to Orchestration Layer for persona routing
```

---

## Context Assembly Format

The Memory Layer returns context in a format optimized for persona reasoning passes:

```
[Source 1: path/to/document.md | Relevance: 0.87]
Content chunk from document 1...

[Source 2: path/to/other.pdf | Relevance: 0.72]
Content chunk from document 2...

[Source 3: internal_knowledge | Relevance: 0.65]
Content from knowledge graph node...
```

Each source includes:
- Source identifier (file path or node ID)
- Relevance score (0.0–1.0)
- Content (truncated to 400 chars for context window efficiency)

---

## Temporal Decay

Memory that is never accessed should fade. The system forgets gracefully, not catastrophically.

### Decay Formula

```
confidence_new = confidence_old × decay_factor
```

Where `decay_factor` defaults to 0.95 (per session).

### Decay Application

- Applied at end of each session to all nodes not accessed during that session
- `access_count` and `last_accessed_at` track usage
- Nodes with high `access_count` are protected from decay (recently used = still relevant)

### Pruning

```python
def prune_low_confidence_nodes(self, threshold: float = 0.1) -> List[str]:
    pruned_ids = []
    for nid, node in self.nodes.items():
        if node.confidence < threshold:
            self.in_memory_graph.remove_node(nid)
            pruned_ids.append(nid)
            del self.nodes[nid]
    return pruned_ids
```

What is pruned is logged but not archived. The audit trail records which nodes were removed and when.

---

## Interfaces

### Vector Store Interface

```python
class VectorStore(Protocol):
    def embed_and_store(self, documents: List[Dict[str, Any]]) -> List[str]:
        """Embed documents and persist. Returns document IDs."""
        ...
    
    def query(self, query_text: str, n_results: int = 10,
              where_filter: Optional[Dict] = None) -> List[Dict[str, Any]]:
        """Semantic search. Returns results with provenance metadata."""
        ...
    
    def delete(self, document_ids: List[str]) -> None:
        """Remove documents by ID."""
        ...
```

### Knowledge Graph Interface

```python
class KnowledgeGraph(Protocol):
    def add_node(self, label: str, content: str, source_document_id: str,
                 confidence: float = 1.0, metadata: Optional[Dict] = None) -> KGNode:
        """Create a typed, provenance-tracked node."""
        ...
    
    def add_edge(self, source_id: str, target_id: str, relationship: str,
                 weight: float = 1.0, established_by: str = "system") -> Optional[KGEdge]:
        """Create a typed, weighted edge between two nodes."""
        ...
    
    def find_reasoning_path(self, source_id: str, target_id: str,
                            relationship_filter: Optional[List[str]] = None) -> List[KGNode]:
        """Find an explicit, auditable reasoning path."""
        ...
    
    def apply_temporal_decay(self, decay_factor: float = 0.95) -> None:
        """Apply decay to unaccessed nodes."""
        ...
    
    def prune_low_confidence_nodes(self, threshold: float = 0.1) -> List[str]:
        """Remove nodes below confidence threshold. Returns pruned IDs."""
        ...
    
    def export_subgraph(self, node_ids: List[str]) -> Dict[str, Any]:
        """Export a subgraph for inspection or audit."""
        ...
```

---

## Dependencies

| Dependency | Required | Purpose | Fallback |
|---|---|---|---|
| ChromaDB | Yes (dev) | Vector persistence | None (hard fail if corrupt) |
| Qdrant | Optional (prod) | Production vector store | ChromaDB |
| Neo4j | Optional (prod) | Persistent graph storage | In-memory NetworkX |
| NetworkX | Yes | In-memory graph reasoning | None |
| Ollama (nomic-embed-text) | Yes | Embedding generation | None (ingestion fails) |
| spaCy | Yes | Entity extraction | Regex fallback (reduced quality) |

---

## Failure Modes

| Failure | Detection | Behavior |
|---|---|---|
| ChromaDB directory corrupt | `chromadb` exception on init | Fall back to empty store. Log warning. |
| Neo4j unreachable | Connection timeout | Fall back to in-memory NetworkX. Degrades gracefully. |
| Embedding model unavailable | Ollama 404 at embed time | `RuntimeError`. Cannot ingest new documents. Existing retrieval works. |
| spaCy model missing | Import error | Fall back to regex-based entity extraction. Reduced quality. |
| Disk full (persistence) | OS error on write | `RuntimeError`. In-memory operation continues until restart. |

### Graceful Degradation Hierarchy

1. Full capability: ChromaDB + Neo4j + Ollama embeddings + spaCy
2. Reduced persistence: ChromaDB + NetworkX (no graph persistence across restarts)
3. Reduced quality: ChromaDB + NetworkX + regex entity extraction
4. Read-only: Existing vectors + NetworkX (no new ingestion)

Level 4 is the minimum viable state. Below that, the system cannot function.

---

## Implementation Reference

### Vector Store (ChromaDB)

```python
# sovereign/memory/vector_store.py

import chromadb
from chromadb.config import Settings
from typing import List, Dict, Any, Optional


class SovereignVectorStore:
    def __init__(self, config: Dict[str, Any]):
        self.persist_directory = config.get("persist_directory", "./data/chromadb")
        self.collection_name = config.get("collection_name", "sovereign_documents")
        
        self.client = chromadb.PersistentClient(
            path=self.persist_directory,
            settings=Settings(anonymized_telemetry=False)
        )
        self.collection = self.client.get_or_create_collection(
            name=self.collection_name,
            metadata={"hnsw:space": "cosine"}
        )

    def embed_and_store(self, documents: List[Dict[str, Any]]) -> List[str]:
        import uuid
        from datetime import datetime
        
        doc_ids = []
        for doc in documents:
            doc_id = doc.get("id", str(uuid.uuid4()))
            self.collection.add(
                documents=[doc["content"]],
                metadatas=[{
                    "source": doc.get("source", "unknown"),
                    "doc_type": doc.get("doc_type", "text"),
                    "created_at": datetime.utcnow().isoformat(),
                    "provenance": doc.get("provenance", "")
                }],
                ids=[doc_id]
            )
            doc_ids.append(doc_id)
        return doc_ids

    def query(self, query_text: str, n_results: int = 10,
              where_filter: Optional[Dict] = None) -> List[Dict[str, Any]]:
        results = self.collection.query(
            query_texts=[query_text],
            n_results=n_results,
            where=where_filter,
            include=["documents", "metadatas", "distances"]
        )
        return [
            {
                "id": results["ids"][0][i],
                "content": results["documents"][0][i],
                "metadata": results["metadatas"][0][i],
                "relevance_score": 1.0 - results["distances"][0][i]
            }
            for i in range(len(results["ids"][0]))
        ]

    def delete(self, document_ids: List[str]) -> None:
        self.collection.delete(ids=document_ids)
```

### Knowledge Graph (NetworkX)

```python
# sovereign/memory/knowledge_graph.py

import networkx as nx
from typing import Dict, List, Optional, Any
from datetime import datetime
import uuid


class SovereignKnowledgeGraph:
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
                    self.config.get("neo4j_password", "sovereign")
                )
            )
        except Exception:
            self._neo4j_driver = None

    def add_node(self, label: str, content: str, source_document_id: str,
                 confidence: float = 1.0, metadata: Optional[Dict] = None) -> KGNode:
        node = KGNode(
            id=str(uuid.uuid4()),
            label=label,
            content=content,
            source_document_id=source_document_id,
            confidence=confidence,
            metadata=metadata or {}
        )
        self.nodes[node.id] = node
        self.in_memory_graph.add_node(
            node.id, label=label, content=content, confidence=confidence
        )
        if self._neo4j_driver:
            self._persist_node_to_neo4j(node)
        return node

    def add_edge(self, source_id: str, target_id: str, relationship: str,
                 weight: float = 1.0, established_by: str = "system") -> Optional[KGEdge]:
        if source_id not in self.nodes or target_id not in self.nodes:
            return None
        edge = KGEdge(
            id=str(uuid.uuid4()),
            source_id=source_id,
            target_id=target_id,
            relationship=relationship,
            weight=weight,
            established_by=established_by
        )
        self.edges.append(edge)
        self.in_memory_graph.add_edge(
            source_id, target_id, relationship=relationship, weight=weight
        )
        if self._neo4j_driver:
            self._persist_edge_to_neo4j(edge)
        return edge

    def find_reasoning_path(self, source_id: str, target_id: str,
                             relationship_filter: Optional[List[str]] = None) -> List[KGNode]:
        try:
            path_ids = nx.shortest_path(self.in_memory_graph, source_id, target_id)
            path_nodes = [self.nodes[nid] for nid in path_ids if nid in self.nodes]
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
        nodes_to_prune = [nid for nid, n in self.nodes.items() if n.confidence < threshold]
        for nid in nodes_to_prune:
            self.in_memory_graph.remove_node(nid)
            pruned_ids.append(nid)
            del self.nodes[nid]
        return pruned_ids

    def export_subgraph(self, node_ids: List[str]) -> Dict[str, Any]:
        subgraph_nodes = {nid: self.nodes[nid] for nid in node_ids if nid in self.nodes}
        subgraph_edges = [e for e in self.edges if e.source_id in node_ids and e.target_id in node_ids]
        return {
            "nodes": [vars(n) for n in subgraph_nodes.values()],
            "edges": [vars(e) for e in subgraph_edges],
            "exported_at": datetime.utcnow().isoformat()
        }
```

---

## Cross-References

| Document | Relationship |
|---|---|
| `/docs/10-knowledge-graph/design.md` | Detailed knowledge graph design |
| `/docs/11-vector-store/design.md` | Detailed vector store design |
| `/docs/15-data-models/core.md` | KGNode, KGEdge, VectorDocument schemas |
| `/docs/16-config/system_config.md` | `graph_config` and `vector_config` schemas |
| `/docs/06-orchestration-layer/moe_router.md` | Orchestrator consumes memory context |