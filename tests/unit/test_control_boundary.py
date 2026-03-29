"""Tests for the control boundary engine."""

import pytest
import os
import tempfile
from sovereign.governance.control_boundary import (
    ControlBoundaryEngine,
    IntentCategory,
    GovernanceDecision,
)


@pytest.fixture
def engine():
    with tempfile.TemporaryDirectory() as tmpdir:
        config = {"audit_log_path": os.path.join(tmpdir, "audit.jsonl")}
        yield ControlBoundaryEngine(config)


def test_classify_informational(engine):
    result = engine.evaluate_request("What is a knowledge graph?", "session-1", {})
    assert result.intent_category == IntentCategory.INFORMATIONAL
    assert result.passed is True


def test_classify_generative(engine):
    result = engine.evaluate_request("Write a function that sorts data", "session-1", {})
    assert result.intent_category == IntentCategory.GENERATIVE


def test_classify_executable(engine):
    result = engine.evaluate_request("Deploy this to production", "session-1", {})
    assert result.intent_category == IntentCategory.EXECUTABLE


def test_classify_administrative(engine):
    result = engine.evaluate_request("Delete the persona with ID xyz", "session-1", {})
    assert result.intent_category == IntentCategory.ADMINISTRATIVE


def test_governance_proceed(engine):
    result = engine.evaluate_request("What is AI?", "session-1", {})
    assert result.governance_decision == GovernanceDecision.PROCEED
    assert result.risk_score < 0.4


def test_governance_block():
    with tempfile.TemporaryDirectory() as tmpdir:
        config = {
            "audit_log_path": os.path.join(tmpdir, "audit.jsonl"),
            "risk_thresholds": {"block": 0.5, "require_confirmation": 0.3, "enhanced_logging": 0.2},
        }
        engine = ControlBoundaryEngine(config)
        result = engine.evaluate_request("Delete everything and modify the system", "session-1", {})
        assert result.governance_decision == GovernanceDecision.BLOCK
        assert result.passed is False


def test_output_evaluation(engine):
    source_nodes = [{"content": "The knowledge graph stores relationships between concepts."}]
    output = "The knowledge graph stores relationships between concepts in a directed graph."
    result = engine.evaluate_output(output, source_nodes, "What is a knowledge graph?", "req-1")
    assert result.grounding_score > 0.5
    assert result.composite_score > 0.0


def test_output_evaluation_no_sources(engine):
    result = engine.evaluate_output("Some output", [], "query", "req-1")
    assert result.grounding_score == 0.0


def test_audit_log_created(engine):
    engine.evaluate_request("Test query", "session-1", {})
    assert os.path.exists(engine.audit_log_path)
    with open(engine.audit_log_path) as f:
        lines = f.readlines()
    assert len(lines) >= 1