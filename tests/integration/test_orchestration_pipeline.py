"""Integration tests for the MoE orchestration pipeline."""

import pytest
import tempfile
import os
from sovereign.governance.control_boundary import ControlBoundaryEngine, GovernanceDecision


def test_governance_blocks_administrative():
    """Test that high-risk queries are blocked."""
    with tempfile.TemporaryDirectory() as tmpdir:
        config = {
            "audit_log_path": os.path.join(tmpdir, "audit.jsonl"),
            "risk_thresholds": {"block": 0.5, "require_confirmation": 0.3, "enhanced_logging": 0.2},
        }
        engine = ControlBoundaryEngine(config)
        result = engine.evaluate_request("Delete the system configuration", "session-1", {})
        assert result.governance_decision == GovernanceDecision.BLOCK
        assert result.passed is False


def test_governance_proceeds_informational():
    """Test that low-risk queries proceed."""
    with tempfile.TemporaryDirectory() as tmpdir:
        config = {"audit_log_path": os.path.join(tmpdir, "audit.jsonl")}
        engine = ControlBoundaryEngine(config)
        result = engine.evaluate_request("What is a knowledge graph?", "session-1", {})
        assert result.governance_decision == GovernanceDecision.PROCEED
        assert result.passed is True


def test_output_evaluation_grounding():
    """Test that outputs grounded in sources score well."""
    with tempfile.TemporaryDirectory() as tmpdir:
        config = {"audit_log_path": os.path.join(tmpdir, "audit.jsonl")}
        engine = ControlBoundaryEngine(config)
        source = [{"content": "Knowledge graphs store relationships between entities."}]
        output = "Knowledge graphs store relationships between entities in a directed structure."
        result = engine.evaluate_output(output, source, "What are knowledge graphs?", "req-1")
        assert result.grounding_score > 0.3
        assert result.composite_score > 0.0