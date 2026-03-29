"""MoE orchestrator: 8-phase query execution pipeline."""

from typing import Dict, List, Any, Optional
from datetime import datetime
import uuid

from sovereign.reasoning.persona_engine import PersonaEngine
from sovereign.memory.knowledge_graph import SovereignKnowledgeGraph
from sovereign.memory.vector_store import SovereignVectorStore
from sovereign.inference.local_engine import LocalInferenceEngine
from sovereign.governance.control_boundary import ControlBoundaryEngine, GovernanceDecision


DOMAIN_KEYWORDS = {
    "code": ["function", "class", "algorithm", "implement", "debug", "code", "python", "typescript"],
    "research": ["analyze", "study", "evidence", "research", "paper", "data", "statistics"],
    "writing": ["write", "draft", "compose", "article", "blog", "narrative", "story"],
    "architecture": ["system", "design", "architecture", "infrastructure", "deploy", "scale"],
    "governance": ["compliance", "policy", "audit", "risk", "regulation", "governance"],
}


class MoEOrchestrator:
    """Mixture-of-Experts orchestrator with 8-phase execution pipeline."""

    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.persona_engine = PersonaEngine(config.get("persona_config", {}))
        self.knowledge_graph = SovereignKnowledgeGraph(config.get("graph_config", {}))
        self.vector_store = SovereignVectorStore(config.get("vector_config", {}))
        self.inference_engine = LocalInferenceEngine(config.get("inference_config", {}))
        self.governance = ControlBoundaryEngine(config.get("governance_config", {}))

    def execute(
        self, query: str, session_id: str, user_context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        execution_trace = {
            "execution_id": str(uuid.uuid4()),
            "query": query,
            "session_id": session_id,
            "started_at": datetime.utcnow().isoformat(),
            "phases": [],
        }

        # Phase 1: Governance Pre-Check
        governance_result = self.governance.evaluate_request(query, session_id, user_context or {})
        execution_trace["phases"].append({
            "phase": "governance_precheck",
            "result": governance_result.audit_record,
        })
        if not governance_result.passed:
            return {
                "response": f"Request blocked. Reason: {governance_result.justification}",
                "blocked": True,
                "governance_result": governance_result.audit_record,
                "execution_trace": execution_trace,
            }

        # Phase 2: Context Retrieval
        vector_results = self.vector_store.query(query, n_results=10)
        query_domain = self._infer_domain(query, vector_results)
        source_node_ids = self._build_query_graph(query, vector_results)
        execution_trace["phases"].append({
            "phase": "context_retrieval",
            "vector_results_count": len(vector_results),
            "graph_nodes_constructed": len(source_node_ids),
            "inferred_domain": query_domain,
        })

        # Phase 3: Persona Routing
        activated_personas = self.persona_engine.route_to_persona(query, query_domain)
        execution_trace["phases"].append({
            "phase": "persona_routing",
            "activated_personas": [p.id for p in activated_personas],
            "persona_count": len(activated_personas),
        })
        if not activated_personas:
            return {
                "response": "No active personas available for this query domain.",
                "no_personas": True,
                "execution_trace": execution_trace,
            }

        # Phase 4: Parallel Persona Commentary
        persona_results = self._execute_persona_passes(query, activated_personas, vector_results)
        execution_trace["phases"].append({
            "phase": "persona_commentary",
            "results_count": len(persona_results),
        })

        # Phase 5: Aggregation and Synthesis
        aggregated = self._aggregate_and_synthesize(query, persona_results, vector_results)
        execution_trace["phases"].append({
            "phase": "aggregation",
            "composite_score": aggregated["evaluation_score"],
            "synthesis_length": len(aggregated["synthesis"]),
        })

        # Phase 6: Governance Post-Check
        output_evaluation = self.governance.evaluate_output(
            aggregated["synthesis"], vector_results, query, governance_result.request_id
        )
        execution_trace["phases"].append({
            "phase": "governance_postcheck",
            "grounding_score": output_evaluation.grounding_score,
            "hallucination_penalty": output_evaluation.hallucination_penalty,
            "flagged_claims_count": len(output_evaluation.flagged_claims),
        })

        # Phase 7: Persona Evolution
        self._update_persona_evolution(activated_personas, persona_results, aggregated["evaluation_score"], query_domain)

        # Phase 8: Pruning
        self._run_pruning_cycle()

        execution_trace["completed_at"] = datetime.utcnow().isoformat()

        return {
            "response": aggregated["synthesis"],
            "evaluation": {
                "composite_score": aggregated["evaluation_score"],
                "grounding_score": output_evaluation.grounding_score,
                "coherence_score": output_evaluation.coherence_score,
                "hallucination_penalty": output_evaluation.hallucination_penalty,
            },
            "provenance": {
                "source_documents": [r["metadata"].get("source", "unknown") for r in vector_results[:5]],
                "activated_personas": [p.name for p in activated_personas],
                "flagged_claims": output_evaluation.flagged_claims,
            },
            "execution_trace": execution_trace,
        }

    def _infer_domain(self, query: str, vector_results: List[Dict]) -> str:
        query_lower = query.lower()
        domain_scores = {}
        for domain, keywords in DOMAIN_KEYWORDS.items():
            domain_scores[domain] = sum(1 for kw in keywords if kw in query_lower)
        return max(domain_scores, key=domain_scores.get)

    def _build_query_graph(self, query: str, vector_results: List[Dict]) -> List[str]:
        node_ids = []
        for result in vector_results:
            node = self.knowledge_graph.add_node(
                label="DOCUMENT",
                content=result["content"][:500],
                source_document_id=result["id"],
                confidence=result["relevance_score"],
            )
            node_ids.append(node.id)
        for i in range(len(node_ids) - 1):
            self.knowledge_graph.add_edge(
                node_ids[i], node_ids[i + 1], relationship="RELATED_TO", weight=0.5, established_by="query_construction"
            )
        return node_ids

    def _execute_persona_passes(
        self, query: str, personas: List, vector_results: List[Dict]
    ) -> List[Dict[str, Any]]:
        context = self._format_context(vector_results)
        results = []
        for persona in personas:
            start_time = datetime.utcnow()
            system_prompt = persona.get_system_prompt(context=query)
            inference_prompt = (
                f"Based on the following context, provide your expert analysis:\n\n"
                f"CONTEXT:\n{context}\n\n"
                f"QUERY: {query}\n\n"
                f"Provide a detailed analysis from your perspective as {persona.name}. "
                f"Reference specific information from the context."
            )
            try:
                commentary = self.inference_engine.generate(inference_prompt, system_prompt, max_tokens=1500)
                latency_ms = (datetime.utcnow() - start_time).total_seconds() * 1000
                results.append({
                    "persona_id": persona.id,
                    "persona_name": persona.name,
                    "commentary": commentary,
                    "relevance_score": self._score_relevance(commentary, query),
                    "key_insights": self._extract_insights(commentary),
                    "latency_ms": latency_ms,
                    "success": True,
                })
            except Exception as e:
                results.append({
                    "persona_id": persona.id,
                    "persona_name": persona.name,
                    "commentary": "",
                    "relevance_score": 0.0,
                    "key_insights": [],
                    "latency_ms": 0,
                    "success": False,
                    "error": str(e),
                })
        return results

    def _aggregate_and_synthesize(
        self, query: str, persona_results: List[Dict], vector_results: List[Dict]
    ) -> Dict[str, Any]:
        successful = [r for r in persona_results if r["success"]]
        if not successful:
            return {"synthesis": "No successful persona passes completed.", "evaluation_score": 0.0}

        synthesis_prompt = (
            "Synthesize the following expert analyses into a single, coherent response. "
            "Preserve key insights. Resolve contradictions explicitly.\n\n"
        )
        for result in successful:
            synthesis_prompt += f"### {result['persona_name']} Analysis:\n{result['commentary']}\n\n"
        synthesis_prompt += f"\nQuery: {query}\n\nProvide a unified synthesis:"

        synthesis = self.inference_engine.generate(
            synthesis_prompt,
            system_prompt="You are a synthesis engine. Combine expert perspectives into clear analysis.",
            max_tokens=2000,
        )

        evaluation_score = self._evaluate_synthesis(
            [r["commentary"] for r in successful],
            [insight for r in successful for insight in r["key_insights"]],
            query,
        )
        return {"synthesis": synthesis, "evaluation_score": evaluation_score}

    def _evaluate_synthesis(self, commentaries: List[str], insights: List[str], query: str) -> float:
        if not commentaries:
            return 0.0
        coverage = min(1.0, len(insights) / max(len(query.split()), 1) * 2.0)
        if len(commentaries) < 2:
            coherence = 1.0
        else:
            all_terms = [set(c.lower().split()) for c in commentaries]
            overlaps = []
            for i in range(len(all_terms)):
                for j in range(i + 1, len(all_terms)):
                    union = all_terms[i] | all_terms[j]
                    intersection = all_terms[i] & all_terms[j]
                    overlaps.append(len(intersection) / max(len(union), 1))
            coherence = sum(overlaps) / max(len(overlaps), 1)
        query_terms = set(query.lower().split())
        all_output = " ".join(commentaries).lower()
        relevance = sum(1 for t in query_terms if t in all_output) / max(len(query_terms), 1)
        return 0.4 * coverage + 0.3 * coherence + 0.3 * relevance

    def _update_persona_evolution(
        self, personas: List, results: List[Dict], aggregate_score: float, domain: str
    ):
        for persona in personas:
            persona_result = next((r for r in results if r["persona_id"] == persona.id), None)
            if not persona_result:
                continue
            individual_score = persona_result.get("relevance_score", aggregate_score)
            feedback_vector = {trait_name: individual_score for trait_name in persona.traits.keys()}
            persona.apply_bounded_update(feedback_vector)
            persona.performance.total_queries += 1
            persona.performance.total_score += individual_score
            persona.performance.last_used = datetime.utcnow().isoformat()
            persona.performance.domain_scores[domain] = (
                persona.performance.domain_scores.get(domain, 0.5) * 0.8 + individual_score * 0.2
            )
            if individual_score >= 0.6:
                persona.performance.success_rate = persona.performance.success_rate * 0.9 + 0.1

    def _run_pruning_cycle(self):
        prune_threshold = self.config.get("prune_threshold", 0.3)
        for persona_id, persona in list(self.persona_engine.active_personas.items()):
            if (
                persona.performance.total_queries >= 10
                and persona.performance.average_score < prune_threshold
            ):
                self.persona_engine.prune_persona(
                    persona_id,
                    reason=f"average_score {persona.performance.average_score:.2f} below threshold",
                )

    def _format_context(self, vector_results: List[Dict]) -> str:
        parts = []
        for i, result in enumerate(vector_results[:5]):
            source = result["metadata"].get("source", "unknown")
            content = result["content"][:400]
            score = result["relevance_score"]
            parts.append(f"[Source {i+1}: {source} | Relevance: {score:.2f}]\n{content}")
        return "\n\n".join(parts)

    def _score_relevance(self, commentary: str, query: str) -> float:
        query_terms = set(query.lower().split())
        commentary_terms = set(commentary.lower().split())
        return len(query_terms & commentary_terms) / max(len(query_terms), 1)

    def _extract_insights(self, commentary: str) -> List[str]:
        sentences = [s.strip() for s in commentary.split(".") if len(s.strip()) > 40]
        return sentences[:3]