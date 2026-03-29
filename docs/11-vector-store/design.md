# SOVEREIGN: Vector Store Design

## Purpose

The vector store provides dense semantic similarity retrieval across document corpora. It answers the question: "What documents are most relevant to this query?" by comparing high-dimensional embedding vectors. The vector store is the search index of SOVEREIGN's memory — it surfaces candidates that the knowledge graph then contextualizes.

## Responsibility

- Generate and persist dense vector embeddings for ingested documents
- Provide semantic similarity search with relevance scoring
- Store metadata alongside embeddings for filtering and provenance
- Support collection isolation for multi-tenant document sets

## Scope Boundaries

The vector store does NOT:
- Store or reason about relationships between documents (Knowledge Graph responsibility)
- Generate embeddings (delegates to Ollama embedding model via API)
- Interpret search results (Reasoning Layer responsibility)
- Decide what to search for (Orchestrator responsibility)

---

## Technology Selection

| Environment | Backend | Rationale |
|---|---|---|
| Development | ChromaDB (PersistentClient) | File-backed, no server required, zero config |
| Production | Qdrant (local server) | Higher throughput, better filtering, production-grade |
| Air-gap | ChromaDB | No network dependency at all |

Both implement the same `VectorStore` protocol. Swapping requires changing only the initialization code.

---

## Data Model

### VectorDocument

```python
@dataclass
class VectorDocument:
    id: str                             # UUID v4 or user-provided
    content: str                        # Raw text content
    metadata: Dict[str, Any]            # See metadata schema below
```

### Metadata Schema

```python
{
    "source": str,                      # File path or URL
    "doc_type": str,                    # "text" | "code" | "pdf" | "markdown" | "json"
    "created_at": str,                  # ISO 8601 timestamp
    "provenance": str,                  # Origin description
    "chunk_index": int,                 # For chunked documents (0-based)
    "parent_document_id": str           # For chunked documents
}
```

### VectorQueryResult

```python
@dataclass
class VectorQueryResult:
    id: str                             # Document ID
    content: str                        # Matched content
    metadata: Dict[str, Any]            # Document metadata
    relevance_score: float              # 0.0–1.0 (1.0 - cosine_distance)
    distance: float                     # Raw cosine distance
```

---

## Embedding Generation

### Model

- Default: `nomic-embed-text` (via Ollama)
- Dimensions: 768
- Context window: 8192 tokens

### Embedding Pipeline

```
Document content
    │
    ▼
Chunking (if content > 8192 tokens)
    │
    ▼
HTTP POST to Ollama /api/embeddings
    │
    ▼
[float, float, ..., float]  (768 dimensions)
    │
    ▼
Store in vector index with metadata
```

### Chunking Strategy

Documents exceeding the embedding context window are split into overlapping chunks:

```python
def chunk_document(content: str, chunk_size: int = 4000, overlap: int = 200) -> List[str]:
    """
    Split document into overlapping chunks for embedding.
    
    Overlap ensures context continuity at chunk boundaries.
    A query matching the boundary region will retrieve both adjacent chunks.
    """
    chunks = []
    start = 0
    while start < len(content):
        end = start + chunk_size
        chunks.append(content[start:end])
        start = end - overlap
    return chunks
```

Each chunk becomes a separate vector document with:
- Unique ID: `{parent_id}-chunk-{index}`
- `chunk_index` metadata
- `parent_document_id` metadata

---

## Interfaces

### VectorStore Protocol

```python
from typing import Protocol, List, Dict, Any, Optional

class VectorStore(Protocol):
    def embed_and_store(self, documents: List[Dict[str, Any]]) -> List[str]:
        """Embed documents and persist to local vector store.
        
        Args:
            documents: List of dicts with keys: id (optional), content, source, doc_type, provenance
            
        Returns:
            List of document IDs assigned to stored embeddings
        """
        ...
    
    def query(self, query_text: str, n_results: int = 10,
              where_filter: Optional[Dict] = None) -> List[Dict[str, Any]]:
        """Semantic search over local embeddings.
        
        Args:
            query_text: Natural language query
            n_results: Maximum number of results to return
            where_filter: Metadata filter (e.g., {"doc_type": "code"})
            
        Returns:
            List of result dicts with: id, content, metadata, relevance_score
        """
        ...
    
    def delete(self, document_ids: List[str]) -> None:
        """Remove documents by ID."""
        ...
    
    def count(self) -> int:
        """Return total document count in collection."""
        ...
```

---

## Implementation: ChromaDB

```python
# sovereign/memory/vector_store.py

import chromadb
from chromadb.config import Settings
from typing import List, Dict, Any, Optional
import uuid
from datetime import datetime


class SovereignVectorStore:
    """
    Local-first vector store with zero cloud dependency.
    
    ChromaDB in development (file-backed, no server required).
    Qdrant in production (local server, same guarantee).
    
    The embeddings are yours. The index is yours.
    Nothing is sent to an external endpoint.
    """

    def __init__(self, config: Dict[str, Any]):
        self.persist_directory = config.get("persist_directory", "./data/chromadb")
        self.collection_name = config.get("collection_name", "sovereign_documents")
        self.embedding_model = config.get("embedding_model", "nomic-embed-text")
        
        # File-backed persistence: data survives restarts on your hardware
        self.client = chromadb.PersistentClient(
            path=self.persist_directory,
            settings=Settings(anonymized_telemetry=False)  # Explicit: no telemetry
        )
        self.collection = self.client.get_or_create_collection(
            name=self.collection_name,
            metadata={"hnsw:space": "cosine"}
        )

    def embed_and_store(self, documents: List[Dict[str, Any]]) -> List[str]:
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

    def count(self) -> int:
        return self.collection.count()
```

---

## Implementation: Qdrant (Production)

```python
# sovereign/memory/vector_store_qdrant.py

from qdrant_client import QdrantClient
from qdrant_client.models import VectorParams, Distance, PointStruct
from typing import List, Dict, Any, Optional
import uuid
from datetime import datetime


class QdrantVectorStore:
    """
    Production-grade vector store using Qdrant.
    
    Runs as a local server (docker or binary).
    No cloud dependency. Same sovereignty guarantee.
    """

    def __init__(self, config: Dict[str, Any]):
        self.host = config.get("qdrant_host", "localhost")
        self.port = config.get("qdrant_port", 6333)
        self.collection_name = config.get("collection_name", "sovereign_documents")
        
        self.client = QdrantClient(host=self.host, port=self.port)
        
        # Create collection if not exists
        collections = [c.name for c in self.client.get_collections().collections]
        if self.collection_name not in collections:
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=VectorParams(size=768, distance=Distance.COSINE)
            )

    def embed_and_store(self, documents: List[Dict[str, Any]]) -> List[str]:
        # Implementation delegates embedding to Ollama, then stores vectors
        pass  # Full implementation in production deployment

    def query(self, query_text: str, n_results: int = 10,
              where_filter: Optional[Dict] = None) -> List[Dict[str, Any]]:
        pass  # Full implementation in production deployment

    def delete(self, document_ids: List[str]) -> None:
        self.client.delete(
            collection_name=self.collection_name,
            points_selector=document_ids
        )

    def count(self) -> int:
        return self.client.get_collection(self.collection_name).points_count
```

---

## Telemetry: Explicit Zero

ChromaDB ships with anonymized telemetry enabled by default. SOVEREIGN explicitly disables this:

```python
Settings(anonymized_telemetry=False)
```

This is not a privacy preference. It is an architectural invariant. If telemetry cannot be disabled, the component cannot be used.

---

## Query Flow

```
1. Query string received from Orchestrator
     │
     ▼
2. Query embedding (HTTP POST to Ollama /api/embeddings)
     │
     ▼
3. ChromaDB collection.query(query_embedding, n_results=10)
     │
     ▼
4. Results include: ids, documents, metadatas, distances
     │
     ▼
5. Convert distances to relevance scores: relevance = 1.0 - distance
     │
     ▼
6. Return VectorQueryResult list to Orchestrator
     │
     ▼
7. Orchestrator constructs query-scoped KG from results
```

---

## Filtering

ChromaDB supports metadata filtering via `where` parameter:

```python
# Filter by document type
results = store.query(
    "knowledge graph design",
    n_results=5,
    where_filter={"doc_type": "markdown"}
)

# Filter by source
results = store.query(
    "persona evolution",
    where_filter={"source": {"$eq": "./docs/09-persona-system/"}}
)
```

Qdrant supports more complex filtering (range, geo, nested) for production use.

---

## Persistence and Recovery

### ChromaDB

- Data persisted to `persist_directory` (default: `./data/chromadb`)
- Collection state survives process restarts
- Corrupt directory: falls back to empty store, logs warning

### Qdrant

- Data persisted to Qdrant's internal storage
- Snapshots available for backup/restore
- Unreachable: logs error, no fallback (production should monitor)

---

## Failure Modes

| Failure | Detection | Behavior |
|---|---|---|
| ChromaDB directory corrupt | Exception on init | Fall back to empty store. Log warning. |
| Ollama embedding model unavailable | Ollama 404 | `RuntimeError`. Cannot embed new documents. |
| Ollama timeout during embedding | HTTP timeout | `TimeoutError`. Retry once, then fail. |
| Disk full | OS error on write | `RuntimeError`. In-memory operation continues. |
| Duplicate document ID | ChromaDB exception | Overwrite existing document. Log warning. |
| Qdrant server unreachable | Connection refused | `RuntimeError`. Use ChromaDB fallback if configured. |

---

## Performance Characteristics

| Operation | ChromaDB (file) | Qdrant (local) | Notes |
|---|---|---|---|
| Embed 1 document | ~200ms | ~200ms | Dominated by Ollama embedding time |
| Query (10 results) | ~5ms | ~2ms | HNSW index lookup |
| Query (100 results) | ~15ms | ~5ms | Linear in result count |
| Insert 1000 documents | ~3min | ~2min | Dominated by embedding time |
| Collection load (startup) | ~500ms | ~200ms | Index deserialization |

Query performance is sub-linear (HNSW index). Insert performance is linear in document count and dominated by embedding generation.

---

## Cross-References

| Document | Relationship |
|---|---|
| `/docs/03-memory-layer/overview.md` | Memory layer architecture |
| `/docs/10-knowledge-graph/design.md` | Knowledge graph (receives vector results) |
| `/docs/15-data-models/core.md` | VectorDocument, VectorQueryResult schemas |
| `/docs/16-config/system_config.md` | `vector_config` schema |
| `/docs/02-inference-layer/local_inference.md` | Ollama provides embedding model |