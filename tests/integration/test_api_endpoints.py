"""Integration tests for SOVEREIGN API endpoints."""

import pytest
from fastapi.testclient import TestClient
import tempfile
import os


@pytest.fixture
def client():
    # Set up temp audit log
    tmpdir = tempfile.mkdtemp()
    os.environ["SOVEREIGN_GOVERNANCE_CONFIG__AUDIT_LOG_PATH"] = os.path.join(tmpdir, "audit.jsonl")

    from sovereign.api.main import app
    return TestClient(app)


def test_health_endpoint(client):
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "sovereign"
    assert data["cloud_dependency"] is False
    assert data["telemetry"] is False


def test_query_missing_body(client):
    response = client.post("/query", json={})
    assert response.status_code == 422


def test_query_empty_query(client):
    response = client.post("/query", json={"query": ""})
    assert response.status_code == 422


def test_audit_log_empty(client):
    response = client.get("/audit/log")
    assert response.status_code == 200
    data = response.json()
    assert "entries" in data
    assert "total_count" in data


def test_personas_endpoint(client):
    response = client.get("/personas")
    assert response.status_code == 200
    data = response.json()
    assert "active" in data
    assert "cold_storage" in data