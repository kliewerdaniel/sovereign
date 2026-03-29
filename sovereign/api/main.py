"""FastAPI application: REST and WebSocket endpoints for SOVEREIGN."""

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from typing import Dict, Any, Optional, List
import uuid
import json

from sovereign.config.loader import load_config
from sovereign.orchestration.moe_orchestrator import MoEOrchestrator


config = load_config()

app = FastAPI(
    title="SOVEREIGN API",
    description="Self-owned local-first AI orchestration. No cloud. No telemetry.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.get("api_config", {}).get("cors_origins", ["http://localhost:3000"]),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

orchestrator = MoEOrchestrator(config)


@app.post("/query")
async def query(request: Dict[str, Any]) -> Dict[str, Any]:
    query_text = request.get("query", "")
    if not query_text:
        raise HTTPException(status_code=422, detail="Query is required")
    session_id = request.get("session_id", str(uuid.uuid4()))
    user_context = {"domain_hint": request.get("domain_hint")}
    try:
        result = orchestrator.execute(query_text, session_id, user_context)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.websocket("/query/stream")
async def query_stream(websocket: WebSocket):
    await websocket.accept()
    try:
        data = await websocket.receive_json()
        query_text = data.get("query", "")
        session_id = data.get("session_id", str(uuid.uuid4()))

        for token in orchestrator.inference_engine.generate_stream(query_text):
            await websocket.send_json({"token": token, "done": False})
        await websocket.send_json({"token": "", "done": True})
    except WebSocketDisconnect:
        pass
    except Exception as e:
        await websocket.send_json({"error": str(e), "done": True})
    finally:
        await websocket.close()


@app.post("/documents/ingest")
async def ingest_documents(request: Dict[str, Any]) -> Dict[str, Any]:
    documents = request.get("documents", [])
    try:
        doc_ids = orchestrator.vector_store.embed_and_store(documents)
        return {
            "ingested_count": len(doc_ids),
            "document_ids": doc_ids,
            "collection": request.get("collection", "default"),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/personas")
async def list_personas() -> Dict[str, Any]:
    active = {
        pid: {
            "name": p.name,
            "status": p.status,
            "expertise": p.expertise,
            "average_score": p.performance.average_score,
            "total_queries": p.performance.total_queries,
            "version": p.version,
        }
        for pid, p in orchestrator.persona_engine.active_personas.items()
    }
    cold = {
        pid: {"name": p.name, "status": p.status}
        for pid, p in orchestrator.persona_engine.cold_storage.items()
    }
    return {"active": active, "cold_storage": cold}


@app.post("/personas/{persona_id}/recall")
async def recall_persona(persona_id: str, request: Dict[str, Any]) -> Dict[str, Any]:
    query_context = request.get("query_context", "")
    recalled = orchestrator.persona_engine.recall_persona(persona_id, query_context)
    if recalled:
        return {"recalled": True, "persona_name": recalled.name, "persona_id": recalled.id}
    return {"recalled": False, "reason": "Context relevance below recall threshold"}


@app.get("/audit/log")
async def get_audit_log(limit: int = 50) -> Dict[str, Any]:
    entries = []
    try:
        audit_path = config.get("governance_config", {}).get("audit_log_path", "./logs/audit.jsonl")
        with open(audit_path) as f:
            for line in f:
                if line.strip():
                    entries.append(json.loads(line))
    except FileNotFoundError:
        entries = []
    return {"entries": entries[-limit:], "total_count": len(entries)}


@app.get("/health")
async def health() -> Dict[str, Any]:
    return {
        "status": "sovereign",
        "inference_mode": config.get("inference_config", {}).get("execution_mode", "ollama"),
        "cloud_dependency": False,
        "telemetry": False,
    }