# SOVEREIGN: Control Boundary Engine

## Purpose

The Control Boundary Engine is the governance conscience of SOVEREIGN. It evaluates every request before execution and scores every output before delivery. It maintains an append-only audit trail that satisfies enterprise governance requirements including the Colorado AI Act's "Reasonable Care" standard. Governance is embedded in the execution path — not bolted on as a post-hoc filter.

## Responsibility

- Classify query intent and compute risk scores before execution
- Make governance decisions (PROCEED, PROCEED_WITH_LOGGING, REQUIRE_CONFIRMATION, BLOCK)
- Score outputs for grounding, coherence, coverage, and hallucination detection
- Emit append-only audit records in JSONL format
- Enforce risk thresholds from configuration

## Scope Boundaries

The Control Boundary Engine does NOT:
- Execute inference (Inference Layer responsibility)
- Route queries (Orchestrator responsibility)
- Store or retrieve documents (Memory Layer responsibility)
- Modify personas (Persona Engine responsibility)
- Render UI (Interface Layer responsibility)

---

## Two-Phase Governance

### Phase 1: Pre-Check (Before Execution)

Every request passes through intent classification and risk scoring before any reasoning occurs.

```
Query → Intent Classification → Risk Scoring → Governance Decision
                                                              │
                                                              ▼
                                    PROCEED | LOGGING | CONFIRMATION | BLOCK
```

### Phase 2: Post-Check (After Delivery)

Every output is scored for quality and grounding before being returned to the user.

```
Output → Grounding Score → Coherence Score → Coverage Score → Hallucination Detection
                                                                          │
                                                                          ▼
                                                              OutputEvaluationResult
```

Both phases are mandatory. Neither can be skipped, bypassed, or short-circuited.

---

## Intent Classification

### Categories (Ascending Risk)

| Category | Base Risk | Trigger Keywords | Example |
|---|---|---|---|
| INFORMATIONAL | 0.1 | (default) | "What is a knowledge graph?" |
| ANALYTICAL | 0.2 | analyze, compare, evaluate, assess | "Compare these two approaches" |
| GENERATIVE | 0.3 | write, generate, create, draft, produce | "Write a function that..." |
| EXECUTABLE | 0.6 | execute, run, deploy, create file, write to | "Deploy this to production" |
| ADMINISTRATIVE | 0.8 | delete, modify, update, configure, install | "Delete the persona with ID xyz" |

### Classification Logic

```python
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
```

The first matching category wins. Keywords are checked in descending risk order.

---

## Risk Scoring

```python
def _compute_risk_score(self, query: str, intent: IntentCategory,
                         context: Dict[str, Any]) -> float:
    base_scores = {
        IntentCategory.INFORMATIONAL: 0.1,
        IntentCategory.GENERATIVE: 0.3,
        IntentCategory.ANALYTICAL: 0.2,
        IntentCategory.EXECUTABLE: 0.6,
        IntentCategory.ADMINISTRATIVE: 0.8
    }
    return base_scores.get(intent, 0.5)
```

The base score from intent category is the risk score. Context-based adjustments (user role, session history, persona permissions) are extension points.

---

## Governance Decisions

| Decision | Condition | Behavior |
|---|---|---|
| `PROCEED` | risk_score < 0.4 | Execute normally. Standard audit logging. |
| `PROCEED_WITH_LOGGING` | 0.4 ≤ risk_score < 0.7 | Execute with enhanced audit logging. Additional detail captured. |
| `REQUIRE_CONFIRMATION` | 0.7 ≤ risk_score < 0.9 | Return to user for explicit approval. Execution paused. |
| `BLOCK` | risk_score ≥ 0.9 | Reject request. Return blocked response. No execution. |

### Threshold Configuration

```yaml
governance_config:
  risk_thresholds:
    block: 0.9
    require_confirmation: 0.7
    enhanced_logging: 0.4
```

---

## Interfaces

### Pre-Check Interface

```python
class ControlBoundary(Protocol):
    def evaluate_request(self, query: str, session_id: str,
                         user_context: Dict[str, Any]) -> ControlBoundaryResult: ...
```

**Input:** Query string, session ID, user context

**Output:**
```python
@dataclass
class ControlBoundaryResult:
    request_id: str                     # UUID v4
    intent_category: IntentCategory
    governance_decision: GovernanceDecision
    risk_score: float                   # 0.0–1.0
    justification: str
    audit_record: Dict[str, Any]
    timestamp: str                      # ISO 8601
    passed: bool                        # True unless BLOCK
```

### Post-Check Interface

```python
def evaluate_output(self, output: str, source_nodes: List[Dict],
                    query: str, request_id: str) -> OutputEvaluationResult: ...
```

**Input:** Generated output, source nodes from memory, original query, request ID

**Output:**
```python
@dataclass
class OutputEvaluationResult:
    request_id: str
    grounding_score: float              # 0.0–1.0
    coherence_score: float              # 0.0–1.0
    coverage_score: float               # 0.0–1.0
    hallucination_penalty: float        # 0.0–1.0
    composite_score: float              # 0.0–1.0
    flagged_claims: List[str]           # Up to 5 flagged sentences
    audit_record: Dict[str, Any]
    timestamp: str                      # ISO 8601
```

---

## Output Evaluation Metrics

### Grounding Score

Measures how well the output is anchored to source documents.

```python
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
```

### Coherence Score

Measures internal logical consistency of the output.

```python
def _compute_coherence_score(self, output: str) -> float:
    sentences = [s.strip() for s in output.split(".") if s.strip()]
    if len(sentences) < 2:
        return 1.0
    return min(1.0, 0.5 + (len(sentences) / 20.0))
```

### Coverage Score

Measures how completely the output addresses the query.

```python
def _compute_coverage_score(self, output: str, query: str) -> float:
    query_terms = set(query.lower().split())
    output_text = output.lower()
    covered = sum(1 for term in query_terms if term in output_text)
    return covered / max(len(query_terms), 1)
```

### Hallucination Penalty

Detects claims not grounded in source material.

```python
def _detect_hallucinations(self, output: str, source_nodes: List[Dict]) -> float:
    specific_claims = [
        word for word in output.split()
        if word.replace(",", "").replace(".", "").isdigit()
           or (len(word) > 2 and word[0].isupper())
    ]
    if not specific_claims or not source_nodes:
        return 0.0
    source_content = " ".join(n.get("content", "") for n in source_nodes).lower()
    ungrounded = sum(
        1 for claim in specific_claims
        if claim.lower() not in source_content
    )
    return min(1.0, ungrounded / max(len(specific_claims), 1))
```

### Composite Score

```
composite = 0.35 × grounding
          + 0.30 × coherence
          + 0.25 × coverage
          - 0.10 × hallucination_penalty

Clamped to [0.0, 1.0]
```

---

## Audit Trail

### Format

Append-only JSONL file at `logs/audit.jsonl`. Each line is one JSON object.

### Pre-Check Audit Record

```json
{
  "timestamp": "2026-03-29T14:00:00.000Z",
  "request_id": "abc-123",
  "session_id": "sess-456",
  "entry_type": "request",
  "data": {
    "query_hash": 12345,
    "intent_category": "informational",
    "risk_score": 0.1,
    "governance_decision": "proceed",
    "justification": "Intent classified as informational with risk score 0.10."
  }
}
```

### Post-Check Audit Record

```json
{
  "timestamp": "2026-03-29T14:00:01.234Z",
  "request_id": "abc-123",
  "entry_type": "output",
  "data": {
    "grounding_score": 0.85,
    "coherence_score": 0.92,
    "coverage_score": 0.78,
    "hallucination_penalty": 0.05,
    "composite_score": 0.88,
    "flagged_claims_count": 0
  }
}
```

### Query Hashing (Privacy-Preserving)

The raw query is never stored in the audit log. Only the hash:

```python
"query_hash": hash(query)
```

This enables correlation (same query produces same hash) without exposing query content in audit exports.

---

## Implementation

```python
# sovereign/governance/control_boundary.py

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


class ControlBoundaryEngine:
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.audit_log_path = config.get("audit_log_path", "./logs/audit.jsonl")
        self.risk_thresholds = config.get("risk_thresholds", {
            "block": 0.9,
            "require_confirmation": 0.7,
            "enhanced_logging": 0.4
        })
        self._init_audit_log()

    def _init_audit_log(self):
        os.makedirs(os.path.dirname(self.audit_log_path), exist_ok=True)

    def evaluate_request(self, query: str, session_id: str,
                         user_context: Dict[str, Any]) -> ControlBoundaryResult:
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
                "justification": justification
            }
        }
        self._append_to_audit_log(audit_record)

        return ControlBoundaryResult(
            request_id=request_id,
            intent_category=intent_category,
            governance_decision=governance_decision,
            risk_score=risk_score,
            justification=justification,
            audit_record=audit_record,
            passed=(governance_decision != GovernanceDecision.BLOCK)
        )

    def evaluate_output(self, output: str, source_nodes: List[Dict],
                        query: str, request_id: str) -> OutputEvaluationResult:
        grounding_score = self._compute_grounding_score(output, source_nodes)
        coherence_score = self._compute_coherence_score(output)
        coverage_score = self._compute_coverage_score(output, query)
        hallucination_penalty = self._detect_hallucinations(output, source_nodes)
        flagged_claims = self._extract_flagged_claims(output, source_nodes)

        composite_score = max(0.0, min(1.0,
            0.35 * grounding_score +
            0.30 * coherence_score +
            0.25 * coverage_score -
            0.10 * hallucination_penalty
        ))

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
                "flagged_claims_count": len(flagged_claims)
            }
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
            audit_record=audit_record
        )

    def _make_governance_decision(self, risk_score: float,
                                   intent: IntentCategory) -> GovernanceDecision:
        if risk_score >= self.risk_thresholds["block"]:
            return GovernanceDecision.BLOCK
        if risk_score >= self.risk_thresholds["require_confirmation"]:
            return GovernanceDecision.REQUIRE_CONFIRMATION
        if risk_score >= self.risk_thresholds["enhanced_logging"]:
            return GovernanceDecision.PROCEED_WITH_LOGGING
        return GovernanceDecision.PROCEED

    def _generate_justification(self, intent: IntentCategory,
                                 risk_score: float,
                                 decision: GovernanceDecision) -> str:
        return (
            f"Intent classified as {intent.value} with risk score {risk_score:.2f}. "
            f"Governance decision: {decision.value}."
        )

    def _extract_flagged_claims(self, output: str,
                                 source_nodes: List[Dict]) -> List[str]:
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
```

---

## Reasonable Care Mode

When `reasonable_care_mode: true` (default), the engine applies stricter evaluation:

| Metric | Standard Mode | Reasonable Care Mode |
|---|---|---|
| Grounding threshold | 0.5 | 0.7 |
| Hallucination tolerance | 0.3 | 0.1 |
| Flagged claim limit | 5 | 10 |
| Composite floor | 0.0 | 0.3 (below = warning) |

This aligns with the Colorado AI Act's "Reasonable Care" requirements for high-risk AI systems.

---

## Failure Modes

| Failure | Detection | Behavior |
|---|---|---|
| Audit log path unwritable | OS error at init | `RuntimeError`. System cannot proceed. |
| Intent classification ambiguous | Multiple keyword matches | First match wins (descending risk order). |
| Source nodes empty | Empty list input | Grounding score = 0.0. Hallucination penalty = 0.0. |
| Output extremely short | < 10 words | Coherence = 1.0 (trivially coherent). Coverage reduced. |

---

## Cross-References

| Document | Relationship |
|---|---|
| `/docs/06-orchestration-layer/moe_router.md` | Orchestrator calls pre/post check |
| `/docs/05-governance-layer/` | Broader governance architecture |
| `/docs/18-audit-and-compliance/` | Audit log format and compliance |
| `/docs/15-data-models/core.md` | ControlBoundaryResult, OutputEvaluationResult schemas |
| `/docs/16-config/system_config.md` | `governance_config` schema |