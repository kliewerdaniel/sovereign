# SOVEREIGN

**Self-Owned Orchestration of Versatile Expert Reasoning, Evaluation, Intelligence, Governance, and Network**

A local-first AI operating system. No cloud. No telemetry. Your inference. Your memory. Your governance.

## Quick Start

```bash
# 1. Install dependencies
make install

# 2. Set up directory structure
make setup

# 3. Start Ollama and pull models
ollama serve &
ollama pull llama3.2
ollama pull nomic-embed-text

# 4. Start the API backend
make dev

# 5. Start the frontend (in another terminal)
make frontend

# 6. Open http://localhost:3000
```

## Architecture

SOVEREIGN is a 7-layer local-first AI system:

```
Layer 7: Interface (Next.js + React)
Layer 6: API Gateway (FastAPI)
Layer 5: Orchestration (MoE Router + 8-phase pipeline)
Layer 4: Governance (Control Boundary Engine + Audit Trail)
Layer 3: Reasoning (Persona Engine + SpecGen)
Layer 2: Memory (Knowledge Graph + Vector Store)
Layer 1: Inference (Ollama / llama.cpp)
```

Every request traverses all seven layers. Governance cannot be bypassed.

## Key Features

- **Local-First Inference**: All model execution via Ollama on localhost. Zero cloud dependency.
- **Dual-Substrate Memory**: Knowledge graph (Neo4j/NetworkX) + vector store (ChromaDB) for relational and similarity retrieval.
- **Persona System**: Typed, versioned, evolvable persona data structures with bounded trait evolution.
- **MoE Orchestration**: Mixture-of-Experts routing with 8-phase query pipeline.
- **Governance Layer**: Intent evaluation before execution, output scoring after delivery, append-only audit trail.
- **SpecGen**: Deterministic code generation from structured specifications (zero temperature, fixed seed).
- **Full Traceability**: Every decision produces an audit record. Every output has provenance.

## Configuration

All configuration in `config/sovereign.yaml`. See `/docs/16-config/system_config.md` for full schema.

Key settings:
- `inference_config.execution_mode`: `ollama` | `llama_cpp` | `hybrid`
- `persona_config.max_parallel_personas`: Number of personas activated per query
- `governance_config.risk_thresholds`: BLOCK / CONFIRMATION / LOGGING thresholds

## Documentation

Full documentation in `/docs/`:

| Document | Description |
|---|---|
| `00-overview/system.md` | System overview and principles |
| `01-architecture/layers.md` | 7-layer architecture contracts |
| `02-inference-layer/` | Local inference engine |
| `03-memory-layer/` | Dual-substrate memory |
| `04-reasoning-layer/` | Persona reasoning + SpecGen |
| `05-governance-layer/` | Accountability framework |
| `06-orchestration-layer/` | MoE orchestrator pipeline |
| `07-api-layer/` | FastAPI endpoints |
| `08-interface-layer/` | Next.js frontend |
| `09-persona-system/` | Persona lifecycle and evolution |
| `10-knowledge-graph/` | Knowledge graph design |
| `11-vector-store/` | Vector store design |
| `12-agent-system/` | Multi-agent system (v1.1.0) |
| `13-specgen/` | Deterministic code generation |
| `14-control-boundary/` | Governance engine |
| `15-data-models/` | Core data structures |
| `16-config/` | Configuration schema |
| `17-deployment/` | Deployment guide |
| `18-audit-and-compliance/` | Audit and compliance |
| `19-roadmap/` | Development roadmap |

## Commands

```bash
make help          # Show all available commands
make install       # Install Python dependencies
make setup         # Create directory structure
make dev           # Start API backend with hot reload
make frontend      # Start Next.js frontend
make test          # Run test suite
make lint          # Run linters
make format        # Format code
make ingest        # Ingest documents from data/documents/
make health        # Check system health
make clean         # Clean generated data
make docker-up     # Start all services via Docker Compose
make docker-down   # Stop all Docker services
```

## What SOVEREIGN Is Not

- **Not a cloud service.** If Ollama is not reachable on localhost, the system fails loudly.
- **Not a chatbot.** It is a multi-agent orchestration platform with memory, governance, and deterministic generation.
- **Not a fine-tuning platform.** Personas evolve via trait weight adjustment, not model weight modification.

## License

MIT