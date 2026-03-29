"""SpecGen: deterministic code generation from structured specifications."""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any
import json
import hashlib


@dataclass
class ComponentSpec:
    name: str
    component_type: str
    language: str
    description: str
    inputs: List[Dict[str, str]]
    outputs: List[Dict[str, str]]
    dependencies: List[str]
    constraints: List[str]
    error_handling: List[str]
    test_scenarios: List[Dict]
    existing_patterns: List[str]

    @property
    def spec_hash(self) -> str:
        spec_string = json.dumps(
            {k: v for k, v in vars(self).items() if k != "spec_hash"},
            sort_keys=True,
        )
        return hashlib.sha256(spec_string.encode()).hexdigest()[:12]


@dataclass
class SpecGenResult:
    component_name: str
    component_type: str
    language: str
    spec_hash: str
    implementation: str
    tests: str
    dependencies: List[str]
    cache_hit: bool = False


class SpecGenerator:
    """Deterministic code generation from structured specifications."""

    def __init__(self, config: Dict[str, Any], vector_store, inference_engine):
        self.config = config
        self.vector_store = vector_store
        self.inference_engine = inference_engine
        self.generation_seed = config.get("generation_seed", 42)
        self.spec_cache: Dict[str, str] = {}

    def generate_component(self, spec: ComponentSpec) -> Dict[str, Any]:
        if spec.spec_hash in self.spec_cache:
            return {
                "code": self.spec_cache[spec.spec_hash],
                "spec_hash": spec.spec_hash,
                "cache_hit": True,
            }

        pattern_context = self._retrieve_existing_patterns(spec)
        generation_prompt = self._build_generation_prompt(spec, pattern_context)
        system_prompt = self._build_system_prompt(spec)

        generated_code = self.inference_engine.generate(
            generation_prompt,
            system_prompt=system_prompt,
            temperature=0.0,
            seed=self.generation_seed,
            max_tokens=3000,
        )

        test_code = self._generate_tests(spec, generated_code, pattern_context)

        result = {
            "component_name": spec.name,
            "component_type": spec.component_type,
            "language": spec.language,
            "spec_hash": spec.spec_hash,
            "implementation": generated_code,
            "tests": test_code,
            "dependencies": spec.dependencies,
            "cache_hit": False,
        }

        self.spec_cache[spec.spec_hash] = generated_code
        return result

    def _retrieve_existing_patterns(self, spec: ComponentSpec) -> str:
        search_query = f"{spec.component_type} {spec.language} {' '.join(spec.existing_patterns[:3])}"
        try:
            results = self.vector_store.query(search_query, n_results=5, where_filter={"doc_type": "code"})
            if not results:
                return "No existing patterns found in codebase."
            return "\n\n".join([
                f"# Pattern from {r['metadata'].get('source', 'unknown')}:\n{r['content']}"
                for r in results
            ])
        except Exception:
            return "No existing patterns found in codebase."

    def _build_generation_prompt(self, spec: ComponentSpec, pattern_context: str) -> str:
        return (
            f"Generate a production-ready {spec.language} {spec.component_type} named {spec.name}.\n\n"
            f"SPECIFICATION:\n- Description: {spec.description}\n"
            f"- Inputs: {json.dumps(spec.inputs, indent=2)}\n"
            f"- Outputs: {json.dumps(spec.outputs, indent=2)}\n"
            f"- Dependencies: {', '.join(spec.dependencies)}\n"
            f"- Constraints: {chr(10).join(f'  - {c}' for c in spec.constraints)}\n"
            f"- Error handling: {chr(10).join(f'  - {e}' for e in spec.error_handling)}\n\n"
            f"EXISTING CODEBASE PATTERNS TO FOLLOW:\n{pattern_context}\n\n"
            f"Generate ONLY the implementation code. No preamble. No explanation."
        )

    def _build_system_prompt(self, spec: ComponentSpec) -> str:
        instructions = {
            "python": "Use type hints, dataclasses, explicit error handling, and docstrings. Follow PEP 8.",
            "typescript": "Use strict TypeScript with explicit types. No `any`. Prefer interfaces.",
            "sql": "Use explicit column names, proper indexes, and transactional safety.",
        }
        return (
            f"You are a senior software engineer generating production {spec.language} code. "
            f"{instructions.get(spec.language, '')} "
            f"Output ONLY valid {spec.language} code. No explanations."
        )

    def _generate_tests(self, spec: ComponentSpec, implementation: str, pattern_context: str) -> str:
        test_prompt = (
            f"Generate comprehensive tests for this {spec.language} {spec.component_type}.\n\n"
            f"IMPLEMENTATION:\n{implementation}\n\n"
            f"TEST SCENARIOS:\n{json.dumps(spec.test_scenarios, indent=2)}\n\n"
            f"Generate complete test code. Output ONLY test code."
        )
        try:
            return self.inference_engine.generate(
                test_prompt,
                system_prompt=f"Generate complete {spec.language} tests. Output ONLY code.",
                temperature=0.0,
                seed=self.generation_seed,
                max_tokens=2000,
            )
        except Exception:
            return f"# Test generation failed for {spec.name}"