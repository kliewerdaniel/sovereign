# SOVEREIGN: Knowledge Graph Design

## Purpose

The knowledge graph is the relational memory substrate of SOVEREIGN. It stores explicit semantic relationships between concepts, claims, documents, agents, and events. Unlike vector similarity (which answers "what is similar?"), the knowledge graph answers "how are these things connected?" and "what is the evidence chain for this conclusion?"

## Responsibility

- Store typed, directional relationships between knowledge entities
- Provide multi-hop reasoning path traversal with full provenance
- Track confidence scores that decay over time and update via evaluation
- Support temporal decay and pruning for memory lifecycle management
- Persist state via Neo4j (production) with NetworkX in-memory layer (query-scoped)

## Scope Boundaries

The knowledge graph does NOT:
- Perform similarity search (Vector Store responsibility)
- Interpret relationship semantics (Reasoning Layer responsibility)
- Decide what to query (Orchestrator responsibility)
- Generate embeddings (Inference Layer responsibility)

---

## Graph Schema

### Node Types

| Label | Description | Example |
|---|---|---|
| `CONCEPT` | An abstract idea or entity | "Mixture of Experts", "Temporal Decay" |
| `CLAIM` | A specific assertion that can be evaluated | "Local inference is faster than cloud for 7B models" |
| `DOCUMENT` | A source document in the system | "/docs/architecture.md" |
| `AGENT` | A persona or reasoning agent | "Analytical Coder", "Critical Reviewer" |
| `EVENT` | A timestamped occurrence | "Persona pruned at 2026-03-29T14:00:00Z" |

### Edge Types

| Relationship | Direction | Semantics |
|---|---|---|
| `CAUSES` | A → B | A causally leads to B |
| `SUPPORTS` | A → B | A provides evidence for B |
| `CONTRADICTS` | A ↔ B | A conflicts with B (bidirectional) |
| `PRECEDES` | A → B | A temporally precedes B |
| `DERIVES_FROM` | A → B | A is derived from B |
| `RELATED_TO` | A ↔ B | Generic association (bidirectional) |
| `CONTAINS` | A → B | A conceptually contains B |
| `IMPLEMENTS` | A → B | A is an implementation of B |

### Edge Properties

Every edge carries:
- `weight` (0.0–1.0): Relationship strength
- `established_by`: Agent ID or document ID that created this edge
- `created_at`: ISO 8601 timestamp

---

## Node Data Model

```python
@dataclass
class KGNode:
    id: str                             # UUID v4
    label: str                          # CONCEPT | CLAIM | DOCUMENT | AGENT | EVENT
    content: str                        # Human-readable representation
    source_document_id: str             # Provenance anchor
    confidence: float = 1.0             # 0.0–1.0, updated by evaluation loop
    access_count: int = 0               # Used by LRU-style pruning
    decay_coefficient: float = 0.95     # Per-session relevance decay
    created_at: str                     # ISO 8601
    last_accessed_at: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
```

### Confidence Lifecycle

```
confidence = 1.0 (at creation)
    │
    ▼ [per session: multiply by decay_factor if not accessed]
    │
    ▼ [per query: updated by evaluation loop based on grounding score]
    │
    ▼ [if < prune_threshold: pruned from graph]
```

### Access Tracking

Every time a node participates in a reasoning path:
- `access_count` increments by 1
- `last_accessed_at` updates to current UTC timestamp

This protects recently-used nodes from temporal decay.

---

## Edge Data Model

```python
@dataclass
class KGEdge:
    id: str                             # UUID v4
    source_id: str                      # KGNode.id of source
    target_id: str                      # KGNode.id of target
    relationship: str                   # Relationship type
    weight: float = 1.0                 # 0.0–1.0
    established_by: str = "system"      # Who created this edge
    created_at: str                     # ISO 8601
    metadata: Dict[str, Any] = field(default_factory=dict)
```

### Edge Weight Semantics

- `1.0`: Strongly established relationship (multiple sources, direct evidence)
- `0.5–0.9`: Moderate confidence (single source, inferred)
- `0.1–0.4`: Weak relationship (co-occurrence, heuristic)
- `< 0.1`: Candidate for pruning

---

## Graph Construction

### Ingestion Pipeline

```python
def ingest_document(self, document: Dict[str, Any]) -> List[str]:
    """Convert a document into graph nodes and edges."""
    
    # 1. Create DOCUMENT node
    doc_node = self.add_node(
        label="DOCUMENT",
        content=document["content"][:500],
        source_document_id=document["id"],
        confidence=1.0,
        metadata={"source": document.get("source"), "doc_type": document.get("doc_type")}
    )
    
    # 2. Extract entities (via spaCy)
    entities = self._extract_entities(document["content"])
    
    # 3. Create CONCEPT nodes for each entity
    entity_nodes = []
    for entity in entities:
        concept_node = self.add_node(
            label="CONCEPT",
            content=entity["text"],
            source_document_id=document["id"],
            confidence=0.9,
            metadata={"entity_type": entity["label"]}
        )
        entity_nodes.append(concept_node)
        
        # 4. Link document to concept
        self.add_edge(
            doc_node.id, concept_node.id,
            relationship="CONTAINS",
            weight=0.8,
            established_by=document["id"]
        )
    
    # 5. Create CLAIM nodes for key assertions
    claims = self._extract_claims(document["content"])
    for claim in claims:
        claim_node = self.add_node(
            label="CLAIM",
            content=claim,
            source_document_id=document["id"],
            confidence=0.7
        )
        self.add_edge(
            doc_node.id, claim_node.id,
            relationship="SUPPORTS",
            weight=0.6,
            established_by=document["id"]
        )
    
    # 6. Link co-occurring entities
    for i in range(len(entity_nodes) - 1):
        for j in range(i + 1, len(entity_nodes)):
            self.add_edge(
                entity_nodes[i].id, entity_nodes[j].id,
                relationship="RELATED_TO",
                weight=0.3,
                established_by=document["id"]
            )
    
    return [doc_node.id] + [n.id for n in entity_nodes]
```

### Query-Scoped Graph Construction

When the Orchestrator retrieves vector results, it constructs a query-scoped graph:

```python
def build_query_graph(self, query: str, vector_results: List[Dict]) -> List[str]:
    """Construct a query-scoped knowledge graph from retrieved documents."""
    node_ids = []
    
    # Create DOCUMENT nodes for each vector result
    for result in vector_results:
        node = self.add_node(
            label="DOCUMENT",
            content=result["content"][:500],
            source_document_id=result["id"],
            confidence=result["relevance_score"]
        )
        node_ids.append(node.id)
    
    # Connect related documents with RELATED_TO edges
    for i in range(len(node_ids) - 1):
        self.add_edge(
            node_ids[i], node_ids[i + 1],
            relationship="RELATED_TO",
            weight=0.5,
            established_by="query_construction"
        )
    
    # Query existing KG for known relationships between these nodes
    for i in range(len(node_ids)):
        for j in range(i + 1, len(node_ids)):
            existing_paths = self.find_reasoning_path(node_ids[i], node_ids[j])
            if existing_paths:
                # Strengthen edge if relationship already exists
                self.add_edge(
                    node_ids[i], node_ids[j],
                    relationship="RELATED_TO",
                    weight=0.7,
                    established_by="graph_inference"
                )
    
    return node_ids
```

---

## Reasoning Path Traversal

The core reasoning operation in the knowledge graph is path traversal: finding an explicit chain of evidence between two nodes.

```python
def find_reasoning_path(self, source_id: str, target_id: str,
                         relationship_filter: Optional[List[str]] = None) -> List[KGNode]:
    """
    Find an explicit, auditable reasoning path between two nodes.
    
    This is not similarity search. This is structured inference.
    The path returned is a chain of evidence, not a probability distribution.
    """
    try:
        path_ids = nx.shortest_path(self.in_memory_graph, source_id, target_id)
        path_nodes = [self.nodes[nid] for nid in path_ids if nid in self.nodes]
        
        if relationship_filter:
            path_nodes = self._filter_path_by_relationship(path_ids, relationship_filter)
        
        # Update access counts — the memory knows it has been used
        for node in path_nodes:
            node.access_count += 1
            node.last_accessed_at = datetime.utcnow().isoformat()
        
        return path_nodes
    except (nx.NetworkXNoPath, nx.NodeNotFound):
        return []
```

### Path Filtering

```python
def _filter_path_by_relationship(self, path_ids: List[str],
                                  allowed_relationships: List[str]) -> List[KGNode]:
    """Filter path to only include edges of specified relationship types."""
    filtered = []
    for i in range(len(path_ids) - 1):
        edge_data = self.in_memory_graph.get_edge_data(path_ids[i], path_ids[i + 1])
        if edge_data and edge_data.get("relationship") in allowed_relationships:
            if path_ids[i] in self.nodes:
                filtered.append(self.nodes[path_ids[i]])
    return filtered
```

---

## Temporal Decay

### Decay Application

```python
def apply_temporal_decay(self, decay_factor: float = 0.95):
    """
    Apply temporal decay to all node confidence scores.
    
    Design philosophy: memory that is never accessed should fade.
    The system forgets gracefully, not catastrophically.
    Forgetting is not failure. It is discernment.
    """
    for node in self.nodes.values():
        if node.last_accessed_at is None:
            node.confidence *= decay_factor
            node.confidence = max(0.01, node.confidence)
```

### Decay Schedule

- Applied at end of each orchestration session
- Only affects nodes with `last_accessed_at is None` (not accessed this session)
- `decay_coefficient` (default 0.95) controls rate
- Floor at 0.01 (never fully zero to allow potential recovery)

---

## Pruning

```python
def prune_low_confidence_nodes(self, threshold: float = 0.1) -> List[str]:
    """
    Remove nodes whose confidence has decayed below the threshold.
    Returns list of pruned node IDs for audit logging.
    
    What is pruned is not destroyed — it is archived.
    Sovereignty includes the right to forget deliberately.
    """
    pruned_ids = []
    nodes_to_prune = [nid for nid, node in self.nodes.items() if node.confidence < threshold]
    
    for nid in nodes_to_prune:
        self.in_memory_graph.remove_node(nid)
        pruned_ids.append(nid)
        del self.nodes[nid]
    
    return pruned_ids
```

### Pruning Audit Record

Every pruning operation emits an audit entry:

```json
{
  "timestamp": "2026-03-29T14:00:00.000Z",
  "entry_type": "pruning",
  "data": {
    "component": "knowledge_graph",
    "pruned_count": 12,
    "pruned_ids": ["uuid-1", "uuid-2", "..."],
    "threshold": 0.1
  }
}
```

---

## Persistence: Neo4j + NetworkX Dual Layer

### Architecture

```
┌─────────────────────────────────────────┐
│         NetworkX (In-Memory)            │
│  • Fast query-scoped reasoning          │
│  • Shortest path computation            │
│  • All active nodes/edges               │
├─────────────────────────────────────────┤
│           Neo4j (Persistent)            │
│  • Durable storage across restarts      │
│  • Complex Cypher queries               │
│  • Production-scale graph operations    │
└─────────────────────────────────────────┘
```

### Write Path

Every node/edge creation writes to both:
1. In-memory NetworkX graph (immediate)
2. Neo4j (async, best-effort)

### Read Path

All reasoning operations use NetworkX. Neo4j is only consulted for:
- Initial graph loading at startup
- Complex analytical queries
- Graph export for external analysis

### Degradation

If Neo4j is unreachable:
1. Log warning
2. Continue with in-memory NetworkX only
3. Graph state lost on restart (no persistence)

---

## Export for Audit

```python
def export_subgraph(self, node_ids: List[str]) -> Dict[str, Any]:
    """Export a subgraph for inspection, audit, or external analysis."""
    subgraph_nodes = {nid: self.nodes[nid] for nid in node_ids if nid in self.nodes}
    subgraph_edges = [e for e in self.edges if e.source_id in node_ids and e.target_id in node_ids]
    
    return {
        "nodes": [vars(n) for n in subgraph_nodes.values()],
        "edges": [vars(e) for e in subgraph_edges],
        "exported_at": datetime.utcnow().isoformat()
    }
```

The exported subgraph is a self-contained JSON structure that can be:
- Inspected in the knowledge graph visualization UI
- Included in audit reports
- Exported for external analysis
- Used for debugging reasoning paths

---

## Failure Modes

| Failure | Detection | Behavior |
|---|---|---|
| Neo4j unreachable | Connection timeout at init | Fall back to in-memory only. Log warning. |
| Node ID collision | UUID collision (astronomically unlikely) | Overwrite existing node. Log warning. |
| Cycle in reasoning path | `nx.shortest_path` returns cycle | Return empty path. Log error. |
| Corrupt Neo4j data | Cypher query error | Skip corrupt nodes. Continue with valid data. |
| Memory exhaustion (large graphs) | OS memory limit | Prune aggressively. Log error. |

---

## Cross-References

| Document | Relationship |
|---|---|
| `/docs/03-memory-layer/overview.md` | Memory layer architecture |
| `/docs/11-vector-store/design.md` | Vector store (feeds into KG) |
| `/docs/15-data-models/core.md` | KGNode, KGEdge data models |
| `/docs/16-config/system_config.md` | `graph_config` schema |
| `/docs/06-orchestration-layer/moe_router.md` | Orchestrator consumes KG paths |
| `/docs/18-audit-and-compliance/` | Audit logging for pruning operations |