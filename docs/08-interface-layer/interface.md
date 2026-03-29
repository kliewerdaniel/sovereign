# SOVEREIGN: Interface Layer

## Purpose

The Interface Layer is the user-facing component of SOVEREIGN. It provides a conversational UI for querying the system, managing personas, visualizing the knowledge graph, reviewing audit logs, and using SpecGen. All interaction with SOVEREIGN occurs through this layer.

## Responsibility

- Render conversational chat interface with streaming responses
- Provide persona management dashboard (view, create, edit, prune, recall)
- Visualize knowledge graph (D3.js or Cytoscape.js)
- Display audit log with filtering and export
- Provide SpecGen UI for structured spec input and code output
- Manage session state and persona selection

## Scope Boundaries

The Interface Layer does NOT:
- Execute queries (delegates to API Layer)
- Store data locally (all data flows through API)
- Perform inference (API → Orchestrator → Inference Layer)
- Make governance decisions (Governance Layer responsibility)

---

## Technology

| Component | Technology |
|---|---|
| Framework | Next.js 16 (App Router) |
| UI Library | React 19 |
| Language | TypeScript (strict mode) |
| Styling | Tailwind CSS |
| Graph Visualization | Cytoscape.js or D3.js |
| State Management | React Server Components + Client Hooks |
| HTTP Client | fetch API |
| WebSocket | Native WebSocket API |

---

## Pages

### / (Main Chat)

The primary interface. Users enter queries, see streaming responses, and view evaluation metadata.

**Components:**
- `ChatInterface.tsx` — Query input + response display
- `EvaluationScore.tsx` — Grounding, coherence, coverage scores
- `ProvenancePanel.tsx` — Source documents, activated personas, flagged claims

### /personas

Persona management dashboard.

**Components:**
- `PersonaCard.tsx` — Individual persona display with traits, performance, version
- Create/edit persona form
- Prune/recall controls
- Lifecycle state indicators

### /knowledge

Knowledge graph visualization.

**Components:**
- `GraphViewer.tsx` — Interactive graph with node/edge inspection
- Node detail panel (on click)
- Edge detail panel (on click)
- Subgraph export

### /audit

Audit log viewer.

**Components:**
- `AuditLog.tsx` — Filterable, paginated audit entries
- Export to JSON/CSV
- Entry type filter
- Date range filter

### /specgen

SpecGen interface.

**Components:**
- `SpecForm.tsx` — Structured ComponentSpec input form
- Code output display (implementation + tests)
- Spec hash display
- Cache hit indicator

---

## API Integration

```typescript
interface SovereignAPI {
  query(req: QueryRequest): Promise<QueryResponse>;
  queryStream(req: QueryRequest): WebSocket;
  ingestDocuments(req: DocumentIngestRequest): Promise<IngestResponse>;
  listPersonas(): Promise<PersonasResponse>;
  recallPersona(id: string, context: string): Promise<RecallResponse>;
  getAuditLog(limit: number): Promise<AuditLogResponse>;
}
```

### Configuration

```yaml
frontend_config:
  api_base_url: "http://localhost:8000"
  websocket_url: "ws://localhost:8000/query/stream"
  graph_visualization: "cytoscape"
```

---

## Streaming Implementation

```typescript
function queryStream(req: QueryRequest): WebSocket {
  const ws = new WebSocket(frontend_config.websocket_url);
  
  ws.onopen = () => {
    ws.send(JSON.stringify(req));
  };
  
  ws.onmessage = (event) => {
    const data = JSON.parse(event.data);
    if (data.done) {
      ws.close();
    } else {
      appendToken(data.token);
    }
  };
  
  return ws;
}
```

---

## Failure Modes

| Failure | Behavior |
|---|---|
| API unreachable | Display connection error. Retry with exponential backoff. |
| WebSocket disconnect | Reconnect automatically. Show reconnecting indicator. |
| Streaming timeout | Display partial response. Offer retry. |
| Invalid response format | Display error. Log to console. |

---

## Cross-References

| Document | Relationship |
|---|---|
| `/docs/07-api-layer/` | All data flows through the API |
| `/docs/16-config/system_config.md` | `frontend_config` schema |
| `/docs/09-persona-system/persona_model.md` | Persona management UI |
| `/docs/10-knowledge-graph/design.md` | Graph visualization |
| `/docs/18-audit-and-compliance/` | Audit log viewer |
| `/docs/13-specgen/` | SpecGen UI |