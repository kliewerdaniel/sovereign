# SOVEREIGN: Persona System

## Purpose

A persona in SOVEREIGN is a typed, versioned, evolvable data structure that shapes how the reasoning engine processes queries. Personas are not ephemeral system prompts. They are first-class entities with trait weights, expertise domains, activation costs, performance histories, and bounded evolution rules. The separation between persona (constraint vector) and model (reasoning engine) is total: you can have dozens of personas sharing a single model instance, swap personas without changing models, and evolve persona traits without retraining anything.

## Responsibility

- Define persona identity, traits, and expertise domains
- Execute bounded trait evolution based on performance feedback
- Manage persona lifecycle: experimental → active → stable → pruned → cold_storage → recalled
- Provide persona routing for MoE orchestration
- Persist persona state to filesystem as JSON

## Scope Boundaries

The persona system does NOT:
- Execute inference (delegates to Inference Layer)
- Route queries to personas (Orchestrator responsibility)
- Evaluate persona output quality (Governance Layer responsibility)
- Manage model weights (personas are constraint vectors, not model modifications)

---

## Data Model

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
    created_at: str                     # ISO 8601
    updated_at: Optional[str] = None
    performance: PersonaPerformance = field(default_factory=PersonaPerformance)
    evolution_log: List[Dict[str, Any]] = field(default_factory=list)
    system_prompt_template: str = ""    # Additional system prompt text
```

### PersonaTrait

```python
@dataclass
class PersonaTrait:
    name: str                           # Trait identifier (e.g., "analytical_rigor")
    weight: float                       # 0.0–1.0
    description: str                    # Human-readable description
    evolution_rate: float = 0.05        # Bounded update rate constant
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

---

## Standard Persona Templates

### Analytical

```json
{
  "name": "Analytical",
  "description": "Rigorous, evidence-based reasoning with structured analysis",
  "traits": {
    "analytical_rigor": {"weight": 0.9, "description": "Depth of analysis", "evolution_rate": 0.03},
    "creativity": {"weight": 0.2, "description": "Novel solution generation", "evolution_rate": 0.05},
    "precision": {"weight": 0.8, "description": "Accuracy and exactness", "evolution_rate": 0.04},
    "verbosity": {"weight": 0.3, "description": "Response length preference", "evolution_rate": 0.05},
    "caution": {"weight": 0.7, "description": "Hedging and uncertainty expression", "evolution_rate": 0.04}
  },
  "expertise": ["research", "analysis", "data", "statistics", "comparison"],
  "activation_cost": 0.3
}
```

### Creative

```json
{
  "name": "Creative",
  "description": "Exploratory, divergent thinking with novel connections",
  "traits": {
    "analytical_rigor": {"weight": 0.3, "description": "Depth of analysis", "evolution_rate": 0.05},
    "creativity": {"weight": 0.9, "description": "Novel solution generation", "evolution_rate": 0.03},
    "precision": {"weight": 0.4, "description": "Accuracy and exactness", "evolution_rate": 0.05},
    "verbosity": {"weight": 0.6, "description": "Response length preference", "evolution_rate": 0.05},
    "caution": {"weight": 0.2, "description": "Hedging and uncertainty expression", "evolution_rate": 0.05}
  },
  "expertise": ["writing", "brainstorming", "narrative", "design", "ideation"],
  "activation_cost": 0.25
}
```

### Technical

```json
{
  "name": "Technical",
  "description": "Code-focused, implementation-oriented with engineering precision",
  "traits": {
    "analytical_rigor": {"weight": 0.7, "description": "Depth of analysis", "evolution_rate": 0.04},
    "creativity": {"weight": 0.4, "description": "Novel solution generation", "evolution_rate": 0.05},
    "precision": {"weight": 0.95, "description": "Accuracy and exactness", "evolution_rate": 0.02},
    "verbosity": {"weight": 0.2, "description": "Response length preference", "evolution_rate": 0.05},
    "caution": {"weight": 0.5, "description": "Hedging and uncertainty expression", "evolution_rate": 0.05}
  },
  "expertise": ["code", "implementation", "debugging", "architecture", "testing"],
  "activation_cost": 0.35
}
```

### Critical

```json
{
  "name": "Critical",
  "description": "Adversarial review, edge case identification, risk assessment",
  "traits": {
    "analytical_rigor": {"weight": 0.8, "description": "Depth of analysis", "evolution_rate": 0.04},
    "creativity": {"weight": 0.3, "description": "Novel solution generation", "evolution_rate": 0.05},
    "precision": {"weight": 0.85, "description": "Accuracy and exactness", "evolution_rate": 0.03},
    "verbosity": {"weight": 0.5, "description": "Response length preference", "evolution_rate": 0.05},
    "caution": {"weight": 0.9, "description": "Hedging and uncertainty expression", "evolution_rate": 0.03}
  },
  "expertise": ["review", "testing", "security", "risk", "compliance"],
  "activation_cost": 0.4
}
```

### Generalist

```json
{
  "name": "Generalist",
  "description": "Balanced, adaptive reasoning across all domains",
  "traits": {
    "analytical_rigor": {"weight": 0.5, "description": "Depth of analysis", "evolution_rate": 0.05},
    "creativity": {"weight": 0.5, "description": "Novel solution generation", "evolution_rate": 0.05},
    "precision": {"weight": 0.5, "description": "Accuracy and exactness", "evolution_rate": 0.05},
    "verbosity": {"weight": 0.5, "description": "Response length preference", "evolution_rate": 0.05},
    "caution": {"weight": 0.5, "description": "Hedging and uncertainty expression", "evolution_rate": 0.05}
  },
  "expertise": ["general", "research", "code", "writing", "analysis"],
  "activation_cost": 0.2
}
```

---

## System Prompt Generation

Personas translate their trait weights into natural language system prompts:

```python
def get_system_prompt(self, context: str = "") -> str:
    trait_descriptions = []
    for trait_name, trait in self.traits.items():
        if trait.weight > 0.6:
            trait_descriptions.append(f"strong {trait_name.replace('_', ' ')}")
        elif trait.weight > 0.3:
            trait_descriptions.append(f"moderate {trait_name.replace('_', ' ')}")
    
    trait_string = ", ".join(trait_descriptions) if trait_descriptions else "balanced reasoning"
    
    return (
        f"You are {self.name}. {self.description} "
        f"Your reasoning is characterized by: {trait_string}. "
        f"Your areas of expertise are: {', '.join(self.expertise)}. "
        f"{self.system_prompt_template} "
        f"{f'Current context: {context}' if context else ''}"
    ).strip()
```

**Example output for Technical persona with strong precision:**
```
You are Technical. Code-focused, implementation-oriented with engineering precision.
Your reasoning is characterized by: strong analytical rigor, strong precision.
Your areas of expertise are: code, implementation, debugging, architecture, testing.
```

---

## Bounded Evolution

### Formula

```
Δw = f(feedback) × (1 − w)

Where:
  w = current trait weight
  f(feedback) = feedback_value × evolution_rate
  (1 − w) = convergence factor
```

### Properties

- High-weight traits resist extreme changes (convergence factor approaches 0)
- Low-weight traits respond more readily to feedback (convergence factor approaches 1)
- Weights converge toward 0.0 or 1.0 asymptotically
- Cannot exceed bounds [0.0, 1.0]

### Implementation

```python
def apply_bounded_update(self, feedback_vector: Dict[str, float]) -> Dict[str, Any]:
    evolution_entry = {
        "timestamp": datetime.utcnow().isoformat(),
        "version": self.version,
        "changes": []
    }
    
    for trait_name, trait in self.traits.items():
        feedback_value = feedback_vector.get(trait_name, 0.0)
        delta = feedback_value * trait.evolution_rate * (1.0 - trait.weight)
        new_weight = max(0.0, min(1.0, trait.weight + delta))
        
        evolution_entry["changes"].append({
            "trait": trait_name,
            "from": trait.weight,
            "to": new_weight,
            "delta": new_weight - trait.weight,
            "feedback": feedback_value
        })
        trait.weight = new_weight
    
    self.version += 1
    self.updated_at = datetime.utcnow().isoformat()
    self.evolution_log.append(evolution_entry)
    return evolution_entry
```

### Feedback Vector Construction

The Orchestrator constructs the feedback vector from persona performance:

```python
feedback_vector = {
    trait_name: individual_score  # 0.0–1.0 from persona commentary relevance
    for trait_name in persona.traits.keys()
}
```

All traits receive the same feedback value (the persona's relevance score). Differential evolution rates (`evolution_rate` per trait) determine which traits respond faster.

---

## Persona Routing

### Composite Score Formula

```
composite = 0.4 × domain_match
          + 0.4 × historical_score
          + 0.2 × (1.0 - activation_cost)
```

### Implementation

```python
def route_to_persona(self, query: str, query_domain: str) -> List[Persona]:
    candidates = [
        p for p in self.active_personas.values()
        if p.status in ("active", "stable")
    ]
    
    scored_candidates = []
    for persona in candidates:
        domain_match = 1.0 if query_domain in persona.expertise else 0.3
        historical_score = persona.performance.domain_scores.get(query_domain, 0.5)
        cost_penalty = 1.0 - persona.activation_cost
        composite_score = (
            0.4 * domain_match +
            0.4 * historical_score +
            0.2 * cost_penalty
        )
        scored_candidates.append((persona, composite_score))
    
    scored_candidates.sort(key=lambda x: x[1], reverse=True)
    max_parallel = self.config.get("max_parallel_personas", 3)
    return [p for p, _ in scored_candidates[:max_parallel]]
```

### Domain Inference

```python
DOMAIN_KEYWORDS = {
    "code": ["function", "class", "algorithm", "implement", "debug", "code", "python", "typescript"],
    "research": ["analyze", "study", "evidence", "research", "paper", "data", "statistics"],
    "writing": ["write", "draft", "compose", "article", "blog", "narrative", "story"],
    "architecture": ["system", "design", "architecture", "infrastructure", "deploy", "scale"],
    "governance": ["compliance", "policy", "audit", "risk", "regulation", "governance"]
}
```

The domain with the highest keyword match count in the query is selected.

---

## Lifecycle

### State Machine

```
experimental ──(performance threshold met)──▶ active
     │
     └──(low performance)──▶ pruned

active ──(consistent high performance)──▶ stable
     │
     └──(performance below threshold)──▶ pruned

stable ──(performance below threshold)──▶ pruned

pruned ──(context relevance overlap >= recall_threshold)──▶ active

cold_storage ──(manual recall)──▶ active
```

### State Transitions

| From | To | Condition | Effect |
|---|---|---|---|
| experimental | active | 10+ queries, average_score ≥ 0.4 | Moves to `active/` directory |
| active | stable | 50+ queries, average_score ≥ 0.7 | Moves to `stable/` directory |
| active | pruned | average_score < prune_threshold | Moves to `cold_storage/` directory |
| stable | pruned | average_score < prune_threshold | Moves to `cold_storage/` directory |
| pruned | active | Context overlap ≥ recall_threshold | Returns to `active/` directory |

### Pruning

```python
def prune_persona(self, persona_id: str, reason: str = "performance_threshold") -> bool:
    if persona_id not in self.active_personas:
        return False
    
    persona = self.active_personas[persona_id]
    persona.status = "pruned"
    persona.updated_at = datetime.utcnow().isoformat()
    persona.evolution_log.append({
        "timestamp": datetime.utcnow().isoformat(),
        "event": "pruned",
        "reason": reason
    })
    
    self.cold_storage[persona_id] = persona
    del self.active_personas[persona_id]
    self._save_persona_to_state(persona, "cold_storage")
    return True
```

### Recall

```python
def recall_persona(self, persona_id: str, query_context: str) -> Optional[Persona]:
    if persona_id not in self.cold_storage:
        return None
    
    persona = self.cold_storage[persona_id]
    query_terms = set(query_context.lower().split())
    expertise_terms = set(" ".join(persona.expertise).lower().split())
    overlap = len(query_terms & expertise_terms) / max(len(expertise_terms), 1)
    
    recall_threshold = self.config.get("recall_threshold", 0.3)
    if overlap >= recall_threshold:
        persona.status = "active"
        persona.updated_at = datetime.utcnow().isoformat()
        persona.evolution_log.append({
            "timestamp": datetime.utcnow().isoformat(),
            "event": "recalled",
            "context_overlap": overlap
        })
        self.active_personas[persona_id] = persona
        del self.cold_storage[persona_id]
        return persona
    return None
```

---

## Persistence

### Directory Structure

```
data/personas/
├── experimental/     # New personas under evaluation
├── active/           # Personas in active rotation
├── stable/           # High-performing, rarely changed personas
├── pruned/           # Recently retired (transition state)
└── cold_storage/     # Long-term archive, available for recall
```

### File Format

Each persona is stored as `{persona_id}.json`:

```json
{
  "id": "uuid-1234",
  "name": "Analytical",
  "description": "Rigorous, evidence-based reasoning",
  "traits": {
    "analytical_rigor": {"name": "analytical_rigor", "weight": 0.87, "description": "Depth of analysis", "evolution_rate": 0.03},
    "precision": {"name": "precision", "weight": 0.82, "description": "Accuracy and exactness", "evolution_rate": 0.04}
  },
  "expertise": ["research", "analysis", "data"],
  "activation_cost": 0.3,
  "status": "active",
  "version": 47,
  "created_at": "2026-03-01T00:00:00.000Z",
  "updated_at": "2026-03-29T14:00:00.000Z",
  "performance": {
    "total_queries": 234,
    "total_score": 198.5,
    "last_used": "2026-03-29T14:00:00.000Z",
    "success_rate": 0.87,
    "domain_scores": {"research": 0.92, "analysis": 0.88, "data": 0.85}
  },
  "evolution_log": [...],
  "system_prompt_template": ""
}
```

### Loading

```python
def _load_active_personas(self):
    for state in ["experimental", "active", "stable"]:
        state_dir = os.path.join(self.personas_dir, state)
        for fname in os.listdir(state_dir):
            if fname.endswith(".json"):
                with open(os.path.join(state_dir, fname)) as f:
                    data = json.load(f)
                    persona = self._deserialize_persona(data)
                    self.active_personas[persona.id] = persona
```

### Serialization

```python
def _save_persona_to_state(self, persona: Persona, state: str):
    filepath = os.path.join(self.personas_dir, state, f"{persona.id}.json")
    with open(filepath, "w") as f:
        json.dump(vars(persona), f, indent=2, default=str)
```

---

## Failure Modes

| Failure | Detection | Behavior |
|---|---|---|
| No active personas for domain | Empty routing result | Orchestrator returns "no personas" response |
| Persona inference fails | Exception in generate() | Logged. Other personas continue. Failed persona scored 0.0. |
| Cold storage directory corrupt | JSON parse error | Personas lost. System continues with active personas only. |
| Prune threshold too aggressive | Frequent pruning | Warning. Increase `min_queries_before_prune`. |
| Evolution rate too high | Trait weights oscillate | Warning. Reduce `evolution_rate` in config. |

---

## Cross-References

| Document | Relationship |
|---|---|
| `/docs/06-orchestration-layer/moe_router.md` | Orchestrator routes to personas |
| `/docs/02-inference-layer/local_inference.md` | Personas use inference for commentary |
| `/docs/15-data-models/core.md` | Persona, PersonaTrait, PersonaPerformance schemas |
| `/docs/16-config/system_config.md` | `persona_config` schema |
| `/docs/18-audit-and-compliance/` | Evolution log as audit trail |
