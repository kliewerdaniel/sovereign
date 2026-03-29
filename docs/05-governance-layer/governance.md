# SOVEREIGN: Governance Layer

## Purpose

The Governance Layer provides the accountability framework for SOVEREIGN. It ensures that no execution occurs without evaluation, no output is delivered without scoring, and every decision is recorded in an immutable audit trail. This is not a security layer — it is an accountability layer.

## Responsibility

- Evaluate intent before execution (pre-check)
- Score outputs after generation (post-check)
- Maintain append-only audit trail
- Enforce risk thresholds from configuration
- Detect hallucinations and ungrounded claims
- Align with Colorado AI Act "Reasonable Care" requirements

## Scope Boundaries

The Governance Layer does NOT:
- Execute inference (Inference Layer responsibility)
- Route queries (Orchestrator responsibility)
- Store or retrieve documents (Memory Layer responsibility)
- Manage personas (Persona Engine responsibility)

---

## Architecture

```
┌─────────────────────────────────────────────────────┐
│               GOVERNANCE LAYER                       │
│                                                     │
│  ┌──────────────────┐   ┌────────────────────────┐  │
│  │ CONTROL BOUNDARY │   │ AUDIT TRAIL             │  │
│  │ ENGINE           │   │                         │  │
│  │                  │   │  • Append-only JSONL    │  │
│  │  • Pre-check     │   │  • Request entries      │  │
│  │  • Post-check    │──▶│  • Output entries       │  │
│  │  • Risk scoring  │   │  • Persona changes      │  │
│  │  • Hallucination │   │  • Pruning events       │  │
│  │    detection     │   │  • Ingestion events     │  │
│  └──────────────────┘   └────────────────────────┘  │
│                                                     │
└─────────────────────────────────────────────────────┘
```

---

## Two-Phase Governance

### Phase 1: Pre-Check (Before Execution)

Every request passes through the Control Boundary Engine before any reasoning occurs.

```
Query → Intent Classification → Risk Scoring → Governance Decision
                                                              │
                                                              ▼
                                    PROCEED | LOGGING | CONFIRMATION | BLOCK
```

If the decision is `BLOCK`, execution stops. Phases 2–8 of the orchestration pipeline are skipped.

### Phase 2: Post-Check (After Delivery)

Every output is scored before being returned to the user.

```
Output → Grounding Score → Coherence Score → Coverage Score → Hallucination Detection
                                                                          │
                                                                          ▼
                                                              OutputEvaluationResult
```

Both phases emit audit entries to the append-only log.

---

## Governance Decisions

| Decision | Risk Score Range | Behavior |
|---|---|---|
| `PROCEED` | < 0.4 | Execute normally. Standard audit logging. |
| `PROCEED_WITH_LOGGING` | 0.4 – 0.7 | Execute with enhanced audit logging. |
| `REQUIRE_CONFIRMATION` | 0.7 – 0.9 | Return to user for explicit approval. |
| `BLOCK` | ≥ 0.9 | Reject request. No execution. |

---

## Output Evaluation Metrics

| Metric | Weight | Description |
|---|---|---|
| Grounding | 0.35 | How well anchored to source documents |
| Coherence | 0.30 | Internal logical consistency |
| Coverage | 0.25 | Query completeness |
| Hallucination | -0.10 | Detected confabulation (penalty) |

Composite score clamped to [0.0, 1.0].

---

## Interfaces

```python
class ControlBoundary(Protocol):
    def evaluate_request(self, query: str, session_id: str,
                         user_context: Dict[str, Any]) -> ControlBoundaryResult: ...
    
    def evaluate_output(self, output: str, source_nodes: List[Dict],
                        query: str, request_id: str) -> OutputEvaluationResult: ...
```

---

## Dependencies

| Dependency | Purpose |
|---|---|
| Filesystem | Audit log persistence (`logs/audit.jsonl`) |
| Configuration | Risk thresholds from `governance_config` |

---

## Failure Modes

| Failure | Behavior |
|---|---|
| Audit log path unwritable | `RuntimeError`. System cannot proceed. |
| Intent classification ambiguous | Defaults to higher-risk category. |
| Source nodes empty | Grounding score = 0.0. |

---

## Cross-References

| Document | Relationship |
|---|---|
| `/docs/14-control-boundary/engine.md` | Full Control Boundary Engine specification |
| `/docs/18-audit-and-compliance/` | Audit log format and compliance |
| `/docs/06-orchestration-layer/moe_router.md` | Orchestrator consumes governance results |
| `/docs/15-data-models/core.md` | ControlBoundaryResult, OutputEvaluationResult schemas |
| `/docs/16-config/system_config.md` | `governance_config` schema |