# SOVEREIGN: API Layer

## Purpose

The API Layer is the HTTP/WebSocket interface between the frontend (Layer 7) and the orchestration engine (Layer 5). It validates payloads, manages sessions, streams responses, and exposes the full SOVEREIGN capability through a RESTful API with WebSocket streaming support.

## Responsibility

- Accept and validate HTTP POST/GET requests
- Accept WebSocket connections for streaming queries
- Serialize/deserialize request and response payloads
- Expose orchestration, persona, document, audit, and health endpoints
- Emit request-level audit logs
- Apply CORS policy

## Scope Boundaries

The API Layer does NOT:
- Execute queries (delegates to Orchestrator)
- Manage persona lifecycle (delegates to Persona Engine via Orchestrator)
- Ingest documents directly (delegates to Memory Layer via Orchestrator)
- Render UI (Interface Layer responsibility)

---

## Technology

- **Framework:** FastAPI
- **Server:** Uvicorn (ASGI)
- **Validation:** Pydantic models
- **Streaming:** WebSocket via FastAPI native support
- **CORS:** FastAPI CORS middleware

---

## Endpoints

### POST /query

Execute the full 8-phase orchestration pipeline.

**Request:**
```json
{
  "query": "Explain the MoE routing strategy",
  "session_id": "optional-uuid",
  "persona_override": ["analytical-id"],
  "domain_hint": "architecture",
  "stream": false
}
```

**Response:**
```json
{
  "response": "Synthesized response text...",
  "evaluation": {
    "composite_score": 0.88,
    "grounding_score": 0.85,
    "coherence_score": 0.92,
    "hallucination_penalty": 0.05
  },
  "provenance": {
    "source_documents": ["./docs/architecture.md"],
    "activated_personas": ["Analytical", "Technical"],
    "flagged_claims": []
  },
  "execution_trace": {
    "execution_id": "uuid",
    "query": "...",
    "session_id": "...",
    "started_at": "...",
    "completed_at": "...",
    "phases": [...]
  }
}
```

### WebSocket /query/stream

Streaming query with real-time token delivery.

**Connect:** `ws://localhost:8000/query/stream`

**Send:**
```json
{
  "query": "Explain temporal decay in the knowledge graph",
  "session_id": "optional-uuid"
}
```

**Receive (streaming):**
```json
{"token": "Temporal", "done": false}
{"token": " decay", "done": false}
{"token": " is", "done": false}
...
{"token": "", "done": true}
```

### POST /documents/ingest

Ingest documents into the memory substrate.

**Request:**
```json
{
  "documents": [
    {
      "content": "Document text here...",
      "source": "./path/to/file.md",
      "doc_type": "markdown",
      "provenance": "Uploaded via API"
    }
  ],
  "collection": "default",
  "extract_entities": true,
  "build_graph_edges": true
}
```

**Response:**
```json
{
  "ingested_count": 1,
  "document_ids": ["uuid-1"],
  "collection": "default"
}
```

### GET /personas

List all personas with their current lifecycle state and performance metrics.

**Response:**
```json
{
  "active": {
    "persona-uuid": {
      "name": "Analytical",
      "status": "active",
      "expertise": ["research", "analysis"],
      "average_score": 0.85,
      "total_queries": 234,
      "version": 47
    }
  },
  "cold_storage": {
    "persona-uuid-2": {
      "name": "Old Persona",
      "status": "pruned"
    }
  }
}
```

### POST /personas/{persona_id}/recall

Attempt to recall a pruned persona from cold storage.

**Request:**
```json
{
  "query_context": "knowledge graph temporal decay"
}
```

**Response:**
```json
{
  "recalled": true,
  "persona_name": "Graph Specialist",
  "persona_id": "uuid"
}
```

### GET /audit/log

Retrieve the most recent audit log entries.

**Query params:** `limit` (default: 50)

**Response:**
```json
{
  "entries": [
    {
      "timestamp": "2026-03-29T14:00:00.000Z",
      "entry_type": "request",
      "request_id": "abc-123",
      "data": { ... }
    }
  ],
  "total_count": 1234
}
```

### GET /health

System health and configuration summary.

**Response:**
```json
{
  "status": "sovereign",
  "inference_mode": "ollama",
  "cloud_dependency": false,
  "telemetry": false
}
```

---

## Request/Response Models

```python
# sovereign/api/models.py

from pydantic import BaseModel, Field
from typing import Dict, Any, Optional, List
import uuid


class QueryRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=10000)
    session_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    persona_override: Optional[List[str]] = None
    domain_hint: Optional[str] = None
    stream: bool = False


class DocumentIngestRequest(BaseModel):
    documents: List[Dict[str, Any]]
    collection: Optional[str] = "default"
    extract_entities: bool = True
    build_graph_edges: bool = True
```

---

## Application Setup

```python
# sovereign/api/main.py

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import yaml


def load_config(path: str = "./config/sovereign.yaml") -> Dict[str, Any]:
    with open(path) as f:
        return yaml.safe_load(f)


config = load_config()

app = FastAPI(
    title="SOVEREIGN API",
    description="Self-owned local-first AI orchestration. No cloud. No telemetry.",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.get("cors_origins", ["http://localhost:3000"]),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

orchestrator = MoEOrchestrator(config)
```

---

## CORS Configuration

```yaml
api_config:
  host: "0.0.0.0"
  port: 8000
  cors_origins:
    - "http://localhost:3000"
```

In production, `cors_origins` should be set to the actual frontend domain.

---

## Failure Modes

| Failure | Behavior |
|---|---|
| Invalid request payload | 422 Unprocessable Entity with validation errors |
| Orchestration exception | 500 Internal Server Error with error detail |
| WebSocket connection lost | Cleanup session. Log disconnection. |
| Audit log read failure | 500 Internal Server Error |
| Port already in use | Uvicorn fails at startup with clear error |

---

## Cross-References

| Document | Relationship |
|---|---|
| `/docs/06-orchestration-layer/moe_router.md` | Orchestrator is the execution backend |
| `/docs/08-interface-layer/` | Frontend consumes these endpoints |
| `/docs/15-data-models/core.md` | QueryRequest, IngestResponse schemas |
| `/docs/16-config/system_config.md` | `api_config` schema |