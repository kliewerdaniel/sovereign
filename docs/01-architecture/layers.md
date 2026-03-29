# SOVEREIGN: Architecture Layers

## Purpose

This document defines the seven layers of the SOVEREIGN architecture in detail: their responsibilities, interfaces, data contracts, dependencies, and failure modes. This is the authoritative reference for inter-layer communication.

## Responsibility

- Define the contract between every pair of adjacent layers
- Specify the data types that cross layer boundaries
- Document the dependency direction (always downward; never upward)
- Enumerate failure modes per layer

## Non-Negotiable Invariants

1. Every request traverses all seven layers in order. No short-circuiting.
2. Governance Layer (4) cannot be bypassed. It has two touch points: pre-check (before reasoning) and post-check (after synthesis).
3. No layer directly imports another layer's internal modules. Communication is through defined interfaces only.
4. The Inference Layer (1) is the only layer that contacts external processes (Ollama/llama.cpp). All other layers are pure logic.

---

## Layer 1: Inference Layer

### Responsibility
Execute local model inference. Provide a unified interface to Ollama (HTTP) and llama.cpp (subprocess). Guarantee that no request leaves the host machine.

### Inputs
- Prompt string (from Layer 3 or Layer 5)
- System prompt string
- Model name (resolved from model registry)
- Generation parameters: temperature, seed, max_tokens

### Outputs
- Complete response text (synchronous)
- Token stream (WebSocket/streaming)
- Inference metadata: model used, latency_ms, seed, token_count

### Interfaces

```python
class InferenceEngine(Protocol):
    def generate(self, prompt: str, system_prompt: str, model: str,
                 temperature: float, max_tokens: int, seed: int) -> str: ...
    def generate_stream(self, prompt: str, system_prompt: str,
                        model: str) -> Generator[str, None, None]: ...
    def route_to_specialist(self, task_type: str, prompt: str,
                            system_prompt: str) -> str: ...
    def list_available_models(self) -> List[Dict[str, Any]]: ...
```

### Dependencies
- Ollama daemon (running on localhost:11434) or llama.cpp binary
- Model files on local filesystem
- Model registry configuration (`config/sovereign.yaml` → `inference_config.model_registry`)

### Failure Modes
| Failure | Behavior |
|---|---|
| Ollama not running | `RuntimeError` at initialization. Hard fail. No cloud fallback. |
| Model not found | `ValueError` with model name and available models list |
| Timeout (>120s) | `TimeoutError`. Logged. Caller retries or fails. |
| Ollama returns error | Propagated as `RuntimeError` with Ollama error body |

### Extension Points
- Add new execution modes (e.g., vLLM, TGI) by implementing the `InferenceEngine` protocol
- Add model warm-up / preloading on startup
- Add model health check endpoint for monitoring

See: `/docs/02-inference-layer/local_inference.md`

---

## Layer 2: Memory Layer

### Responsibility
Persist and retrieve knowledge across two complementary substrates: a semantic knowledge graph for relational reasoning and a vector store for similarity retrieval. Provide temporal decay, pruning, and provenance tracking.

### Inputs (from Layer 5 or Layer 3)
- Query string (for retrieval)
- Document content (for ingestion)
- Node/edge definitions (for graph construction)

### Outputs
- Vector search results: `List[Dict]` with `id`, `content`, `metadata`, `relevance_score`
- Knowledge graph nodes: `KGNode` with `id`, `label`, `content`, `confidence`, `source_document_id`
- Reasoning paths: `List[KGNode]` representing an explicit chain of evidence

### Interfaces

```python
class VectorStore(Protocol):
    def embed_and_store(self, documents: List[Dict[str, Any]]) -> List[str]: ...
    def query(self, query_text: str, n_results: int,
              where_filter: Optional[Dict]) -> List[Dict[str, Any]]: ...
    def delete(self, document_ids: List[str]) -> None: ...

class KnowledgeGraph(Protocol):
    def add_node(self, label: str, content: str, source_document_id: str,
                 confidence: float, metadata: Optional[Dict]) -> KGNode: ...
    def add_edge(self, source_id: str, target_id: str, relationship: str,
                 weight: float, established_by: str) -> Optional[KGEdge]: ...
    def find_reasoning_path(self, source_id: str, target_id: str,
                            relationship_filter: Optional[List[str]]) -> List[KGNode]: ...
    def apply_temporal_decay(self, decay_factor: float) -> None: ...
    def prune_low_confidence_nodes(self, threshold: float) -> List[str]: ...
    def export_subgraph(self, node_ids: List[str]) -> Dict[str, Any]: ...
```

### Substrate Relationship
The vector store feeds the knowledge graph, not the other way around.

```
Ingestion Pipeline:
  Document → Embed → Store in Vector DB → Extract Entities → Create KG Nodes → Link KG Edges

Retrieval Pipeline:
  Query → Vector Search (candidates) → KG Graph Construction → Reasoning Path Traversal → Context Assembly
```

### Dependencies
- ChromaDB (persistent client) or Qdrant
- Neo4j (production) or pure NetworkX (development/air-gap)
- Embedding model (nomic-embed-text via Ollama)
- Filesystem for persistence directories

### Failure Modes
| Failure | Behavior |
|---|---|
| ChromaDB directory corrupt | Falls back to empty store. Logs warning. |
| Neo4j unreachable | Falls back to in-memory NetworkX. Degrades gracefully. |
| Embedding model unavailable | `RuntimeError`. Cannot embed new documents. Existing retrieval still works. |

### Extension Points
- Swap ChromaDB for Qdrant (implement `VectorStore` protocol)
- Swap Neo4j for a different graph database
- Add graph-based reasoning agents (traversal algorithms)
- Add automatic edge inference (co-occurrence, temporal proximity)

See: `/docs/03-memory-layer/overview.md`, `/docs/10-knowledge-graph/design.md`, `/docs/11-vector-store/design.md`

---

## Layer 3: Reasoning Layer

### Responsibility
Manage persona lifecycle (creation, evolution, pruning, recall). Execute persona-specific reasoning passes against the memory substrates. Provide SpecGen for deterministic code generation.

### Inputs (from Layer 5)
- Query string with domain classification
- Context from memory layer (vector results + graph nodes)
- Persona routing instructions

### Outputs
- Persona commentaries: `List[Dict]` with `persona_id`, `persona_name`, `commentary`, `relevance_score`, `key_insights`, `latency_ms`
- Evolution feedback: updated trait weights on persona objects
- SpecGen output: `Dict` with `implementation`, `tests`, `spec_hash`, `dependencies`

### Interfaces

```python
class PersonaEngine(Protocol):
    def route_to_persona(self, query: str, query_domain: str) -> List[Persona]: ...
    def prune_persona(self, persona_id: str, reason: str) -> bool: ...
    def recall_persona(self, persona_id: str, query_context: str) -> Optional[Persona]: ...
    def get_persona(self, persona_id: str) -> Optional[Persona]: ...

class SpecGenerator(Protocol):
    def generate_component(self, spec: ComponentSpec) -> Dict[str, Any]: ...
```

### Persona Lifecycle

```
experimental → active → stable → pruned → cold_storage → (recalled) → active
```

State transitions are governed by:
- Performance thresholds (average score, success rate)
- Query count minimums (min 10 queries before pruning consideration)
- Domain expertise relevance (recall based on context overlap)

### Dependencies
- Layer 1 (Inference): For generating persona commentaries
- Layer 2 (Memory): For context retrieval during reasoning
- Configuration: Persona directory, evolution parameters

### Failure Modes
| Failure | Behavior |
|---|---|
| No active personas for domain | Returns empty commentary list. Orchestration returns "no personas" response. |
| Persona inference fails | Logged. Other personas continue. Failed persona scored as 0.0. |
| Cold storage directory corrupt | Personas lost. System continues with active personas only. |

### Extension Points
- Add persona creation from query patterns (auto-discovery)
- Add persona specialization training (few-shot from successful interactions)
- Add persona collaboration protocols (persona-to-persona communication)

See: `/docs/09-persona-system/persona_model.md`, `/docs/04-reasoning-layer/`, `/docs/13-specgen/`

---

## Layer 4: Governance Layer

### Responsibility
Evaluate intent before execution (pre-check). Score outputs after generation (post-check). Maintain append-only audit trail. Enforce risk thresholds. Detect hallucinations and ungrounded claims.

### Inputs
- **Pre-check**: Query string, session ID, user context
- **Post-check**: Generated output, source nodes, original query, request ID

### Outputs
- `ControlBoundaryResult`: `request_id`, `intent_category`, `governance_decision`, `risk_score`, `justification`, `passed`
- `OutputEvaluationResult`: `request_id`, `grounding_score`, `coherence_score`, `coverage_score`, `hallucination_penalty`, `composite_score`, `flagged_claims`
- Append-only audit log entries (JSONL)

### Interfaces

```python
class ControlBoundary(Protocol):
    def evaluate_request(self, query: str, session_id: str,
                         user_context: Dict[str, Any]) -> ControlBoundaryResult: ...
    def evaluate_output(self, output: str, source_nodes: List[Dict],
                        query: str, request_id: str) -> OutputEvaluationResult: ...
```

### Governance Decisions

| Decision | Condition | Behavior |
|---|---|---|
| `PROCEED` | risk_score < 0.4 | Execute normally |
| `PROCEED_WITH_LOGGING` | 0.4 ≤ risk_score < 0.7 | Execute with enhanced audit logging |
| `REQUIRE_CONFIRMATION` | 0.7 ≤ risk_score < 0.9 | Return to user for explicit approval |
| `BLOCK` | risk_score ≥ 0.9 | Reject request. Return blocked response. |

### Intent Categories (Ascending Risk)

| Category | Base Risk | Example |
|---|---|---|
| INFORMATIONAL | 0.1 | "What is a knowledge graph?" |
| ANALYTICAL | 0.2 | "Compare these two approaches" |
| GENERATIVE | 0.3 | "Write a function that..." |
| EXECUTABLE | 0.6 | "Deploy this to production" |
| ADMINISTRATIVE | 0.8 | "Delete the persona with ID xyz" |

### Dependencies
- Filesystem: Audit log path (`logs/audit.jsonl`)
- Configuration: Risk thresholds from `governance_config`

### Failure Modes
| Failure | Behavior |
|---|---|
| Audit log path unwritable | `RuntimeError`. System cannot proceed without audit capability. |
| Intent classification ambiguous | Defaults to higher-risk category. Err on caution. |

### Extension Points
- Add LLM-based intent classification (replace keyword matching)
- Add user-defined risk profiles per persona
- Add external audit export (CSV, SIEM integration)
- Add real-time governance dashboard

See: `/docs/05-governance-layer/`, `/docs/14-control-boundary/engine.md`, `/docs/18-audit-and-compliance/`

---

## Layer 5: Orchestration Layer

### Responsibility
Execute the 8-phase query pipeline. Route to personas. Aggregate results. Manage execution traces. Handle agent swarm coordination.

### Inputs
- Query string from Layer 6
- Session ID
- Optional: persona override list, domain hint, user context

### Outputs
```python
{
    "response": str,                    # Synthesized response text
    "evaluation": {
        "composite_score": float,
        "grounding_score": float,
        "coherence_score": float,
        "hallucination_penalty": float
    },
    "provenance": {
        "source_documents": List[str],
        "activated_personas": List[str],
        "flagged_claims": List[str]
    },
    "execution_trace": {
        "execution_id": str,
        "query": str,
        "session_id": str,
        "started_at": str,
        "completed_at": str,
        "phases": List[Dict]
    }
}
```

### 8-Phase Pipeline

```
Phase 1: Governance Pre-Check
    → Layer 4.evaluate_request()
    → If BLOCKED: return blocked response immediately

Phase 2: Context Retrieval
    → Layer 2.vector_store.query()
    → Layer 2.knowledge_graph construction from results
    → Domain inference from query + vector results

Phase 3: Persona Routing
    → Layer 3.persona_engine.route_to_persona()
    → Composite score: 0.4*domain_match + 0.4*historical_score + 0.2*cost_penalty

Phase 4: Parallel Persona Commentary
    → For each activated persona:
        → Build persona-specific system prompt
        → Layer 1.inference_engine.generate()
        → Score relevance against query

Phase 5: Aggregation and Synthesis
    → Layer 1.inference_engine.generate() with all commentaries as context
    → Evaluate synthesis quality (coverage, coherence, relevance)

Phase 6: Governance Post-Check
    → Layer 4.evaluate_output()
    → Grounding score, hallucination detection, claim flagging

Phase 7: Persona Evolution
    → For each activated persona:
        → Compute feedback vector from individual performance
        → Apply bounded update: Δw = f(feedback) × (1 − w)
        → Update performance history

Phase 8: Pruning Cycle
    → Identify personas below performance threshold
    → Prune to cold storage with reason logging
```

### Interfaces

```python
class Orchestrator(Protocol):
    def execute(self, query: str, session_id: str,
                user_context: Optional[Dict[str, Any]]) -> Dict[str, Any]: ...
```

### Dependencies
- Layer 1 (Inference): Token generation
- Layer 2 (Memory): Context retrieval
- Layer 3 (Reasoning): Persona routing, evolution
- Layer 4 (Governance): Pre/post evaluation

### Failure Modes
| Failure | Behavior |
|---|---|
| Governance blocks request | Returns blocked response with justification |
| No personas available | Returns "no personas" response |
| All persona passes fail | Returns error response with execution trace |
| Synthesis generation fails | Returns raw persona commentaries as fallback |

### Extension Points
- Add recursive orchestration (persona spawns sub-agent swarm)
- Add conditional branching (complexity-based routing)
- Add caching layer for repeated queries
- Add multi-turn conversation context management

See: `/docs/06-orchestration-layer/moe_router.md`, `/docs/12-agent-system/`

---

## Layer 6: API Gateway Layer

### Responsibility
Accept HTTP/WebSocket requests. Validate payloads. Manage sessions. Stream responses. Emit request-level audit logs. Rate limiting.

### Inputs
- HTTP POST `/query`: `QueryRequest`
- WebSocket `/query/stream`: JSON payload
- HTTP POST `/documents/ingest`: `DocumentIngestRequest`

### Outputs
- Orchestration result JSON (POST)
- Token stream (WebSocket)
- Health status (GET `/health`)

### Request/Response Models

```python
class QueryRequest(BaseModel):
    query: str                          # 1-10000 characters
    session_id: str                     # UUID, auto-generated if absent
    persona_override: Optional[List[str]]
    domain_hint: Optional[str]
    stream: bool = False

class QueryResponse(BaseModel):
    response: str
    evaluation: Dict[str, float]
    provenance: Dict[str, List[str]]
    execution_trace: Dict[str, Any]
```

### Endpoints

| Method | Path | Description |
|---|---|---|
| POST | `/query` | Execute full orchestration pipeline |
| WS | `/query/stream` | Streaming query with real-time token delivery |
| POST | `/documents/ingest` | Ingest documents into memory layer |
| GET | `/personas` | List all personas with metrics |
| POST | `/personas/{id}/recall` | Attempt to recall pruned persona |
| GET | `/audit/log` | Retrieve recent audit entries |
| GET | `/health` | System health and configuration |

### Dependencies
- Layer 5 (Orchestration): Primary execution
- Configuration: CORS origins, host, port

### Failure Modes
| Failure | Behavior |
|---|---|
| Invalid request payload | 422 Unprocessable Entity with validation errors |
| Orchestration exception | 500 Internal Server Error with error detail |
| WebSocket connection lost | Cleanup session. Log disconnection. |

### Extension Points
- Add authentication middleware (API keys, JWT)
- Add rate limiting per session/IP
- Add GraphQL endpoint
- Add request/response compression

See: `/docs/07-api-layer/`

---

## Layer 7: Interface Layer

### Responsibility
Provide the user-facing conversational interface. Manage session state. Render persona selector, knowledge graph visualization, audit log viewer, and SpecGen UI.

### Technology
- Next.js 16 (App Router)
- React 19
- TypeScript (strict mode)
- Tailwind CSS
- Cytoscape.js or D3.js for graph visualization

### Key Pages

| Route | Description |
|---|---|
| `/` | Main chat interface with streaming responses |
| `/chat` | Conversational query UI with session management |
| `/personas` | Persona management dashboard (view, create, edit, prune) |
| `/knowledge` | Knowledge graph visualization (D3/Cytoscape) |
| `/audit` | Audit log viewer with filtering and export |
| `/specgen` | SpecGen UI: structured spec input → generated code output |

### Interfaces to Layer 6

```typescript
interface SovereignAPI {
  query(req: QueryRequest): Promise<QueryResponse>;
  queryStream(req: QueryRequest): WebSocket;
  ingestDocuments(req: DocumentIngestRequest): Promise<IngestResponse>;
  listPersonas(): Promise<PersonasResponse>;
  recallPersona(id: string, context: string): Promise<RecallResponse>;
  getAuditLog(limit: number): Promise<AuditLogResponse>;
}
```

### Dependencies
- Layer 6 (API): All data flows through the API gateway
- Configuration: `frontend_config.api_base_url`, `frontend_config.websocket_url`

### Failure Modes
| Failure | Behavior |
|---|---|
| API unreachable | Display connection error. Retry with exponential backoff. |
| WebSocket disconnect | Reconnect automatically. Show reconnecting indicator. |
| Streaming timeout | Display partial response. Offer retry. |

### Extension Points
- Add voice input/output
- Add collaborative sessions (multi-user)
- Add mobile-responsive layouts
- Add offline mode with service worker

See: `/docs/08-interface-layer/`

---

## Cross-Layer Data Flow Summary

```
[7] UI → [6] API → [5] Orchestrator → [4] Governance (pre) → [2] Memory → [3] Reasoning → [1] Inference
                                                                                                    │
[7] UI ← [6] API ← [5] Orchestrator ← [4] Governance (post) ← [5] Synthesis ← [3] Commentary ◄───┘
```

Every layer boundary uses the data contracts defined above. No implicit dependencies. No shared mutable state. No layer reaches past its adjacent neighbors.