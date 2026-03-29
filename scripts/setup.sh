#!/bin/bash
# SOVEREIGN setup script

set -e

echo "Setting up SOVEREIGN..."

# Create directory structure
mkdir -p data/personas/{experimental,active,stable,pruned,cold_storage}
mkdir -p data/chromadb
mkdir -p data/graph_snapshots
mkdir -p data/documents
mkdir -p logs/execution_traces

# Copy default personas to experimental
if [ -d "config/personas" ]; then
    cp config/personas/*.json data/personas/experimental/ 2>/dev/null || true
    echo "Default personas copied to data/personas/experimental/"
fi

# Initialize audit log
touch logs/audit.jsonl
chmod 644 logs/audit.jsonl

echo "Directory structure created:"
echo "  data/personas/{experimental,active,stable,pruned,cold_storage}"
echo "  data/chromadb"
echo "  data/graph_snapshots"
echo "  data/documents"
echo "  logs/execution_traces"
echo ""
echo "Setup complete. Next steps:"
echo "  1. make install    # Install Python dependencies"
echo "  2. ollama serve &  # Start Ollama"
echo "  3. ollama pull llama3.2"
echo "  4. ollama pull nomic-embed-text"
echo "  5. make dev        # Start API backend"
echo "  6. make frontend   # Start frontend (in another terminal)"