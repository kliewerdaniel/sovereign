"""Persona engine: lifecycle management, routing, and bounded evolution."""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any
from datetime import datetime
import json
import os
import uuid


@dataclass
class PersonaTrait:
    name: str
    weight: float
    description: str
    evolution_rate: float = 0.05


@dataclass
class PersonaPerformance:
    total_queries: int = 0
    total_score: float = 0.0
    last_used: Optional[str] = None
    success_rate: float = 0.0
    domain_scores: Dict[str, float] = field(default_factory=dict)

    @property
    def average_score(self) -> float:
        if self.total_queries == 0:
            return 0.0
        return self.total_score / self.total_queries


@dataclass
class Persona:
    id: str
    name: str
    description: str
    traits: Dict[str, PersonaTrait]
    expertise: List[str]
    activation_cost: float = 0.3
    status: str = "experimental"
    version: int = 1
    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    updated_at: Optional[str] = None
    performance: PersonaPerformance = field(default_factory=PersonaPerformance)
    evolution_log: List[Dict[str, Any]] = field(default_factory=list)
    system_prompt_template: str = ""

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

    def apply_bounded_update(self, feedback_vector: Dict[str, float]) -> Dict[str, Any]:
        evolution_entry = {
            "timestamp": datetime.utcnow().isoformat(),
            "version": self.version,
            "changes": [],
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
                "feedback": feedback_value,
            })
            trait.weight = new_weight
        self.version += 1
        self.updated_at = datetime.utcnow().isoformat()
        self.evolution_log.append(evolution_entry)
        return evolution_entry


class PersonaEngine:
    """Manages the complete lifecycle of sovereign personas."""

    LIFECYCLE_STATES = ["experimental", "active", "stable", "pruned"]

    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.active_personas: Dict[str, Persona] = {}
        self.cold_storage: Dict[str, Persona] = {}
        self.personas_dir = config.get("personas_dir", "./data/personas")
        self._ensure_directory_structure()
        self._load_active_personas()

    def _ensure_directory_structure(self):
        for state in self.LIFECYCLE_STATES:
            os.makedirs(os.path.join(self.personas_dir, state), exist_ok=True)
        os.makedirs(os.path.join(self.personas_dir, "cold_storage"), exist_ok=True)

    def _load_active_personas(self):
        for state in ["experimental", "active", "stable"]:
            state_dir = os.path.join(self.personas_dir, state)
            if not os.path.exists(state_dir):
                continue
            for fname in os.listdir(state_dir):
                if fname.endswith(".json"):
                    with open(os.path.join(state_dir, fname)) as f:
                        data = json.load(f)
                        persona = self._deserialize_persona(data)
                        self.active_personas[persona.id] = persona

    def route_to_persona(self, query: str, query_domain: str) -> List[Persona]:
        candidates = [
            p for p in self.active_personas.values() if p.status in ("active", "stable")
        ]
        scored_candidates = []
        for persona in candidates:
            domain_match = 1.0 if query_domain in persona.expertise else 0.3
            historical_score = persona.performance.domain_scores.get(query_domain, 0.5)
            cost_penalty = 1.0 - persona.activation_cost
            composite_score = (
                0.4 * domain_match + 0.4 * historical_score + 0.2 * cost_penalty
            )
            scored_candidates.append((persona, composite_score))
        scored_candidates.sort(key=lambda x: x[1], reverse=True)
        max_parallel = self.config.get("max_parallel_personas", 3)
        return [p for p, _ in scored_candidates[:max_parallel]]

    def prune_persona(self, persona_id: str, reason: str = "performance_threshold") -> bool:
        if persona_id not in self.active_personas:
            return False
        persona = self.active_personas[persona_id]
        persona.status = "pruned"
        persona.updated_at = datetime.utcnow().isoformat()
        persona.evolution_log.append({
            "timestamp": datetime.utcnow().isoformat(),
            "event": "pruned",
            "reason": reason,
        })
        self.cold_storage[persona_id] = persona
        del self.active_personas[persona_id]
        self._save_persona_to_state(persona, "cold_storage")
        return True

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
                "context_overlap": overlap,
            })
            self.active_personas[persona_id] = persona
            del self.cold_storage[persona_id]
            return persona
        return None

    def _deserialize_persona(self, data: Dict[str, Any]) -> Persona:
        traits = {}
        for k, v in data.get("traits", {}).items():
            if isinstance(v, dict):
                traits[k] = PersonaTrait(**v)
            else:
                traits[k] = PersonaTrait(name=k, weight=float(v), description="", evolution_rate=0.05)
        perf_data = data.get("performance", {})
        performance = PersonaPerformance(
            total_queries=perf_data.get("total_queries", 0),
            total_score=perf_data.get("total_score", 0.0),
            last_used=perf_data.get("last_used"),
            success_rate=perf_data.get("success_rate", 0.0),
            domain_scores=perf_data.get("domain_scores", {}),
        )
        return Persona(
            id=data.get("id", str(uuid.uuid4())),
            name=data["name"],
            description=data.get("description", ""),
            traits=traits,
            expertise=data.get("expertise", []),
            activation_cost=data.get("activation_cost", 0.3),
            status=data.get("status", "experimental"),
            version=data.get("version", 1),
            created_at=data.get("created_at", datetime.utcnow().isoformat()),
            performance=performance,
            evolution_log=data.get("evolution_log", []),
            system_prompt_template=data.get("system_prompt_template", ""),
        )

    def _save_persona_to_state(self, persona: Persona, state: str):
        filepath = os.path.join(self.personas_dir, state, f"{persona.id}.json")
        with open(filepath, "w") as f:
            json.dump(vars(persona), f, indent=2, default=str)