# SOVEREIGN: Audit and Compliance

## Purpose

SOVEREIGN's audit system provides complete traceability of every decision made by the system. Every request governance check, every output evaluation, every persona evolution, and every pruning operation is recorded in an append-only audit trail. This document defines the audit log format, compliance alignment, and operational procedures for audit management.

## Responsibility

- Define the append-only audit log format (JSONL)
- Document audit entry types and their schemas
- Specify compliance alignment (Colorado AI Act "Reasonable Care")
- Provide audit export and analysis procedures
- Define retention and rotation policies

---

## Audit Log Format

**Location:** `logs/audit.jsonl`

**Format:** JSONL (one JSON object per line)

**Property:** Append-only. Never truncated, overwritten, or modified while running.

### Common Fields

Every audit entry includes:

```json
{
  "timestamp": "ISO 8601 UTC",
  "entry_type": "request | output | persona_change | pruning | ingestion",
  "request_id": "UUID (nullable)",
  "session_id": "UUID (nullable)",
  "data": { ... }
}
```

---

## Entry Types

### 1. Request (Pre-Check)

Emitted when the Control Boundary Engine evaluates an incoming query.

```json
{
  "timestamp": "2026-03-29T14:00:00.000Z",
  "entry_type": "request",
  "request_id": "abc-123",
  "session_id": "sess-456",
  "data": {
    "query_hash": 12345,
    "intent_category": "informational",
    "risk_score": 0.1,
    "governance_decision": "proceed",
    "justification": "Intent classified as informational with risk score 0.10."
  }
}
```

**Privacy:** Raw query is never stored. Only `hash(query)` is recorded. This enables correlation without exposing content.

### 2. Output (Post-Check)

Emitted when the Control Boundary Engine evaluates a generated output.

```json
{
  "timestamp": "2026-03-29T14:00:01.234Z",
  "entry_type": "output",
  "request_id": "abc-123",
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

### 3. Persona Change (Evolution)

Emitted when persona trait weights are updated via bounded evolution.

```json
{
  "timestamp": "2026-03-29T14:00:02.000Z",
  "entry_type": "persona_change",
  "data": {
    "persona_id": "uuid-789",
    "persona_name": "Analytical",
    "version": 48,
    "changes": [
      {
        "trait": "analytical_rigor",
        "from": 0.87,
        "to": 0.88,
        "delta": 0.01,
        "feedback": 0.85
      }
    ]
  }
}
```

### 4. Pruning

Emitted when a persona or knowledge graph node is pruned.

```json
{
  "timestamp": "2026-03-29T14:00:03.000Z",
  "entry_type": "pruning",
  "data": {
    "component": "persona",
    "entity_id": "uuid-abc",
    "entity_name": "Underperformer",
    "reason": "average_score 0.25 below threshold 0.3",
    "performance": {
      "total_queries": 15,
      "average_score": 0.25
    }
  }
}
```

### 5. Ingestion

Emitted when documents are ingested into the memory layer.

```json
{
  "timestamp": "2026-03-29T14:00:04.000Z",
  "entry_type": "ingestion",
  "data": {
    "document_count": 5,
    "document_ids": ["uuid-1", "uuid-2", "uuid-3", "uuid-4", "uuid-5"],
    "collection": "default",
    "entities_extracted": 23,
    "graph_edges_created": 47
  }
}
```

---

## Compliance: Colorado AI Act "Reasonable Care"

SOVEREIGN's governance layer is designed to satisfy the Colorado AI Act's "Reasonable Care" requirements for high-risk AI systems.

### Requirements Mapped

| Colorado AI Act Requirement | SOVEREIGN Implementation |
|---|---|
| Risk identification and mitigation | Control Boundary Engine pre-check with intent classification and risk scoring |
| Human oversight | Governance decisions include `REQUIRE_CONFIRMATION` for high-risk requests |
| Transparency | Full execution trace with every response; audit trail with every decision |
| Accountability | Append-only audit log; every decision attributed to request_id |
| Bias monitoring | Output evaluation scores (grounding, coherence, coverage) per request |
| Incident response | Audit log enables post-incident analysis; flagged claims enable review |

### Reasonable Care Mode

When `governance_config.reasonable_care_mode: true`:

- Hallucination tolerance reduced from 0.3 to 0.1
- Grounding threshold increased from 0.5 to 0.7
- Flagged claim limit increased from 5 to 10
- Composite score floor of 0.3 (below = warning emitted)

---

## Audit Export

### JSON Export

```bash
# Export last 100 entries
python scripts/export_audit.py --limit 100 --format json

# Export by entry type
python scripts/export_audit.py --type request --format json

# Export by date range
python scripts/export_audit.py --from 2026-03-01 --to 2026-03-31 --format json
```

### CSV Export

```bash
python scripts/export_audit.py --limit 1000 --format csv > audit_export.csv
```

### API Endpoint

```bash
curl http://localhost:8000/audit/log?limit=50
```

---

## Retention Policy

| Entry Type | Retention | Rationale |
|---|---|---|
| request | 90 days | Sufficient for incident investigation |
| output | 90 days | Quality trend analysis |
| persona_change | Permanent | Trait evolution is part of system identity |
| pruning | Permanent | Pruning decisions are irreversible |
| ingestion | 30 days | Operational logging only |

### Rotation Script

```bash
#!/bin/bash
# scripts/rotate_audit.sh

DATE=$(date +%Y%m%d)
mv logs/audit.jsonl logs/audit-${DATE}.jsonl
touch logs/audit.jsonl
chmod 644 logs/audit.jsonl

# Compress old logs
gzip logs/audit-${DATE}.jsonl

# Delete logs older than retention period
find logs/ -name "audit-*.jsonl.gz" -mtime +90 -delete

echo "Audit log rotated: audit-${DATE}.jsonl.gz"
```

---

## Analysis Procedures

### Request Volume

```bash
cat logs/audit.jsonl | jq -r 'select(.entry_type == "request") | .timestamp' | wc -l
```

### Governance Decisions Distribution

```bash
cat logs/audit.jsonl | jq -r 'select(.entry_type == "request") | .data.governance_decision' | sort | uniq -c
```

### Average Composite Score

```bash
cat logs/audit.jsonl | jq -r 'select(.entry_type == "output") | .data.composite_score' | awk '{sum+=$1; n++} END {print sum/n}'
```

### Flagged Claims Count

```bash
cat logs/audit.jsonl | jq -r 'select(.entry_type == "output") | .data.flagged_claims_count' | awk '{sum+=$1; n++} END {print sum/n}'
```

### Persona Evolution Frequency

```bash
cat logs/audit.jsonl | jq -r 'select(.entry_type == "persona_change") | .data.persona_name' | sort | uniq -c
```

---

## Failure Modes

| Failure | Behavior |
|---|---|
| Audit log path unwritable | `RuntimeError` at startup. System cannot proceed. |
| Disk full during write | `RuntimeError`. In-memory operation continues. Audit lost for that entry. |
| Corrupt JSONL line | Skipped during read. Log warning. |
| Concurrent write conflicts | OS-level file locking. Append-only minimizes conflicts. |

---

## Cross-References

| Document | Relationship |
|---|---|
| `/docs/14-control-boundary/engine.md` | Control Boundary Engine emits audit entries |
| `/docs/09-persona-system/persona_model.md` | Persona evolution emits audit entries |
| `/docs/10-knowledge-graph/design.md` | Graph pruning emits audit entries |
| `/docs/17-deployment/` | Operational procedures for audit management |
| `/docs/15-data-models/core.md` | AuditEntry data model |