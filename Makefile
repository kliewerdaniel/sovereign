.PHONY: help install setup dev api frontend docker-up docker-down test lint format clean

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

install: ## Install Python dependencies
	pip install -e ".[dev]"
	python -m spacy download en_core_web_sm

setup: ## Create directory structure and copy default personas
	bash scripts/setup.sh

dev: ## Start API backend with hot reload
	uvicorn sovereign.api.main:app --reload --host 0.0.0.0 --port 8000

api: ## Start API backend (production)
	uvicorn sovereign.api.main:app --host 0.0.0.0 --port 8000

frontend: ## Start Next.js frontend
	cd frontend && npm install && npm run dev

docker-up: ## Start all services via Docker Compose
	docker compose up -d

docker-down: ## Stop all Docker services
	docker compose down

test: ## Run test suite
	pytest tests/ -v

lint: ## Run linters
	ruff check sovereign/
	mypy sovereign/

format: ## Format code
	black sovereign/ tests/
	ruff check --fix sovereign/

clean: ## Clean generated data
	rm -rf data/chromadb/*
	rm -rf logs/execution_traces/*
	find . -type d -name __pycache__ -exec rm -rf {} +

ingest: ## Ingest documents from data/documents/
	python scripts/ingest_documents.py --source ./data/documents/

health: ## Check system health
	curl -s http://localhost:8000/health | python -m json.tool