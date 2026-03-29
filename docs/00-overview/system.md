# SOVEREIGN: System Overview

## Purpose

SOVEREIGN (Self-Owned Orchestration of Versatile Expert Reasoning, Evaluation, Intelligence, Governance, and Network) is a local-first AI operating system. It provides a complete platform for AI-assisted reasoning, code generation, knowledge management, and decision-making that runs entirely on local hardware with zero cloud dependency and zero telemetry.

This document defines the system at the highest level. All implementation details are deferred to layer-specific documentation.

## Scope

SOVEREIGN is not a chatbot. It is not a wrapper around a hosted API. It is a multi-layered orchestration system that:

1. Runs inference locally via Ollama or llama.cpp
2. Maintains dual-substrate memory (knowledge graph + vector store)
3. Routes queries through specialist persona agents via MoE orchestration
4. Evaluates every request and output through a governance layer
5. Generates deterministic code from structured specifications
6. Provides a full audit trail of every decision

## Architectural Principles

### Local-First
- No external API calls at any layer
- No cloud fallback mechanism
- Explicit failure if local inference is unavailable
- All data persists on local filesystem or local network services

### Traceability
- Every decision produces an audit record
- Every output has provenance metadata (source documents, contributing personas, confidence scores)
- Every persona trait change is logged with before/after values
- Every knowledge graph modification is timestamped and attributed

### Modularity
- Each layer exposes explicit interfaces
- No layer depends on the internal implementation of another
- Layers are independently deployable, testable, and replaceable
- Inter-layer communication uses defined data contracts only

### Determinism (Where Possible)
- Seeded inference (same seed + same input = same output)
- Spec-driven code generation with zero-temperature sampling
- Deterministic persona routing via composite scoring formula

### Governance-First
- No execution without governance evaluation
- Control Boundary Engine is always in the request path
- Governance cannot be bypassed, skipped, or short-circuited
- Intent classification runs before execution; output scoring runs before delivery

## Seven-Layer Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│  LAYER 7: INTERFACE LAYER                                           │
│  Next.js 16 (App Router) + React + TypeScript                       │
│  Conversational UI · Session Management · Persona Selector          │
├─────────────────────────────────────────────────────────────────────┤
│  LAYER 6: API GATEWAY LAYER                                         │
│  FastAPI · REST/GraphQL · WebSocket streaming · Auth middleware      │
│  Request validation · Rate limiting · Audit log emission            │
├─────────────────────────────────────────────────────────────────────┤
│  LAYER 5: ORCHESTRATION LAYER                                       │
│  MoE Orchestrator · Agent Swarm Router · DeerFlow SuperAgent        │
│  Intent classification · Persona activation · Result aggregation    │
├─────────────────────────────────────────────────────────────────────┤
│  LAYER 4: GOVERNANCE LAYER                                          │
│  Control Boundary Engine · Evaluation Loop · Audit Trail            │
│  Intent evaluation · Output scoring · Hallucination detection       │
├─────────────────────────────────────────────────────────────────────┤
│  LAYER 3: REASONING LAYER                                           │
│  Dynamic Persona Engine · Specialist Agent Pool · SpecGen           │
│  Persona lifecycle · Bounded trait evolution · Code synthesis       │
├─────────────────────────────────────────────────────────────────────┤
│  LAYER 2: MEMORY LAYER                                              │
│  Knowledge Graph (Neo4j/NetworkX) · Vector Store (ChromaDB)         │
│  Episodic memory · Semantic graph · Embedding index · Pruning       │
├─────────────────────────────────────────────────────────────────────┤
│  LAYER 1: INFERENCE LAYER                                           │
│  Ollama · llama.cpp · Local model registry                          │
│  On-prem inference · Zero telemetry · Reproducible seeds            │
└─────────────────────────────────────────────────────────────────────┘
```

Each request flows downward through all seven layers and returns upward. The path is never short-circuited. Governance is never skipped.

## Request Lifecycle

```
User Query
    │
    ▼
[7] Interface Layer ── Session management, persona selection UI
    │
    ▼
[6] API Gateway ── Validation, rate limiting, request serialization
    │
    ▼
[5] Orchestration ── Domain inference, persona routing, execution planning
    │
    ▼
[4] Governance (Pre-Check) ── Intent classification, risk scoring, clearance
    │
    ▼
[2] Memory Layer ── Vector retrieval, graph traversal, context assembly
    │
    ▼
[3] Reasoning Layer ── Parallel persona commentary passes, bounded evolution
    │
    ▼
[5] Orchestration ── Result aggregation, synthesis generation
    │
    ▼
[4] Governance (Post-Check) ── Grounding scoring, hallucination detection
    │
    ▼
[7] Interface Layer ── Response delivery with provenance and evaluation metadata
```

## Key Subsystems

### Dual-Substrate Memory
- **Knowledge Graph** (Neo4j + NetworkX): Explicit semantic relationships with provenance-tracked multi-hop reasoning. See `/docs/10-knowledge-graph/design.md`.
- **Vector Store** (ChromaDB/Qdrant): Dense semantic similarity retrieval across large document corpora. See `/docs/11-vector-store/design.md`.

These are complementary, not interchangeable. Vector retrieval surfaces candidates. The knowledge graph determines relationships. The vector store is a search index. The knowledge graph is the model of understanding.

### Persona Engine
Personas are typed, versioned, evolvable data structures — not ephemeral system prompts. Each persona has numeric trait weights, expertise domains, activation costs, and performance history. Traits evolve via bounded update functions. Underperforming personas are pruned to cold storage, not deleted. See `/docs/09-persona-system/persona_model.md`.

### Control Boundary Engine
The governance conscience. Runs on every request. Evaluates intent before execution (pre-check) and scores outputs after generation (post-check). Emits append-only audit records in JSONL format. Aligns with Colorado AI Act "Reasonable Care" requirements. See `/docs/14-control-boundary/engine.md`.

### MoE Orchestrator
Mixture-of-Experts routing with 8-phase execution pipeline: governance pre-check → context retrieval → persona routing → parallel persona commentary → aggregation/synthesis → governance post-check → persona evolution → pruning cycle. See `/docs/06-orchestration-layer/moe_router.md`.

### SpecGen
Deterministic code generation from structured specifications. Fixed seed + zero temperature + RAG-grounded pattern retrieval = reproducible output from identical specifications. See `/docs/13-specgen/`.

## Technology Stack

| Component | Technology | Rationale |
|---|---|---|
| Inference | Ollama + llama.cpp | Local-first, zero telemetry, quantized model support |
| Vector Store | ChromaDB (dev) / Qdrant (prod) | File-backed persistence, no server required in dev |
| Knowledge Graph | Neo4j (prod) + NetworkX (in-memory) | Persistent graph + fast query-scoped reasoning |
| API | FastAPI | Async, type-safe, WebSocket support |
| Frontend | Next.js 16 + React + TypeScript | App Router, server components, streaming UI |
| NLP | spaCy | Entity extraction, document processing |
| Config | YAML | Human-readable, version-controllable |

## What SOVEREIGN Is Not

- **Not a cloud service.** No external API calls. No SaaS dependency. If Ollama is not reachable on localhost, the system fails loudly.
- **Not a chatbot.** It is a multi-agent orchestration platform with memory, governance, and deterministic generation capabilities.
- **Not a fine-tuning platform.** Personas evolve via trait weight adjustment, not model weight modification. The base models are untouched.
- **Not production-hardened.** This is an architecture and reference implementation. Production deployment requires operational hardening described in `/docs/17-deployment/`.

## Cross-References

| Document | Description |
|---|---|
| `/docs/01-architecture/layers.md` | Detailed layer contracts and interfaces |
| `/docs/15-data-models/core.md` | Core data structures used across all layers |
| `/docs/16-config/system_config.md` | Configuration schema and defaults |
| `/docs/02-inference-layer/local_inference.md` | Inference engine implementation |
| `/docs/03-memory-layer/overview.md` | Memory subsystem architecture |
| `/docs/09-persona-system/persona_model.md` | Persona data model and lifecycle |
| `/docs/06-orchestration-layer/moe_router.md` | MoE routing and agent swarm logic |
| `/docs/14-control-boundary/engine.md` | Governance and audit implementation |
| `/docs/17-deployment/` | Deployment and operations guide |