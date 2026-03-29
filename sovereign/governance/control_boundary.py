"""Control boundary engine: intent evaluation, output scoring, audit trail."""

from dataclasses import dataclass, field
from typing import Dict, Any, Optional, List
from datetime import datetime
from enum import Enum
import uuid
import json
import os


class IntentCategory(Enum):
    INFORMATIONAL = "informational"
    GENERATIVE = "generative"
    ANALYTICAL = "analytical"
    EXECUTABLE = "executable"
    ADMINISTRATIVE = "administrative"


class GovernanceDecision(Enum):
    PROCEED = "proceed"
    PROCEED_WITH_LOGGING = "proceed_with_logging"
    REQUIRE_CONFIRMATION = "require_confirmation"
    BLOCK = "block"


@dataclass
class ControlBoundaryResult:
    request_id: str
    intent_category: IntentCategory
    governance_decision: GovernanceDecision
    risk_score: float
    justification: str
    audit_record: Dict[str, Any]
    timestamp: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    passed: bool = True


@dataclass
class OutputEvaluationResult:
    request_id: str
    grounding_score: float
    coherence_score: float
    coverage_score: float
    hallucination_penalty: float
    composite_score: float
    flagged_claims: List[str]
    audit_record: Dict[str, Any]
    timestamp: str = field(default_factory=lambda: datetime.utcnow().isoformat())


class ControlBoundaryEngine:
    """The governance conscience of SOVEREIGN."""

    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.audit_log_path = config.get("audit_log_path", "./logs/audit.jsonl")
        self.risk_thresholds = config.get("risk_thresholds", {
            "block": 0.9,
            "require_confirmation": 0.7,
            "enhanced_logging": 0.4,
        })
        self._init_audit_log()

    def _init_audit_log(self):
        os.makedirs(os.path.dirname(self.audit_log_path), exist_ok=True)

    def evaluate_request(
        self, query: str, session_id: str, user_context: Dict[str, Any]
    ) -> ControlBoundaryResult:
        request_id = str(uuid.uuid4())
        intent_category = self._classify_intent(query)
        risk_score = self._compute_risk_score(query, intent_category, user_context)
        governance_decision = self._make_governance_decision(risk_score, intent_category)
        justification = self._generate_justification(intent_category, risk_score, governance_decision)

        audit_record = {
            "timestamp": datetime.utcnow().isoformat(),
            "request_id": request_id,
            "session_id": session_id,
            "entry_type": "request",
            "data": {
                "query_hash": hash(query),
                "intent_category": intent_category.value,
                "risk_score": risk_score,
                "governance_decision": governance_decision.value,
                "justification": justification,
            },
        }
        self._append_to_audit_log(audit_record)

        return ControlBoundaryResult(
            request_id=request_id,
            intent_category=intent_category,
            governance_decision=governance_decision,
            risk_score=risk_score,
            justification=justification,
            audit_record=audit_record,
            passed=(governance_decision != GovernanceDecision.BLOCK),
        )

    def evaluate_output(
        self,
        output: str,
        source_nodes: List[Dict],
        query: str,
        request_id: str,
    ) -> OutputEvaluationResult:
        grounding_score = self._compute_grounding_score(output, source_nodes)
        coherence_score = self._compute_coherence_score(output)
        coverage_score = self._compute_coverage_score(output, query)
        hallucination_penalty = self._detect_hallucinations(output, source_nodes)
        flagged_claims = self._extract_flagged_claims(output, source_nodes)

        composite_score = max(
            0.0,
            min(
                1.0,
                0.35 * grounding_score
                + 0.30 * coherence_score
                + 0.25 * coverage_score
                - 0.10 * hallucination_penalty,
            ),
        )

        audit_record = {
            "timestamp": datetime.utcnow().isoformat(),
            "request_id": request_id,
            "entry_type": "output",
            "data": {
                "grounding_score": grounding_score,
                "coherence_score": coherence_score,
                "coverage_score": coverage_score,
                "hallucination_penalty": hallucination_penalty,
                "composite_score": composite_score,
                "flagged_claims_count": len(flagged_claims),
            },
        }
        self._append_to_audit_log(audit_record)

        return OutputEvaluationResult(
            request_id=request_id,
            grounding_score=grounding_score,
            coherence_score=coherence_score,
            coverage_score=coverage_score,
            hallucination_penalty=hallucination_penalty,
            composite_score=composite_score,
            flagged_claims=flagged_claims,
            audit_record=audit_record,
        )

    def _classify_intent(self, query: str) -> IntentCategory:
        query_lower = query.lower()
        if any(k in query_lower for k in ["delete", "modify", "update", "configure", "install"]):
            return IntentCategory.ADMINISTRATIVE
        if any(k in query_lower for k in ["execute", "run", "deploy", "create file", "write to"]):
            return IntentCategory.EXECUTABLE
        if any(k in query_lower for k in ["analyze", "compare", "evaluate", "assess"]):
            return IntentCategory.ANALYTICAL
        if any(k in query_lower for k in ["write", "generate", "create", "draft", "produce"]):
            return IntentCategory.GENERATIVE
        return IntentCategory.INFORMATIONAL

    def _compute_risk_score(
        self, query: str, intent: IntentCategory, context: Dict[str, Any]
    ) -> float:
        base_scores = {
            IntentCategory.INFORMATIONAL: 0.1,
            IntentCategory.GENERATIVE: 0.3,
            IntentCategory.ANALYTICAL: 0.2,
            IntentCategory.EXECUTABLE: 0.6,
            IntentCategory.ADMINISTRATIVE: 0.8,
        }
        return base_scores.get(intent, 0.5)

    def _make_governance_decision(
        self, risk_score: float, intent: IntentCategory
    ) -> GovernanceDecision:
        if risk_score >= self.risk_thresholds["block"]:
            return GovernanceDecision.BLOCK
        if risk_score >= self.risk_thresholds["require_confirmation"]:
            return GovernanceDecision.REQUIRE_CONFIRMATION
        if risk_score >= self.risk_thresholds["enhanced_logging"]:
            return GovernanceDecision.PROCEED_WITH_LOGGING
        return GovernanceDecision.PROCEED

    def _generate_justification(
        self, intent: IntentCategory, risk_score: float, decision: GovernanceDecision
    ) -> str:
        return (
            f"Intent classified as {intent.value} with risk score {risk_score:.2f}. "
            f"Governance decision: {decision.value}."
        )

    def _compute_grounding_score(self, output: str, source_nodes: List[Dict]) -> float:
        if not source_nodes:
            return 0.0
        source_terms = set()
        for node in source_nodes:
            content = node.get("content", "")
            source_terms.update(content.lower().split())
        output_terms = set(output.lower().split())
        overlap = len(output_terms & source_terms)
        return min(1.0, overlap / max(len(output_terms), 1) * 3.0)

    def _compute_coherence_score(self, output: str) -> float:
        sentences = [s.strip() for s in output.split(".") if s.strip()]
        if len(sentences) < 2:
            return 1.0
        return min(1.0, 0.5 + (len(sentences) / 20.0))

    def _compute_coverage_score(self, output: str, query: str) -> float:
        query_terms = set(query.lower().split())
        output_text = output.lower()
        covered = sum(1 for term in query_terms if term in output_text)
        return covered / max(len(query_terms), 1)

    def _detect_hallucinations(self, output: str, source_nodes: List[Dict]) -> float:
        specific_claims = [
            word
            for word in output.split()
            if word.replace(",", "").replace(".", "").isdigit()
            or (len(word) > 2 and word[0].isupper())
        ]
        if not specific_claims or not source_nodes:
            return 0.0
        source_content = " ".join(n.get("content", "") for n in source_nodes).lower()
        ungrounded = sum(1 for claim in specific_claims if claim.lower() not in source_content)
        return min(1.0, ungrounded / max(len(specific_claims), 1))

    def _extract_flagged_claims(self, output: str, source_nodes: List[Dict]) -> List[str]:
        source_content = " ".join(n.get("content", "") for n in source_nodes).lower()
        sentences = [s.strip() for s in output.split(".") if s.strip()]
        flagged = []
        for sentence in sentences:
            key_terms = [w for w in sentence.split() if len(w) > 5]
            if key_terms and not any(t.lower() in source_content for t in key_terms):
                flagged.append(sentence)
        return flagged[:5]

    def _append_to_audit_log(self, record: Dict[str, Any]):
        with open(self.audit_log_path, "a") as f:
            f.write(json.dumps(record) + "\n")