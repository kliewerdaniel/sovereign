# SOVEREIGN: Core Data Models

## Purpose

This document defines every data structure used across SOVEREIGN layers. These are the contracts that guarantee interoperability between independently developed components. Any module that implements these schemas can participate in the SOVEREIGN ecosystem.

## Responsibility

- Define exact schemas for all cross-layer data types
- Specify serialization format (JSON) and validation rules
- Document field constraints, defaults, and optionality
- Provide Python (dataclass/Pydantic) and TypeScript equivalents

---

## 1. Knowledge Graph Models

### KGNode

A typed, provenance-tracked node in the knowledge graph.

```python
# Python
from dataclasses import dataclass, field
from typing import Dict, Any, Optional
from datetime import datetime
import uuid

@dataclass
class KGNode:
    id: str                             # UUID v4
    label: str                          # CONCEPT | CLAIM | DOCUMENT | AGENT | EVENT
    content: str                        # Human-readable representation
    source_document_id: str             # Provenance anchor
    confidence: float = 1.0             # 0.0–1.0, updated by evaluation loop
    access_count: int = 0               # Used by LRU-style pruning
    decay_coefficient: float = 0.95     # Per-session relevance decay
    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    last_accessed_at: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
```

```typescript
// TypeScript
interface KGNode {
  id: string;
  label: "CONCEPT" | "CLAIM" | "DOCUMENT" | "AGENT" | "EVENT";
  content: string;
  source_document_id: string;
  confidence: number;            // 0.0–1.0
  access_count: number;
  decay_coefficient: number;     // default: 0.95
  created_at: string;            // ISO 8601
  last_accessed_at: string | null;
  metadata: Record<string, any>;
}
```

**Validation Rules:**
- `label` must be one of the enumerated values
- `confidence` must be in range [0.0, 1.0]
- `decay_coefficient` must be in range (0.0, 1.0]
- `source_document_id` must reference a valid document in the vector store

### KGEdge

A typed, weighted, traceable relationship between two KGNodes.

```python
@dataclass
class KGEdge:
    id: str                             # UUID v4
    source_id: str                      # KGNode.id of source
    target_id: str                      # KGNode.id of target
    relationship: str                   # See relationship types below
    weight: float = 1.0                 # 0.0–1.0
    established_by: str = "system"      # Agent ID or document ID that created this edge
    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    metadata: Dict[str, Any] = field(default_factory=dict)
```

```typescript
interface KGEdge {
  id: string;
  source_id: string;
  target_id: string;
  relationship: RelationshipType;
  weight: number;                // 0.0–1.0
  established_by: string;
  created_at: string;            // ISO 8601
  metadata: Record<string, any>;
}
```

### Relationship Types

| Type | Semantics | Direction |
|---|---|---|
| `CAUSES` | Source causally leads to target | Directional |
| `SUPPORTS` | Source provides evidence for target | Directional |
| `CONTRADICTS` | Source conflicts with target | Bidirectional |
| `PRECEDES` | Source temporally precedes target | Directional |
| `DERIVES_FROM` | Source is derived from target | Reverse-directional |
| `RELATED_TO` | Generic association | Bidirectional |
| `CONTAINS` | Source conceptually contains target | Directional |
| `IMPLEMENTS` | Source is an implementation of target | Directional |

### GraphExport

```python
@dataclass
class GraphExport:
    nodes: List[Dict[str, Any]]         # Serialized KGNode list
    edges: List[Dict[str, Any]]         # Serialized KGEdge list
    exported_at: str                    # ISO 8601 timestamp
    node_count: int
    edge_count: int
```

---

## 2. Vector Store Models

### VectorDocument

```python
@dataclass
class VectorDocument:
    id: str                             # UUID v4 or user-provided
    content: str                        # Raw text content
    metadata: Dict[str, Any] = field(default_factory=dict)
    # metadata fields:
    #   source: str              # File path or URL
    #   doc_type: str            # "text" | "code" | "pdf" | "markdown"
    #   created_at: str          # ISO 8601
    #   provenance: str          # Origin description
    #   chunk_index: int         # For chunked documents
    #   parent_document_id: str  # For chunked documents
```

```typescript
interface VectorDocument {
  id: string;
  content: string;
  metadata: {
    source: string;
    doc_type: "text" | "code" | "pdf" | "markdown" | "json";
    created_at: string;
    provenance: string;
    chunk_index?: number;
    parent_document_id?: string;
  };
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
    distance: float                     # Raw cosine distance from ChromaDB
```

```typescript
interface VectorQueryResult {
  id: string;
  content: string;
  metadata: Record<string, any>;
  relevance_score: number;      // 0.0–1.0
  distance: number;
}
```

---

## 3. Persona Models

### PersonaTrait

```python
@dataclass
class PersonaTrait:
    name: str                           # Trait identifier (e.g., "analytical_rigor")
    weight: float                       # 0.0–1.0
    description: str                    # Human-readable description
    evolution_rate: float = 0.05        # Bounded update rate constant
```

```typescript
interface PersonaTrait {
  name: string;
  weight: number;                // 0.0–1.0
  description: string;
  evolution_rate: number;        // default: 0.05
}
```

### PersonaPerformance

```python
@dataclass
class PersonaPerformance:
    total_queries: int = 0
    total_score: float = 0.0
    last_used: Optional[str] = None     # ISO 8601
    success_rate: float = 0.0           # 0.0–1.0
    domain_scores: Dict[str, float] = field(default_factory=dict)

    @property
    def average_score(self) -> float:
        if self.total_queries == 0:
            return 0.0
        return self.total_score / self.total_queries
```

```typescript
interface PersonaPerformance {
  total_queries: number;
  total_score: number;
  last_used: string | null;
  success_rate: number;
  domain_scores: Record<string, number>;
}
```

### Persona

```python
@dataclass
class Persona:
    id: str                             # UUID v4
    name: str                           # Display name (e.g., "Analytical Coder")
    description: str                    # Purpose description
    traits: Dict[str, PersonaTrait]     # Named trait weights
    expertise: List[str]                # Domain keywords
    activation_cost: float = 0.3        # 0.0–1.0, used by MoE router
    status: str = "experimental"        # experimental | active | stable | pruned
    version: int = 1                    # Incremented on each trait update
    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    updated_at: Optional[str] = None
    performance: PersonaPerformance = field(default_factory=PersonaPerformance)
    evolution_log: List[Dict[str, Any]] = field(default_factory=list)
    system_prompt_template: str = ""    # Additional system prompt text
```

```typescript
interface Persona {
  id: string;
  name: string;
  description: string;
  traits: Record<string, PersonaTrait>;
  expertise: string[];
  activation_cost: number;       // 0.0–1.0
  status: "experimental" | "active" | "stable" | "pruned";
  version: number;
  created_at: string;
  updated_at: string | null;
  performance: PersonaPerformance;
  evolution_log: EvolutionEntry[];
  system_prompt_template: string;
}
```

### EvolutionEntry

```python
@dataclass
class EvolutionEntry:
    timestamp: str                      # ISO 8601
    version: int
    changes: List[Dict[str, Any]]
    # Each change dict:
    #   trait: str           # Trait name
    #   from: float          # Previous weight
    #   to: float            # New weight
    #   delta: float         # Change amount
    #   feedback: float      # Feedback value applied
    event: Optional[str] = None         # "pruned" | "recalled" | null for normal evolution
    reason: Optional[str] = None        # Pruning reason if applicable
    context_overlap: Optional[float] = None  # Recall overlap score
```

```typescript
interface EvolutionEntry {
  timestamp: string;
  version: number;
  changes: {
    trait: string;
    from: number;
    to: number;
    delta: number;
    feedback: number;
  }[];
  event?: "pruned" | "recalled";
  reason?: string;
  context_overlap?: number;
}
```

### Bounded Update Formula

```
Δw = f(feedback) × (1 − w)

Where:
  w = current trait weight
  f(feedback) = feedback_value × evolution_rate
  (1 − w) = convergence factor (prevents runaway specialization)
```

Properties:
- High-weight traits resist extreme changes
- Low-weight traits respond more readily to feedback
- Weights converge toward 0.0 or 1.0 asymptotically
- Cannot exceed bounds [0.0, 1.0]

---

## 4. Governance Models

### IntentCategory

```python
from enum import Enum

class IntentCategory(Enum):
    INFORMATIONAL = "informational"
    GENERATIVE = "generative"
    ANALYTICAL = "analytical"
    EXECUTABLE = "executable"
    ADMINISTRATIVE = "administrative"
```

```typescript
type IntentCategory = 
  | "informational" 
  | "generative" 
  | "analytical" 
  | "executable" 
  | "administrative";
```

### GovernanceDecision

```python
class GovernanceDecision(Enum):
    PROCEED = "proceed"
    PROCEED_WITH_LOGGING = "proceed_with_logging"
    REQUIRE_CONFIRMATION = "require_confirmation"
    BLOCK = "block"
```

```typescript
type GovernanceDecision = 
  | "proceed" 
  | "proceed_with_logging" 
  | "require_confirmation" 
  | "block";
```

### ControlBoundaryResult

```python
@dataclass
class ControlBoundaryResult:
    request_id: str                     # UUID v4
    intent_category: IntentCategory
    governance_decision: GovernanceDecision
    risk_score: float                   # 0.0–1.0
    justification: str
    audit_record: Dict[str, Any]
    timestamp: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    passed: bool = True
```

```typescript
interface ControlBoundaryResult {
  request_id: string;
  intent_category: IntentCategory;
  governance_decision: GovernanceDecision;
  risk_score: number;
  justification: string;
  audit_record: Record<string, any>;
  timestamp: string;
  passed: boolean;
}
```

### OutputEvaluationResult

```python
@dataclass
class OutputEvaluationResult:
    request_id: str
    grounding_score: float              # 0.0–1.0
    coherence_score: float              # 0.0–1.0
    coverage_score: float               # 0.0–1.0
    hallucination_penalty: float        # 0.0–1.0
    composite_score: float              # 0.0–1.0
    flagged_claims: List[str]           # Up to 5 flagged sentences
    audit_record: Dict[str, Any]
    timestamp: str = field(default_factory=lambda: datetime.utcnow().isoformat())
```

```typescript
interface OutputEvaluationResult {
  request_id: string;
  grounding_score: number;
  coherence_score: number;
  coverage_score: number;
  hallucination_penalty: number;
  composite_score: number;
  flagged_claims: string[];
  audit_record: Record<string, any>;
  timestamp: string;
}
```

### Composite Score Formula

```
composite_score = 0.35 × grounding
                + 0.30 × coherence
                + 0.25 × coverage
                - 0.10 × hallucination_penalty

Clamped to [0.0, 1.0]
```

---

## 5. Orchestration Models

### PersonaCommentaryResult

```python
@dataclass
class PersonaCommentaryResult:
    persona_id: str
    persona_name: str
    commentary: str
    relevance_score: float              # 0.0–1.0
    key_insights: List[str]             # Top 3 extracted sentences
    latency_ms: float
    success: bool
    error: Optional[str] = None         # Error message if success=False
```

```typescript
interface PersonaCommentaryResult {
  persona_id: string;
  persona_name: string;
  commentary: string;
  relevance_score: number;
  key_insights: string[];
  latency_ms: number;
  success: boolean;
  error?: string;
}
```

### OrchestrationResult

```python
@dataclass
class OrchestrationResult:
    response: str
    evaluation: Dict[str, float]
    # evaluation keys:
    #   composite_score: float
    #   grounding_score: float
    #   coherence_score: float
    #   hallucination_penalty: float
    
    provenance: Dict[str, List[str]]
    # provenance keys:
    #   source_documents: List[str]
    #   activated_personas: List[str]
    #   flagged_claims: List[str]
    
    execution_trace: Dict[str, Any]
    blocked: bool = False
    no_personas: bool = False
```

```typescript
interface OrchestrationResult {
  response: string;
  evaluation: {
    composite_score: number;
    grounding_score: number;
    coherence_score: number;
    hallucination_penalty: number;
  };
  provenance: {
    source_documents: string[];
    activated_personas: string[];
    flagged_claims: string[];
  };
  execution_trace: ExecutionTrace;
  blocked?: boolean;
  no_personas?: boolean;
}
```

### ExecutionTrace

```python
@dataclass
class ExecutionTrace:
    execution_id: str                   # UUID v4
    query: str
    session_id: str
    started_at: str                     # ISO 8601
    completed_at: Optional[str] = None
    phases: List[Dict[str, Any]] = field(default_factory=list)
    # Each phase dict contains phase-specific data
    # Always includes: "phase": str (phase name)
```

```typescript
interface ExecutionTrace {
  execution_id: string;
  query: string;
  session_id: string;
  started_at: string;
  completed_at: string | null;
  phases: {
    phase: string;
    [key: string]: any;
  }[];
}
```

---

## 6. API Models

### QueryRequest

```python
from pydantic import BaseModel, Field

class QueryRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=10000)
    session_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    persona_override: Optional[List[str]] = None
    domain_hint: Optional[str] = None
    stream: bool = False
```

```typescript
interface QueryRequest {
  query: string;                       // 1–10000 characters
  session_id: string;                  // UUID v4, auto-generated if absent
  persona_override?: string[];
  domain_hint?: string;
  stream?: boolean;
}
```

### DocumentIngestRequest

```python
class DocumentIngestRequest(BaseModel):
    documents: List[Dict[str, Any]]
    collection: Optional[str] = "default"
    extract_entities: bool = True
    build_graph_edges: bool = True
```

```typescript
interface DocumentIngestRequest {
  documents: VectorDocument[];
  collection?: string;
  extract_entities?: boolean;
  build_graph_edges?: boolean;
}
```

### IngestResponse

```python
@dataclass
class IngestResponse:
    ingested_count: int
    document_ids: List[str]
    collection: str
```

```typescript
interface IngestResponse {
  ingested_count: number;
  document_ids: string[];
  collection: string;
}
```

---

## 7. SpecGen Models

### ComponentSpec

```python
@dataclass
class ComponentSpec:
    name: str
    component_type: str                 # service | model | api_endpoint | utility | test | config
    language: str                       # python | typescript | sql | yaml | bash
    description: str
    inputs: List[Dict[str, str]]        # [{name, type, description, required}]
    outputs: List[Dict[str, str]]       # [{name, type, description}]
    dependencies: List[str]             # Other component names
    constraints: List[str]              # Explicit behavioral constraints
    error_handling: List[str]           # Error cases and strategies
    test_scenarios: List[Dict]          # [{name, given, when, then}]
    existing_patterns: List[str]        # Code patterns to follow

    @property
    def spec_hash(self) -> str:
        spec_string = json.dumps(
            {k: v for k, v in vars(self).items() if k != "spec_hash"},
            sort_keys=True
        )
        return hashlib.sha256(spec_string.encode()).hexdigest()[:12]
```

```typescript
interface ComponentSpec {
  name: string;
  component_type: "service" | "model" | "api_endpoint" | "utility" | "test" | "config";
  language: "python" | "typescript" | "sql" | "yaml" | "bash";
  description: string;
  inputs: { name: string; type: string; description: string; required: string }[];
  outputs: { name: string; type: string; description: string }[];
  dependencies: string[];
  constraints: string[];
  error_handling: string[];
  test_scenarios: { name: string; given: string; when: string; then: string }[];
  existing_patterns: string[];
}
```

### SpecGenResult

```python
@dataclass
class SpecGenResult:
    component_name: str
    component_type: str
    language: str
    spec_hash: str                      # Deterministic hash of input spec
    implementation: str                 # Generated code
    tests: str                          # Generated test code
    dependencies: List[str]
    cache_hit: bool = False
```

```typescript
interface SpecGenResult {
  component_name: string;
  component_type: string;
  language: string;
  spec_hash: string;
  implementation: string;
  tests: string;
  dependencies: string[];
  cache_hit: boolean;
}
```

---

## 8. Audit Models

### AuditEntry

```python
@dataclass
class AuditEntry:
    timestamp: str                      # ISO 8601
    entry_type: str                     # "request" | "output" | "persona_change" | "pruning" | "ingestion"
    request_id: Optional[str] = None
    session_id: Optional[str] = None
    data: Dict[str, Any] = field(default_factory=dict)
```

```typescript
interface AuditEntry {
  timestamp: string;
  entry_type: "request" | "output" | "persona_change" | "pruning" | "ingestion";
  request_id?: string;
  session_id?: string;
  data: Record<string, any>;
}
```

### Audit Log Format (JSONL)

Each line in `logs/audit.jsonl` is a JSON-serialized audit entry:

```jsonl
{"timestamp":"2026-03-29T14:00:00.000Z","entry_type":"request","request_id":"abc-123","session_id":"sess-456","data":{"query_hash":12345,"intent_category":"informational","risk_score":0.1,"governance_decision":"proceed"}}
{"timestamp":"2026-03-29T14:00:01.234Z","entry_type":"output","request_id":"abc-123","data":{"grounding_score":0.85,"coherence_score":0.92,"composite_score":0.88,"flagged_claims_count":0}}
```

---

## 9. Configuration Models

### SovereignConfig (Top-Level)

```python
@dataclass
class SovereignConfig:
    version: str
    environment: str                    # development | production | air_gap
    inference_config: Dict[str, Any]
    graph_config: Dict[str, Any]
    vector_config: Dict[str, Any]
    persona_config: Dict[str, Any]
    governance_config: Dict[str, Any]
    specgen_config: Dict[str, Any]
    api_config: Dict[str, Any]
    frontend_config: Dict[str, Any]
```

See: `/docs/16-config/system_config.md` for full schema.

---

## 10. Cross-Reference Index

| Model | Used By | Document |
|---|---|---|
| `KGNode`, `KGEdge` | Layers 2, 3, 5 | `/docs/10-knowledge-graph/design.md` |
| `VectorDocument`, `VectorQueryResult` | Layers 2, 5 | `/docs/11-vector-store/design.md` |
| `Persona`, `PersonaTrait`, `PersonaPerformance` | Layers 3, 5 | `/docs/09-persona-system/persona_model.md` |
| `ControlBoundaryResult`, `OutputEvaluationResult` | Layers 4, 5 | `/docs/14-control-boundary/engine.md` |
| `OrchestrationResult`, `ExecutionTrace` | Layers 5, 6 | `/docs/06-orchestration-layer/moe_router.md` |
| `QueryRequest`, `QueryResponse` | Layers 6, 7 | `/docs/07-api-layer/` |
| `ComponentSpec`, `SpecGenResult` | Layer 3 | `/docs/13-specgen/` |
| `AuditEntry` | Layer 4 | `/docs/18-audit-and-compliance/` |