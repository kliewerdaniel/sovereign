# SOVEREIGN: Reasoning Layer

## Purpose

The Reasoning Layer is the cognitive core of SOVEREIGN. It manages persona lifecycle, executes persona-specific reasoning passes against memory substrates, and provides SpecGen for deterministic code generation. This layer translates query context into specialized commentary through the lens of activated personas.

## Responsibility

- Manage persona lifecycle: creation, evolution, pruning, recall
- Execute persona-specific reasoning passes against memory context
- Generate persona system prompts from trait weights
- Provide deterministic code generation via SpecGen
- Track persona performance and update trait weights via bounded evolution

## Scope Boundaries

The Reasoning Layer does NOT:
- Route queries to personas (Orchestrator responsibility)
- Execute inference directly (delegates to Inference Layer)
- Retrieve context (delegates to Memory Layer)
- Evaluate output quality (delegates to Governance Layer)

---

## Components

### Persona Engine

The persona engine manages the complete lifecycle of sovereign personas. See `/docs/09-persona-system/persona_model.md` for full specification.

**Key operations:**
- `route_to_persona(query, domain)` → Select best personas for query
- `prune_persona(persona_id, reason)` → Retire underperforming persona
- `recall_persona(persona_id, query_context)` → Restore pruned persona if relevant
- `apply_bounded_update(feedback_vector)` → Evolve trait weights

**Lifecycle states:**
```
experimental → active → stable → pruned → cold_storage → (recalled) → active
```

### SpecGen

Deterministic code generation from structured specifications. See `/docs/13-specgen/specgen.md` for full specification.

**Key operations:**
- `generate_component(spec)` → Generate implementation + tests from ComponentSpec
- Pattern retrieval via vector search
- Zero-temperature, fixed-seed generation for determinism

---

## Reasoning Pass Execution

When the Orchestrator activates personas for a query, the Reasoning Layer executes a reasoning pass for each persona:

```
1. Receive: query, persona, context (vector results + graph nodes)
2. Build persona system prompt from trait weights
3. Construct inference prompt with context and query
4. Call inference_engine.generate()
5. Score relevance against query terms
6. Extract key insights (top 3 sentences)
7. Return PersonaCommentaryResult
```

### System Prompt Construction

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

### Inference Prompt Construction

```python
inference_prompt = (
    f"Based on the following context, provide your expert analysis:\n\n"
    f"CONTEXT:\n{context}\n\n"
    f"QUERY: {query}\n\n"
    f"Provide a detailed analysis from your perspective as {persona.name}. "
    f"Reference specific information from the context. "
    f"Identify key insights and any limitations in the available information."
)
```

---

## Dependencies

| Dependency | Purpose |
|---|---|
| Layer 1 (Inference) | Generate persona commentary and SpecGen output |
| Layer 2 (Memory) | Context for reasoning passes; pattern retrieval for SpecGen |
| Configuration | Persona directory, evolution parameters, SpecGen settings |

---

## Failure Modes

| Failure | Behavior |
|---|---|
| No active personas for domain | Return empty commentary list. Orchestrator returns "no personas" response. |
| Persona inference fails | Log error. Other personas continue. Failed persona scored as 0.0. |
| SpecGen inference fails | `RuntimeError` propagated to caller. |
| Cold storage directory corrupt | Personas lost. System continues with active personas only. |

---

## Cross-References

| Document | Relationship |
|---|---|
| `/docs/09-persona-system/persona_model.md` | Full persona data model and lifecycle |
| `/docs/13-specgen/specgen.md` | SpecGen specification |
| `/docs/06-orchestration-layer/moe_router.md` | Orchestrator consumes reasoning passes |
| `/docs/02-inference-layer/local_inference.md` | Inference engine used for generation |
| `/docs/03-memory-layer/overview.md` | Memory provides context for reasoning |