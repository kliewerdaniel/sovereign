# SOVEREIGN: SpecGen — Deterministic Code Generation

## Purpose

SpecGen produces production-ready code from structured technical specifications. Unlike vanilla LLM code generation (non-deterministic, pattern-inconsistent), SpecGen generates deterministic output: the same specification always produces the same code, grounded in the existing codebase's patterns.

## Responsibility

- Accept structured `ComponentSpec` as input
- Retrieve relevant code patterns from the codebase via vector search
- Generate implementation code with fixed seed and zero temperature
- Generate corresponding test code in a separate pass
- Cache generated output by spec hash for instant retrieval

## Scope Boundaries

SpecGen does NOT:
- Execute or test generated code (caller responsibility)
- Manage codebase state (caller responsibility)
- Interpret specifications (input is fully structured)
- Deploy code (deployment pipeline responsibility)

---

## Determinism Guarantee

SpecGen determinism requires four conditions:

1. **`temperature = 0.0`** — Greedy decoding. No sampling randomness.
2. **Fixed `generation_seed`** — Same seed across all generation calls.
3. **Identical `ComponentSpec`** — Same `spec_hash` = same input.
4. **Identical retrieval context** — Same codebase state = same pattern results.

If all four conditions are met, output is bit-for-bit identical across runs.

---

## Data Model

### ComponentSpec

```python
@dataclass
class ComponentSpec:
    name: str
    component_type: str           # service | model | api_endpoint | utility | test | config
    language: str                 # python | typescript | sql | yaml | bash
    description: str
    inputs: List[Dict[str, str]]  # [{name, type, description, required}]
    outputs: List[Dict[str, str]] # [{name, type, description}]
    dependencies: List[str]       # Other component names this depends on
    constraints: List[str]        # Explicit behavioral constraints
    error_handling: List[str]     # Error cases and handling strategies
    test_scenarios: List[Dict]    # [{name, given, when, then}]
    existing_patterns: List[str]  # Code patterns from codebase to follow

    @property
    def spec_hash(self) -> str:
        spec_string = json.dumps(
            {k: v for k, v in vars(self).items() if k != "spec_hash"},
            sort_keys=True
        )
        return hashlib.sha256(spec_string.encode()).hexdigest()[:12]
```

### SpecGenResult

```python
@dataclass
class SpecGenResult:
    component_name: str
    component_type: str
    language: str
    spec_hash: str                      # Deterministic hash of input spec
    implementation: str                 # Generated code
    tests: str                          # Generated test code
    dependencies: List[str]
    cache_hit: bool = False
```

---

## Generation Pipeline

```
ComponentSpec
    │
    ▼
1. Check spec_cache (same hash = instant return)
    │
    ▼ [cache miss]
2. Retrieve existing patterns via vector search
    │
    ▼
3. Build generation prompt (spec + patterns)
    │
    ▼
4. Build system prompt (language-specific instructions)
    │
    ▼
5. Call inference_engine.generate(temperature=0.0, seed=42)
    │
    ▼
6. Generate tests in separate pass
    │
    ▼
7. Cache result by spec_hash
    │
    ▼
SpecGenResult
```

### Step 1: Cache Check

```python
if spec.spec_hash in self.spec_cache:
    return {
        "code": self.spec_cache[spec.spec_hash],
        "spec_hash": spec.spec_hash,
        "cache_hit": True
    }
```

### Step 2: Pattern Retrieval

```python
def _retrieve_existing_patterns(self, spec: ComponentSpec) -> str:
    search_query = f"{spec.component_type} {spec.language} {' '.join(spec.existing_patterns[:3])}"
    results = self.vector_store.query(
        search_query,
        n_results=5,
        where_filter={"doc_type": "code"}
    )
    if not results:
        return "No existing patterns found in codebase."
    return "\n\n".join([
        f"# Pattern from {r['metadata'].get('source', 'unknown')}:\n{r['content']}"
        for r in results
    ])
```

### Step 3: Generation Prompt

```python
def _build_generation_prompt(self, spec: ComponentSpec, pattern_context: str) -> str:
    return f"""Generate a production-ready {spec.language} {spec.component_type} named {spec.name}.

SPECIFICATION:
- Description: {spec.description}
- Inputs: {json.dumps(spec.inputs, indent=2)}
- Outputs: {json.dumps(spec.outputs, indent=2)}
- Dependencies: {', '.join(spec.dependencies)}
- Constraints: {chr(10).join(f'  - {c}' for c in spec.constraints)}
- Error handling: {chr(10).join(f'  - {e}' for e in spec.error_handling)}

EXISTING CODEBASE PATTERNS TO FOLLOW:
{pattern_context}

Generate ONLY the implementation code. No preamble. No explanation. No markdown fences.
The code must be complete, typed, and production-ready."""
```

### Step 4: System Prompt

```python
def _build_system_prompt(self, spec: ComponentSpec) -> str:
    language_instructions = {
        "python": "Use type hints, dataclasses, explicit error handling, and docstrings. Follow PEP 8.",
        "typescript": "Use strict TypeScript with explicit types. No `any`. Prefer interfaces over types for objects.",
        "sql": "Use explicit column names, proper indexes, and transactional safety.",
    }
    return (
        f"You are a senior software engineer generating production {spec.language} code. "
        f"{language_instructions.get(spec.language, '')} "
        f"Output ONLY valid {spec.language} code. No explanations."
    )
```

### Step 5: Implementation Generation

```python
generated_code = self.inference_engine.generate(
    generation_prompt,
    system_prompt=system_prompt,
    temperature=0.0,
    seed=self.generation_seed,
    max_tokens=3000
)
```

### Step 6: Test Generation

```python
def _generate_tests(self, spec: ComponentSpec, implementation: str,
                     pattern_context: str) -> str:
    test_prompt = f"""Generate comprehensive tests for this {spec.language} {spec.component_type}.

IMPLEMENTATION:
{implementation}

TEST SCENARIOS:
{json.dumps(spec.test_scenarios, indent=2)}

Generate complete test code following the patterns in the codebase.
Cover success cases, edge cases, and each error handling scenario.
Output ONLY test code."""
    return self.inference_engine.generate(
        test_prompt,
        system_prompt=f"Generate complete {spec.language} tests. Output ONLY code.",
        temperature=0.0,
        seed=self.generation_seed,
        max_tokens=2000
    )
```

---

## Language-Specific Behavior

| Language | Type System | Style | Test Framework |
|---|---|---|---|
| Python | Type hints + dataclasses | PEP 8, docstrings | pytest |
| TypeScript | Strict, no `any` | ESLint, interfaces | Jest/Vitest |
| SQL | Explicit columns | Idempotent, transactional | — |
| YAML | Schema validation | — | — |
| Bash | ShellCheck compliant | — | — |

---

## Cache Management

The spec cache is an in-memory dictionary keyed by `spec_hash`. It is NOT persisted across restarts. This is intentional: the cache reflects the current codebase state. If the codebase changes, patterns change, and cached output may be stale.

To force regeneration, modify any field in the `ComponentSpec` (changes the hash).

---

## Failure Modes

| Failure | Behavior |
|---|---|
| Vector store unavailable | Generate without patterns. Reduced quality. |
| Inference fails | `RuntimeError` propagated to caller. |
| Empty spec fields | Generate with defaults. Log warning. |
| Language not supported | Fall back to Python system prompt. Log warning. |

---

## Cross-References

| Document | Relationship |
|---|---|
| `/docs/02-inference-layer/local_inference.md` | SpecGen uses inference with temperature=0.0 |
| `/docs/11-vector-store/design.md` | Pattern retrieval via vector search |
| `/docs/15-data-models/core.md` | ComponentSpec, SpecGenResult schemas |
| `/docs/16-config/system_config.md` | `specgen_config` schema |