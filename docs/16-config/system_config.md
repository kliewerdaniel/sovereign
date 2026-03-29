# SOVEREIGN: System Configuration

## Purpose

This document defines the complete configuration schema for SOVEREIGN. All runtime behavior is controlled through a single YAML configuration file (`config/sovereign.yaml`). Every value has a documented default, valid range, and effect on system behavior.

## Responsibility

- Define every configuration key with type, default, valid range, and description
- Document environment-specific overrides (development vs production vs air-gap)
- Specify configuration validation rules
- Document the configuration loading order

## Configuration Loading Order

1. `config/sovereign.yaml` — Primary configuration file
2. Environment variables — Override specific keys via `SOVEREIGN_*` prefix
3. Command-line arguments — Highest priority overrides

Later sources override earlier sources. If a key is not set, the documented default applies.

---

## Top-Level Schema

```yaml
# config/sovereign.yaml

sovereign:
  version: "1.0.0"
  environment: "development"   # development | production | air_gap

inference_config: { ... }
graph_config: { ... }
vector_config: { ... }
persona_config: { ... }
governance_config: { ... }
specgen_config: { ... }
api_config: { ... }
frontend_config: { ... }
```

---

## Section 1: sovereign

| Key | Type | Default | Valid Values | Description |
|---|---|---|---|---|
| `version` | string | `"1.0.0"` | SemVer | System version identifier |
| `environment` | string | `"development"` | `development`, `production`, `air_gap` | Deployment environment. Affects logging verbosity, security defaults, and error detail level. |

### Environment Behaviors

| Behavior | development | production | air_gap |
|---|---|---|---|
| Error detail | Full stack trace | Sanitized message | Full stack trace |
| Audit logging | All events | All events | All events |
| CORS origins | localhost only | Configured | localhost only |
| Ollama timeout | 120s | 60s | 300s |

---

## Section 2: inference_config

Controls how SOVEREIGN executes local model inference.

```yaml
inference_config:
  execution_mode: "ollama"
  ollama_endpoint: "http://localhost:11434"
  default_model: "llama3.2"
  seed: 42
  temperature: 0.1
  max_tokens: 2000
  model_registry:
    routing:
      code: "qwen2.5-coder:7b"
      research: "llama3.2"
      writing: "mistral:7b"
      architecture: "llama3.2"
      governance: "llama3.2"
    paths: {}
```

| Key | Type | Default | Valid Range | Description |
|---|---|---|---|---|
| `execution_mode` | string | `"ollama"` | `ollama`, `llama_cpp`, `hybrid` | Inference backend. `ollama` uses HTTP API. `llama_cpp` uses direct binary. `hybrid` routes by task type. |
| `ollama_endpoint` | string | `"http://localhost:11434"` | URL | Ollama server URL. Must resolve to localhost in production. |
| `default_model` | string | `"llama3.2"` | Any Ollama model name | Fallback model when no specialist routing matches. |
| `seed` | int | `42` | Any integer | Reproducibility seed. Same seed + same input = same output. |
| `temperature` | float | `0.1` | 0.0–2.0 | Default sampling temperature. Lower = more deterministic. 0.0 = greedy decoding. |
| `max_tokens` | int | `2000` | 1–32768 | Maximum tokens to generate per inference call. |
| `model_registry.routing` | map | See above | Domain → model name | Maps task domains to specialist models. |
| `model_registry.paths` | map | `{}` | Model name → file path | For `llama_cpp` mode: paths to GGUF model files. |

### Inference Mode Details

**ollama mode:**
- Requires Ollama daemon running on `ollama_endpoint`
- Validates availability at startup via `GET /api/tags`
- Hard fails if Ollama is unreachable

**llama_cpp mode:**
- Requires `llama_cpp_binary` path (default: `./bin/llama-cli`)
- Model files specified in `model_registry.paths`
- No network dependency

**hybrid mode:**
- Routes `code` tasks to `qwen2.5-coder:7b` via Ollama
- Routes other tasks to `default_model` via Ollama
- Falls back to `llama_cpp` if Ollama fails

### Failure Behavior

If no local inference backend is available at startup:
```python
RuntimeError(
    "SOVEREIGN requires local inference. Ollama is not reachable at "
    f"{ollama_endpoint}. Start Ollama with `ollama serve` and retry."
)
```
This is a hard failure. There is no cloud fallback.

---

## Section 3: graph_config

Controls the knowledge graph substrate.

```yaml
graph_config:
  neo4j_uri: "bolt://localhost:7687"
  neo4j_user: "neo4j"
  neo4j_password: "sovereign"
  decay_factor: 0.95
  prune_confidence_threshold: 0.1
```

| Key | Type | Default | Valid Range | Description |
|---|---|---|---|---|
| `neo4j_uri` | string | `"bolt://localhost:7687"` | Bolt URI | Neo4j connection URI. Falls back to in-memory NetworkX if unreachable. |
| `neo4j_user` | string | `"neo4j"` | — | Neo4j authentication username |
| `neo4j_password` | string | `"sovereign"` | — | Neo4j authentication password. **Change before production.** |
| `decay_factor` | float | `0.95` | (0.0, 1.0] | Per-session confidence decay. Applied to nodes not accessed during a session. |
| `prune_confidence_threshold` | float | `0.1` | [0.0, 1.0) | Nodes with confidence below this are pruned. Pruned nodes are logged but not archived. |

### Graceful Degradation

If Neo4j is unreachable at initialization:
1. Log warning
2. Initialize pure in-memory NetworkX graph
3. Continue operation with reduced persistence
4. Graph state lost on restart

---

## Section 4: vector_config

Controls the vector store substrate.

```yaml
vector_config:
  persist_directory: "./data/chromadb"
  collection_name: "sovereign_documents"
  embedding_model: "nomic-embed-text"
```

| Key | Type | Default | Description |
|---|---|---|---|
| `persist_directory` | string | `"./data/chromadb"` | Filesystem path for ChromaDB persistence. Created if absent. |
| `collection_name` | string | `"sovereign_documents"` | ChromaDB collection name. Isolates document sets. |
| `embedding_model` | string | `"nomic-embed-text"` | Ollama model used for generating embeddings. Must be pulled via `ollama pull`. |

### Embedding Model Requirements

The embedding model must be available in Ollama at startup. If unavailable:
- New document ingestion fails (`RuntimeError`)
- Existing vector retrieval still works (uses stored embeddings)

Recommended: `nomic-embed-text` (768 dimensions, fast, local).

---

## Section 5: persona_config

Controls persona lifecycle, evolution, and routing.

```yaml
persona_config:
  personas_dir: "./data/personas"
  max_parallel_personas: 3
  prune_threshold: 0.3
  recall_threshold: 0.3
  evolution_rate: 0.05
  min_queries_before_prune: 10
```

| Key | Type | Default | Valid Range | Description |
|---|---|---|---|---|
| `personas_dir` | string | `"./data/personas"` | — | Directory for persona JSON files. Subdirectories: `experimental/`, `active/`, `stable/`, `pruned/`, `cold_storage/`. |
| `max_parallel_personas` | int | `3` | 1–10 | Maximum personas activated per query. Higher = more diverse but slower. |
| `prune_threshold` | float | `0.3` | [0.0, 1.0) | Personas with average score below this are pruned after `min_queries_before_prune` queries. |
| `recall_threshold` | float | `0.3` | [0.0, 1.0] | Minimum context overlap to recall a pruned persona from cold storage. |
| `evolution_rate` | float | `0.05` | (0.0, 0.5] | Base rate for trait weight updates. Higher = faster adaptation, less stability. |
| `min_queries_before_prune` | int | `10` | ≥1 | Minimum queries a persona must serve before pruning consideration. Prevents premature retirement. |

### Persona Routing Composite Score

```
composite = 0.4 × domain_match
          + 0.4 × historical_score
          + 0.2 × (1.0 - activation_cost)
```

Where:
- `domain_match` = 1.0 if query domain is in persona's expertise list, else 0.3
- `historical_score` = persona's domain-specific performance score (default 0.5 for new domains)
- `activation_cost` = persona's configured activation cost (lower = preferred)

### Directory Structure

```
data/personas/
├── experimental/     # New personas under evaluation
├── active/           # Personas in active rotation
├── stable/           # High-performing, rarely changed personas
├── pruned/           # Recently retired (transition state)
└── cold_storage/     # Long-term archive, available for recall
```

Each persona is stored as `{persona_id}.json`.

---

## Section 6: governance_config

Controls the Control Boundary Engine.

```yaml
governance_config:
  audit_log_path: "./logs/audit.jsonl"
  risk_thresholds:
    block: 0.9
    require_confirmation: 0.7
    enhanced_logging: 0.4
  reasonable_care_mode: true
```

| Key | Type | Default | Description |
|---|---|---|---|
| `audit_log_path` | string | `"./logs/audit.jsonl"` | Path to append-only audit log. Directory created if absent. |
| `risk_thresholds.block` | float | `0.9` | Risk score at or above which requests are blocked. |
| `risk_thresholds.require_confirmation` | float | `0.7` | Risk score at or above which user confirmation is required. |
| `risk_thresholds.enhanced_logging` | float | `0.4` | Risk score at or above which enhanced audit logging is triggered. |
| `reasonable_care_mode` | bool | `true` | Enable Colorado AI Act "Reasonable Care" alignment. When true, applies stricter hallucination detection and grounding requirements. |

### Governance Decision Logic

```
if risk_score >= block:           → BLOCK
elif risk_score >= confirm:       → REQUIRE_CONFIRMATION
elif risk_score >= logging:       → PROCEED_WITH_LOGGING
else:                             → PROCEED
```

### Audit Log Requirements

The audit log file must be:
- Writable at startup (hard fail if not)
- Append-only (no truncation, no overwriting)
- JSONL format (one JSON object per line)
- Rotated externally (not managed by SOVEREIGN)

---

## Section 7: specgen_config

Controls the deterministic code generation engine.

```yaml
specgen_config:
  generation_seed: 42
  temperature: 0.0
  cache_generated_specs: true
```

| Key | Type | Default | Description |
|---|---|---|---|
| `generation_seed` | int | `42` | Fixed seed for deterministic generation. Same spec + same seed = same code. |
| `temperature` | float | `0.0` | Sampling temperature. Must be 0.0 for determinism. Any value > 0 introduces non-determinism. |
| `cache_generated_specs` | bool | `true` | Cache generated code by spec hash. Same spec never regenerated. |

### Determinism Guarantee

SpecGen determinism requires:
1. `temperature = 0.0` (greedy decoding)
2. Fixed `generation_seed`
3. Identical `ComponentSpec` (same `spec_hash`)
4. Identical retrieval context (same codebase state)

If any of these change, output may differ. The `spec_hash` allows detecting when a spec has changed.

---

## Section 8: api_config

Controls the FastAPI backend.

```yaml
api_config:
  host: "0.0.0.0"
  port: 8000
  cors_origins:
    - "http://localhost:3000"
```

| Key | Type | Default | Description |
|---|---|---|---|
| `host` | string | `"0.0.0.0"` | Bind address. `"0.0.0.0"` for all interfaces. `"127.0.0.1"` for localhost only. |
| `port` | int | `8000` | HTTP port. Must not conflict with Ollama (11434) or Neo4j (7687). |
| `cors_origins` | list[string] | `["http://localhost:3000"]` | Allowed CORS origins. In production, set to actual frontend domain. |

---

## Section 9: frontend_config

Controls the Next.js frontend.

```yaml
frontend_config:
  api_base_url: "http://localhost:8000"
  websocket_url: "ws://localhost:8000/query/stream"
  graph_visualization: "cytoscape"
```

| Key | Type | Default | Description |
|---|---|---|---|
| `api_base_url` | string | `"http://localhost:8000"` | Backend API URL for HTTP requests. |
| `websocket_url` | string | `"ws://localhost:8000/query/stream"` | Backend WebSocket URL for streaming responses. |
| `graph_visualization` | string | `"cytoscape"` | `cytoscape` or `d3` — graph rendering library for knowledge visualization. |

---

## Complete Default Configuration

```yaml
# config/sovereign.yaml — All defaults documented

sovereign:
  version: "1.0.0"
  environment: "development"

inference_config:
  execution_mode: "ollama"
  ollama_endpoint: "http://localhost:11434"
  default_model: "llama3.2"
  seed: 42
  temperature: 0.1
  max_tokens: 2000
  model_registry:
    routing:
      code: "qwen2.5-coder:7b"
      research: "llama3.2"
      writing: "mistral:7b"
      architecture: "llama3.2"
      governance: "llama3.2"
    paths: {}

graph_config:
  neo4j_uri: "bolt://localhost:7687"
  neo4j_user: "neo4j"
  neo4j_password: "sovereign"
  decay_factor: 0.95
  prune_confidence_threshold: 0.1

vector_config:
  persist_directory: "./data/chromadb"
  collection_name: "sovereign_documents"
  embedding_model: "nomic-embed-text"

persona_config:
  personas_dir: "./data/personas"
  max_parallel_personas: 3
  prune_threshold: 0.3
  recall_threshold: 0.3
  evolution_rate: 0.05
  min_queries_before_prune: 10

governance_config:
  audit_log_path: "./logs/audit.jsonl"
  risk_thresholds:
    block: 0.9
    require_confirmation: 0.7
    enhanced_logging: 0.4
  reasonable_care_mode: true

specgen_config:
  generation_seed: 42
  temperature: 0.0
  cache_generated_specs: true

api_config:
  host: "0.0.0.0"
  port: 8000
  cors_origins:
    - "http://localhost:3000"

frontend_config:
  api_base_url: "http://localhost:8000"
  websocket_url: "ws://localhost:8000/query/stream"
  graph_visualization: "cytoscape"
```

---

## Configuration Loading Implementation

```python
# sovereign/config/loader.py

import yaml
import os
from typing import Dict, Any


def load_config(path: str = "./config/sovereign.yaml") -> Dict[str, Any]:
    """
    Load configuration with environment variable overrides.
    
    Environment variables use the prefix SOVEREIGN_ with double-underscore
    for nested keys. Example:
      SOVEREIGN_INFERENCE_CONFIG__TEMPERATURE=0.2
      → inference_config.temperature = 0.2
    """
    with open(path) as f:
        config = yaml.safe_load(f)
    
    # Apply environment variable overrides
    for key, value in os.environ.items():
        if key.startswith("SOVEREIGN_"):
            config_key = key[len("SOVEREIGN_"):].lower()
            # Handle nested keys (double underscore = nested)
            parts = config_key.split("__")
            current = config
            for part in parts[:-1]:
                if part not in current:
                    current[part] = {}
                current = current[part]
            # Type coercion
            current[parts[-1]] = _coerce_env_value(value)
    
    return config


def _coerce_env_value(value: str) -> Any:
    """Coerce string environment variable to appropriate Python type."""
    if value.lower() in ("true", "false"):
        return value.lower() == "true"
    try:
        return int(value)
    except ValueError:
        pass
    try:
        return float(value)
    except ValueError:
        pass
    if value.startswith("[") and value.endswith("]"):
        return [v.strip().strip("'\"") for v in value[1:-1].split(",")]
    return value
```

---

## Configuration Validation

The following validations must pass at startup:

| Check | Failure Behavior |
|---|---|
| `sovereign.environment` is valid enum | `ValueError` with valid options |
| `inference_config.ollama_endpoint` is reachable | `RuntimeError` (hard fail) |
| `graph_config.neo4j_password` is not `"sovereign"` in production | Warning |
| `governance_config.audit_log_path` parent directory is writable | `RuntimeError` (hard fail) |
| `specgen_config.temperature` is `0.0` when `cache_generated_specs` is `true` | Warning (non-determinism) |
| `persona_config.personas_dir` exists or is creatable | Created if absent |
| `vector_config.embedding_model` is available in Ollama | Warning (ingestion will fail until pulled) |
| Port conflicts (api, ollama, neo4j) | `ValueError` with conflicting ports |