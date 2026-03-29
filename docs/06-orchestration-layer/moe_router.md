# SOVEREIGN: MoE Orchestrator

## Purpose

The MoE (Mixture-of-Experts) Orchestrator is the execution engine of SOVEREIGN. It receives queries from the API gateway, coordinates all seven layers, manages the 8-phase execution pipeline, routes to specialist personas, aggregates parallel commentary passes, and returns synthesized responses with full execution traces and provenance metadata.

## Responsibility

- Execute the 8-phase query pipeline end-to-end
- Route queries to specialist personas via composite scoring
- Coordinate parallel persona commentary passes
- Aggregate and synthesize multi-persona results
- Manage execution traces for every query
- Trigger persona evolution and pruning cycles

## Scope Boundaries

The Orchestrator does NOT:
- Handle HTTP/WebSocket transport (API Gateway responsibility)
- Execute inference directly (delegates to Inference Layer)
- Evaluate output quality (delegates to Governance Layer)
- Store or retrieve documents directly (delegates to Memory Layer)
- Manage persona lifecycle states (delegates to Persona Engine)

---

## 8-Phase Pipeline

```
Phase 1: Governance Pre-Check
    │
    ▼
Phase 2: Context Retrieval
    │
    ▼
Phase 3: Persona Routing
    │
    ▼
Phase 4: Parallel Persona Commentary
    │
    ▼
Phase 5: Aggregation and Synthesis
    │
    ▼
Phase 6: Governance Post-Check
    │
    ▼
Phase 7: Persona Evolution
    │
    ▼
Phase 8: Pruning Cycle
```

### Phase 1: Governance Pre-Check

**Input:** Query string, session ID, user context

**Process:**
1. Call `governance.evaluate_request(query, session_id, user_context)`
2. Classify intent (INFORMATIONAL, GENERATIVE, ANALYTICAL, EXECUTABLE, ADMINISTRATIVE)
3. Compute risk score
4. Make governance decision (PROCEED, PROCEED_WITH_LOGGING, REQUIRE_CONFIRMATION, BLOCK)

**Output:** `ControlBoundaryResult`

**Early exit:** If `governance_decision == BLOCK`, return blocked response immediately. Phases 2–8 are skipped.

### Phase 2: Context Retrieval

**Input:** Query string

**Process:**
1. Call `vector_store.query(query, n_results=10)` to get candidate documents
2. Infer query domain from keywords
3. Call `knowledge_graph.build_query_graph(query, vector_results)` to construct query-scoped graph
4. Format context for persona inference

**Output:** `vector_results`, `source_node_ids`, `query_domain`, `formatted_context`

### Phase 3: Persona Routing

**Input:** Query string, query domain

**Process:**
1. Call `persona_engine.route_to_persona(query, query_domain)`
2. Score candidates: `0.4 × domain_match + 0.4 × historical_score + 0.2 × (1 - activation_cost)`
3. Select top-k personas (default: max_parallel_personas = 3)

**Output:** `List[Persona]` (activated personas)

### Phase 4: Parallel Persona Commentary

**Input:** Query, activated personas, vector results, context

**Process:**
For each activated persona:
1. Build persona-specific system prompt via `persona.get_system_prompt(context=query)`
2. Construct inference prompt with context and query
3. Call `inference_engine.generate(prompt, system_prompt, model=specialist_model)`
4. Score relevance of commentary against query terms
5. Extract key insights (top 3 sentences)
6. Record latency

**Output:** `List[PersonaCommentaryResult]`

**Error handling:** If one persona fails, other personas continue. Failed persona scored as 0.0.

### Phase 5: Aggregation and Synthesis

**Input:** Persona commentary results, query

**Process:**
1. Filter to successful results (`success == True`)
2. Build synthesis prompt with all commentaries
3. Call `inference_engine.generate()` with synthesis system prompt
4. Evaluate synthesis quality (coverage, coherence, relevance)

**Output:** `synthesis_text`, `evaluation_score`

### Phase 6: Governance Post-Check

**Input:** Synthesis output, source nodes, query, request ID

**Process:**
1. Call `governance.evaluate_output(output, source_nodes, query, request_id)`
2. Compute grounding score (overlap with source terms)
3. Compute coherence score (sentence structure analysis)
4. Compute coverage score (query term coverage)
5. Detect hallucinations (claims not in source material)
6. Extract flagged claims (up to 5)

**Output:** `OutputEvaluationResult`

### Phase 7: Persona Evolution

**Input:** Activated personas, commentary results, aggregate score, domain

**Process:**
For each activated persona:
1. Compute individual score from commentary relevance
2. Build feedback vector (all traits receive same score)
3. Apply bounded update: `Δw = f(feedback) × (1 - w)`
4. Update performance history (total_queries, total_score, domain_scores)
5. Update success rate if score ≥ 0.6

**Output:** Updated persona trait weights and performance metrics

### Phase 8: Pruning Cycle

**Input:** All active personas, prune threshold

**Process:**
1. Identify personas with `total_queries >= min_queries_before_prune` AND `average_score < prune_threshold`
2. Prune qualifying personas to cold storage with reason logging

**Output:** List of pruned persona IDs (logged)

---

## Interfaces

```python
class Orchestrator(Protocol):
    def execute(self, query: str, session_id: str,
                user_context: Optional[Dict[str, Any]]) -> Dict[str, Any]: ...
```

### Output Schema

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
    },
    "blocked": bool,                    # True if governance blocked
    "no_personas": bool                 # True if no personas available
}
```

---

## Implementation

```python
# sovereign/orchestration/moe_orchestrator.py

from typing import Dict, List, Any, Optional
from datetime import datetime
import uuid


class MoEOrchestrator:
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.persona_engine = PersonaEngine(config.get("persona_config", {}))
        self.knowledge_graph = SovereignKnowledgeGraph(config.get("graph_config", {}))
        self.vector_store = SovereignVectorStore(config.get("vector_config", {}))
        self.inference_engine = LocalInferenceEngine(config.get("inference_config", {}))
        self.governance = ControlBoundaryEngine(config.get("governance_config", {}))

    def execute(self, query: str, session_id: str,
                user_context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        execution_trace = {
            "execution_id": str(uuid.uuid4()),
            "query": query,
            "session_id": session_id,
            "started_at": datetime.utcnow().isoformat(),
            "phases": []
        }

        # Phase 1: Governance Pre-Check
        governance_result = self.governance.evaluate_request(
            query, session_id, user_context or {}
        )
        execution_trace["phases"].append({
            "phase": "governance_precheck",
            "result": governance_result.audit_record
        })
        if not governance_result.passed:
            return self._build_blocked_response(query, governance_result, execution_trace)

        # Phase 2: Context Retrieval
        vector_results = self.vector_store.query(query, n_results=10)
        query_domain = self._infer_domain(query, vector_results)
        source_node_ids = self._build_query_graph(query, vector_results)
        execution_trace["phases"].append({
            "phase": "context_retrieval",
            "vector_results_count": len(vector_results),
            "graph_nodes_constructed": len(source_node_ids),
            "inferred_domain": query_domain
        })

        # Phase 3: Persona Routing
        activated_personas = self.persona_engine.route_to_persona(query, query_domain)
        execution_trace["phases"].append({
            "phase": "persona_routing",
            "activated_personas": [p.id for p in activated_personas],
            "persona_count": len(activated_personas)
        })
        if not activated_personas:
            return self._build_no_persona_response(query, execution_trace)

        # Phase 4: Parallel Persona Commentary
        persona_results = self._execute_persona_passes(
            query, activated_personas, vector_results, source_node_ids
        )
        execution_trace["phases"].append({
            "phase": "persona_commentary",
            "results_count": len(persona_results)
        })

        # Phase 5: Aggregation and Synthesis
        aggregated_response = self._aggregate_and_synthesize(
            query, persona_results, vector_results
        )
        execution_trace["phases"].append({
            "phase": "aggregation",
            "composite_score": aggregated_response["evaluation_score"],
            "synthesis_length": len(aggregated_response["synthesis"])
        })

        # Phase 6: Governance Post-Check
        output_evaluation = self.governance.evaluate_output(
            aggregated_response["synthesis"],
            vector_results,
            query,
            governance_result.request_id
        )
        execution_trace["phases"].append({
            "phase": "governance_postcheck",
            "grounding_score": output_evaluation.grounding_score,
            "hallucination_penalty": output_evaluation.hallucination_penalty,
            "flagged_claims_count": len(output_evaluation.flagged_claims)
        })

        # Phase 7: Persona Evolution
        self._update_persona_evolution(
            activated_personas, persona_results,
            aggregated_response["evaluation_score"], query_domain
        )

        # Phase 8: Pruning
        self._run_pruning_cycle()

        execution_trace["completed_at"] = datetime.utcnow().isoformat()

        return {
            "response": aggregated_response["synthesis"],
            "evaluation": {
                "composite_score": aggregated_response["evaluation_score"],
                "grounding_score": output_evaluation.grounding_score,
                "coherence_score": output_evaluation.coherence_score,
                "hallucination_penalty": output_evaluation.hallucination_penalty
            },
            "provenance": {
                "source_documents": [r["metadata"].get("source") for r in vector_results[:5]],
                "activated_personas": [p.name for p in activated_personas],
                "flagged_claims": output_evaluation.flagged_claims
            },
            "execution_trace": execution_trace
        }
```

---

## Domain Inference

```python
def _infer_domain(self, query: str, vector_results: List[Dict]) -> str:
    domain_keywords = {
        "code": ["function", "class", "algorithm", "implement", "debug", "code", "python", "typescript"],
        "research": ["analyze", "study", "evidence", "research", "paper", "data", "statistics"],
        "writing": ["write", "draft", "compose", "article", "blog", "narrative", "story"],
        "architecture": ["system", "design", "architecture", "infrastructure", "deploy", "scale"],
        "governance": ["compliance", "policy", "audit", "risk", "regulation", "governance"]
    }
    query_lower = query.lower()
    domain_scores = {}
    for domain, keywords in domain_keywords.items():
        domain_scores[domain] = sum(1 for kw in keywords if kw in query_lower)
    return max(domain_scores, key=domain_scores.get)
```

---

## Synthesis Evaluation

```python
def _evaluate_synthesis(self, commentaries: List[str],
                          insights: List[str], query: str) -> float:
    if not commentaries:
        return 0.0

    # Coverage: how many query terms are addressed
    coverage = min(1.0, len(insights) / max(len(query.split()), 1) * 2.0)

    # Coherence: pairwise overlap between commentaries
    if len(commentaries) < 2:
        coherence = 1.0
    else:
        all_terms = [set(c.lower().split()) for c in commentaries]
        pairwise_overlaps = []
        for i in range(len(all_terms)):
            for j in range(i + 1, len(all_terms)):
                union = all_terms[i] | all_terms[j]
                intersection = all_terms[i] & all_terms[j]
                pairwise_overlaps.append(len(intersection) / max(len(union), 1))
        coherence = sum(pairwise_overlaps) / max(len(pairwise_overlaps), 1)

    # Relevance: query term presence in output
    query_terms = set(query.lower().split())
    all_output = " ".join(commentaries).lower()
    relevance = sum(1 for t in query_terms if t in all_output) / max(len(query_terms), 1)

    return 0.4 * coverage + 0.3 * coherence + 0.3 * relevance
```

---

## Failure Modes

| Failure | Phase | Behavior |
|---|---|---|
| Governance blocks request | 1 | Return blocked response with justification |
| No personas available | 3 | Return "no personas" response |
| All persona passes fail | 4 | Return error response with execution trace |
| Synthesis generation fails | 5 | Return raw persona commentaries as fallback |
| Governance post-check fails | 6 | Log error, return response without evaluation metadata |
| Persona evolution fails | 7 | Log error, continue (non-critical) |
| Pruning cycle fails | 8 | Log error, continue (non-critical) |

---

## Cross-References

| Document | Relationship |
|---|---|
| `/docs/07-api-layer/` | API Gateway calls orchestrator.execute() |
| `/docs/09-persona-system/persona_model.md` | Persona routing and evolution |
| `/docs/02-inference-layer/local_inference.md` | Inference for commentary and synthesis |
| `/docs/03-memory-layer/overview.md` | Context retrieval |
| `/docs/14-control-boundary/engine.md` | Governance pre/post checks |
| `/docs/15-data-models/core.md` | OrchestrationResult, ExecutionTrace schemas |