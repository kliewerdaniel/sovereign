"""Tests for the persona engine module."""

import pytest
from sovereign.reasoning.persona_engine import PersonaEngine, Persona, PersonaTrait


@pytest.fixture
def persona():
    traits = {
        "analytical_rigor": PersonaTrait("analytical_rigor", 0.8, "Depth of analysis", 0.05),
        "creativity": PersonaTrait("creativity", 0.3, "Novel solutions", 0.05),
    }
    return Persona(
        id="test-persona",
        name="Test Persona",
        description="A test persona",
        traits=traits,
        expertise=["research", "analysis"],
        activation_cost=0.3,
        status="active",
    )


def test_system_prompt_generation(persona):
    prompt = persona.get_system_prompt()
    assert "Test Persona" in prompt
    assert "research" in prompt
    assert "analysis" in prompt


def test_system_prompt_with_context(persona):
    prompt = persona.get_system_prompt(context="Test context")
    assert "Test context" in prompt


def test_bounded_update(persona):
    initial_weight = persona.traits["analytical_rigor"].weight
    feedback = {"analytical_rigor": 0.8, "creativity": 0.5}
    persona.apply_bounded_update(feedback)
    # Weight should increase but not exceed 1.0
    assert persona.traits["analytical_rigor"].weight >= initial_weight
    assert persona.traits["analytical_rigor"].weight <= 1.0


def test_bounded_update_convergence(persona):
    # Set weight very high
    persona.traits["analytical_rigor"].weight = 0.95
    feedback = {"analytical_rigor": 1.0, "creativity": 1.0}
    persona.apply_bounded_update(feedback)
    # Should converge toward 1.0 but (1-w) factor limits change
    assert persona.traits["analytical_rigor"].weight > 0.95
    assert persona.traits["analytical_rigor"].weight <= 1.0


def test_version_increments(persona):
    initial_version = persona.version
    persona.apply_bounded_update({"analytical_rigor": 0.5, "creativity": 0.5})
    assert persona.version == initial_version + 1


def test_evolution_log(persona):
    persona.apply_bounded_update({"analytical_rigor": 0.7, "creativity": 0.3})
    assert len(persona.evolution_log) == 1
    entry = persona.evolution_log[0]
    assert "changes" in entry
    assert len(entry["changes"]) == 2


def test_average_score():
    from sovereign.reasoning.persona_engine import PersonaPerformance
    perf = PersonaPerformance(total_queries=10, total_score=8.0)
    assert perf.average_score == 0.8


def test_average_score_empty():
    from sovereign.reasoning.persona_engine import PersonaPerformance
    perf = PersonaPerformance()
    assert perf.average_score == 0.0