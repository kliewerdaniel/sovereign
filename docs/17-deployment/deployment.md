# SOVEREIGN: Deployment Guide

## Purpose

This document provides the complete operational guide for deploying SOVEREIGN from zero to running system. It covers local development setup, Docker-based deployment, and production hardening.

## Responsibility

- Define system prerequisites and dependencies
- Provide step-by-step bootstrap instructions
- Document Docker Compose deployment
- Specify production hardening requirements
- Document operational procedures (backup, monitoring, scaling)

---

## Prerequisites

| Requirement | Version | Purpose |
|---|---|---|
| Python | ≥ 3.11 | Backend runtime |
| Node.js | ≥ 20.0 | Frontend build |
| Ollama | Latest | Local inference |
| Docker | ≥ 24.0 | Container orchestration |
| Docker Compose | ≥ 2.20 | Multi-service deployment |
| Neo4j (optional) | ≥ 5.0 | Persistent knowledge graph |
| Git | ≥ 2.40 | Source management |

### Hardware Recommendations

| Mode | CPU | RAM | GPU | Storage |
|---|---|---|---|---|
| Development | 4 cores | 16 GB | Optional | 20 GB |
| Production (7B models) | 8 cores | 32 GB | NVIDIA 8GB+ | 50 GB |
| Production (13B models) | 16 cores | 64 GB | NVIDIA 16GB+ | 100 GB |
| Air-gap | 8 cores | 32 GB | Optional | 50 GB |

---

## Bootstrap: Zero to Sovereign

### 1. Clone and Enter

```bash
git clone https://github.com/kliewerdaniel/sovereign.git
cd sovereign
```

### 2. Install Python Dependencies

```bash
pip install -r requirements.txt
# Or using pyproject.toml:
pip install -e ".[dev]"
```

### 3. Install NLP Model

```bash
python -m spacy download en_core_web_sm
```

### 4. Start Ollama and Pull Models

```bash
ollama serve &
ollama pull llama3.2           # Primary model
ollama pull nomic-embed-text   # Embedding model
ollama pull qwen2.5-coder:7b  # Code specialist (optional)
```

### 5. Start Neo4j (Optional)

```bash
docker run -d \
  --name sovereign-neo4j \
  -p 7474:7474 -p 7687:7687 \
  -e NEO4J_AUTH=neo4j/sovereign \
  neo4j:latest
```

Skip this step for pure in-memory graph (development mode).

### 6. Create Directory Structure

```bash
mkdir -p data/{personas/{experimental,active,stable,pruned,cold_storage},chromadb,graph_snapshots,documents}
mkdir -p logs/execution_traces
mkdir -p config/personas
```

### 7. Copy Default Personas

```bash
cp config/personas/*.json data/personas/experimental/
```

### 8. Validate Configuration

```bash
python -c "
import yaml
with open('config/sovereign.yaml') as f:
    config = yaml.safe_load(f)
print('Configuration loaded successfully')
print(f'Environment: {config[\"sovereign\"][\"environment\"]}')
print(f'Inference mode: {config[\"inference_config\"][\"execution_mode\"]}')
"
```

### 9. Start API Backend

```bash
uvicorn sovereign.api.main:app --reload --host 0.0.0.0 --port 8000
```

### 10. Start Frontend

```bash
cd frontend
npm install
npm run dev
```

### 11. Verify

```bash
curl http://localhost:8000/health
# Expected: {"status":"sovereign","inference_mode":"ollama","cloud_dependency":false,"telemetry":false}
```

Open `http://localhost:3000` in browser.

---

## Docker Compose Deployment

```bash
docker compose up -d
```

### Services

| Service | Port | Description |
|---|---|---|
| sovereign-api | 8000 | FastAPI backend |
| sovereign-frontend | 3000 | Next.js UI |
| ollama | 11434 | Local inference |
| neo4j | 7474, 7687 | Knowledge graph |

### Volumes

| Volume | Purpose |
|---|---|
| ollama-models | Model files (persistent) |
| neo4j-data | Graph database (persistent) |
| ./data | Application data (bind mount) |
| ./logs | Audit logs (bind mount) |
| ./config | Configuration (bind mount) |

---

## Configuration Hardening

### Before Production

1. **Change Neo4j password:**
   ```yaml
   graph_config:
     neo4j_password: "YOUR_STRONG_PASSWORD"
   ```

2. **Set environment to production:**
   ```yaml
   sovereign:
     environment: "production"
   ```

3. **Restrict CORS origins:**
   ```yaml
   api_config:
     cors_origins:
       - "https://your-domain.com"
   ```

4. **Bind API to localhost if behind reverse proxy:**
   ```yaml
   api_config:
     host: "127.0.0.1"
   ```

5. **Enable Reasonable Care mode:**
   ```yaml
   governance_config:
     reasonable_care_mode: true
   ```

---

## Operational Procedures

### Backup

```bash
# Backup vector store
tar -czf backup-chromadb-$(date +%Y%m%d).tar.gz data/chromadb/

# Backup Neo4j (if used)
docker exec sovereign-neo4j neo4j-admin database dump neo4j --to-path=/data/backup

# Backup personas
tar -czf backup-personas-$(date +%Y%m%d).tar.gz data/personas/

# Backup audit logs
cp logs/audit.jsonl logs/audit-$(date +%Y%m%d).jsonl
```

### Monitoring

```bash
# Check system health
curl http://localhost:8000/health

# Check Ollama status
curl http://localhost:11434/api/tags

# Check Neo4j status
curl http://localhost:7474

# View recent audit entries
tail -20 logs/audit.jsonl | jq .

# Monitor execution traces
ls -la logs/execution_traces/ | tail -10
```

### Log Rotation

```bash
# Rotate audit log (external responsibility)
# SOVEREIGN append-only — do NOT truncate while running
mv logs/audit.jsonl logs/audit-$(date +%Y%m%d).jsonl
touch logs/audit.jsonl
chmod 644 logs/audit.jsonl
```

---

## Scaling Considerations

### Single-Node (Default)

All services on one machine. Suitable for individual use and small teams.

### Multi-Node (Advanced)

- Separate Ollama on GPU-equipped machine
- Separate Neo4j on dedicated graph server
- API + Frontend on web server
- All connections over local network (no internet required)

### Model Scaling

| Models Loaded | RAM Required | Latency Impact |
|---|---|---|
| 1 (default) | ~8 GB | Baseline |
| 2 (code + general) | ~16 GB | Minimal |
| 3+ (hybrid mode) | ~24 GB+ | Model switching overhead |

---

## Failure Recovery

### Ollama Crash

```bash
# Restart Ollama
ollama serve &
# Verify
curl http://localhost:11434/api/tags
# API auto-reconnects on next request
```

### Neo4j Crash

```bash
# Restart container
docker restart sovereign-neo4j
# System falls back to in-memory during outage
# Reconnects automatically
```

### Corrupt ChromaDB

```bash
# Stop API
# Remove corrupt data
rm -rf data/chromadb/
mkdir -p data/chromadb/
# Restart API — empty store
# Re-ingest documents
```

### Disk Full

```bash
# Check disk usage
df -h
du -sh data/ logs/
# Prune old execution traces
find logs/execution_traces/ -mtime +30 -delete
# Prune old audit logs
find logs/ -name "audit-*.jsonl" -mtime +90 -delete
```

---

## Cross-References

| Document | Relationship |
|---|---|
| `/docs/16-config/system_config.md` | Configuration schema |
| `/docs/02-inference-layer/local_inference.md` | Ollama setup details |
| `/docs/03-memory-layer/overview.md` | Memory layer dependencies |
| `/docs/18-audit-and-compliance/` | Audit log management |