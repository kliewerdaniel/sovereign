# SOVEREIGN: Agent System

## Purpose

The Agent System extends SOVEREIGN's orchestration beyond parallel persona commentary into multi-agent execution. Agents are specialized reasoning units that can be spawned, tasked, and coordinated to solve complex queries that require decomposition, parallel exploration, or iterative refinement.

## Responsibility

- Define agent lifecycle: spawn, task, execute, aggregate, terminate
- Provide inter-agent communication protocol
- Support heterogeneous agent types (research, code, review, synthesis)
- Manage shared memory workspace for agent collaboration
- Aggregate results from multiple agents into unified output

## Scope Boundaries

The Agent System does NOT:
- Replace persona commentary (personas remain the primary reasoning unit)
- Execute inference directly (delegates to Inference Layer)
- Manage governance (delegates to Control Boundary Engine)
- Persist agent state across sessions (agents are session-scoped)

## Status

**Planned for v1.1.0.** This document specifies the target architecture.

---

## Agent Types

| Type | Domain | Purpose |
|---|---|---|
| `research_agent` | research | Deep document analysis, evidence gathering |
| `code_agent` | code | Code generation, review, debugging |
| `review_agent` | governance | Critical analysis, edge case identification |
| `synthesis_agent` | general | Cross-agent result aggregation |

---

## Agent Lifecycle

```
SPAWN → INITIALIZE → EXECUTE → COMMUNICATE → AGGREGATE → TERMINATE
```

### 1. Spawn

The Orchestrator spawns agents based on query complexity assessment.

```python
@dataclass
class AgentConfig:
    agent_type: str                     # research | code | review | synthesis
    task: str                           # Specific task description
    context: List[str]                  # Source documents/nodes
    max_iterations: int = 3             # Self-refinement limit
    timeout_seconds: int = 120          # Execution timeout
```

### 2. Initialize

Each agent receives:
- Its task description
- Relevant context from memory layer
- A persona (inherited from the spawning persona or auto-assigned)
- Access to shared workspace

### 3. Execute

The agent executes its task using the Inference Layer, potentially iterating:

```
Iteration 1: Initial analysis
    │
    ▼
Iteration 2: Refine based on self-evaluation
    │
    ▼
Iteration 3: Final synthesis
    │
    ▼
AgentResult
```

### 4. Communicate

Agents can read from and write to a shared workspace:

```python
@dataclass
class SharedWorkspace:
    workspace_id: str                   # UUID
    entries: Dict[str, Any]             # Key-value store
    owner_agent_id: str                 # Agent that created entry
    created_at: str                     # ISO 8601
```

**Communication protocol:**
- Agents write findings to shared workspace with labeled keys
- Other agents read workspace entries by key
- No direct agent-to-agent messaging (workspace is the mediator)

### 5. Aggregate

A synthesis agent (or the Orchestrator directly) aggregates all agent results:

```python
@dataclass
class AgentResult:
    agent_id: str
    agent_type: str
    task: str
    output: str                         # Agent's final output
    iterations: int                     # Iterations executed
    latency_ms: float
    success: bool
    workspace_entries: List[str]        # Keys written to shared workspace
```

### 6. Terminate

Agents are session-scoped. They terminate when:
- Task completes (success)
- Max iterations reached (partial success)
- Timeout exceeded (failure)
- Orchestrator terminates session

---

## Orchestration Integration

The Agent System extends the MoE Orchestrator's Phase 4 (Parallel Persona Commentary):

```
Phase 4 (Extended): Parallel Persona Commentary + Agent Swarm
    │
    ├── Persona commentary pass 1
    ├── Persona commentary pass 2
    ├── Persona commentary pass 3
    │
    ├── Agent: research_agent (deep document analysis)
    ├── Agent: code_agent (if domain is "code")
    ├── Agent: review_agent (critical analysis)
    │
    └── All results feed into Phase 5 (Aggregation)
```

### Spawn Decision

Agents are spawned when query complexity exceeds a threshold:

```python
def should_spawn_agents(self, query: str, vector_results: List[Dict]) -> bool:
    # Spawn agents for complex queries requiring multi-step reasoning
    complexity_indicators = [
        len(query.split()) > 30,           # Long, detailed query
        len(vector_results) > 7,           # Many relevant documents
        "compare" in query.lower(),        # Comparison requires parallel analysis
        "implement" in query.lower(),      # Implementation requires code agent
        "review" in query.lower(),         # Review requires critical agent
    ]
    return sum(complexity_indicators) >= 2
```

---

## Failure Modes

| Failure | Behavior |
|---|---|
| Agent timeout | Return partial result. Mark as `success=False`. |
| Agent inference fails | Log error. Other agents continue. |
| Shared workspace conflict | Last write wins. No locking. |
| All agents fail | Fall back to persona-only commentary. |
| Max iterations reached | Return best result so far. Mark as partial. |

---

## Cross-References

| Document | Relationship |
|---|---|
| `/docs/06-orchestration-layer/moe_router.md` | Orchestrator spawns agents |
| `/docs/02-inference-layer/local_inference.md` | Agents use inference for execution |
| `/docs/03-memory-layer/overview.md` | Agents access memory context |
| `/docs/09-persona-system/persona_model.md` | Agents inherit persona characteristics |
| `/docs/19-roadmap/roadmap.md` | Agent System is v1.1.0 target |