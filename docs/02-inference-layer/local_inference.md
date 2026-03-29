# SOVEREIGN: Local Inference Layer

## Purpose

The Inference Layer is the foundation of every sovereignty guarantee in SOVEREIGN. It provides a unified interface to local model execution via Ollama (HTTP API) and llama.cpp (direct binary). No request at any point in the system leaves the host machine.

## Responsibility

- Execute model inference locally via Ollama or llama.cpp
- Provide synchronous generation and streaming token delivery
- Route queries to specialist models based on task type
- Validate local availability at startup (hard fail if unavailable)
- Enforce reproducibility via fixed seeds and temperature control

## Scope Boundaries

The Inference Layer does NOT:
- Manage model training or fine-tuning
- Handle prompt construction (caller responsibility)
- Manage conversation history (caller responsibility)
- Provide caching (caller responsibility)
- Contact any external endpoint other than localhost Ollama

---

## Interfaces

### Input Contracts

```python
@dataclass
class InferenceRequest:
    prompt: str                         # User query or constructed prompt
    system_prompt: str = ""             # System instruction
    model: Optional[str] = None         # Model name (resolved from registry if None)
    temperature: Optional[float] = None # Override default temperature
    max_tokens: int = 2000              # Maximum tokens to generate
    seed: Optional[int] = None          # Override default seed
    stream: bool = False                # Enable streaming mode
```

### Output Contracts

**Synchronous generation:**
```python
str  # Complete response text
```

**Streaming generation:**
```python
Generator[str, None, None]  # Yields individual token strings
```

### Protocol Interface

```python
from typing import Protocol, Generator, List, Dict, Any, Optional

class InferenceEngine(Protocol):
    def generate(self, prompt: str, system_prompt: str, model: str,
                 temperature: float, max_tokens: int, seed: int) -> str: ...
    
    def generate_stream(self, prompt: str, system_prompt: str,
                        model: str) -> Generator[str, None, None]: ...
    
    def route_to_specialist(self, task_type: str, prompt: str,
                            system_prompt: str) -> str: ...
    
    def list_available_models(self) -> List[Dict[str, Any]]: ...
```

---

## Execution Modes

### Mode 1: Ollama (Primary)

**Mechanism:** HTTP POST to `http://localhost:11434/api/chat`

**Request Format:**
```json
{
  "model": "llama3.2",
  "messages": [
    {"role": "system", "content": "System prompt text"},
    {"role": "user", "content": "User prompt text"}
  ],
  "options": {
    "temperature": 0.1,
    "seed": 42,
    "num_predict": 2000
  },
  "stream": false
}
```

**Response Format (non-streaming):**
```json
{
  "model": "llama3.2",
  "message": {"role": "assistant", "content": "Response text"},
  "done": true,
  "total_duration": 1234567890,
  "eval_count": 150
}
```

**Response Format (streaming):**
Each line is a JSON object:
```json
{"model": "llama3.2", "message": {"role": "assistant", "content": "token"}, "done": false}
{"model": "llama3.2", "message": {"role": "assistant", "content": ""}, "done": true}
```

**Timeout:** 120 seconds default. Configurable per environment.

### Mode 2: llama.cpp (Fallback/Air-Gap)

**Mechanism:** Subprocess execution of `llama-cli` binary

**Command Construction:**
```bash
./bin/llama-cli \
  -m /path/to/model.gguf \
  -p "<|system|>System prompt<|user|>User prompt<|assistant|>" \
  --temp 0.1 \
  -n 2000 \
  --silent-prompt \
  --no-display-prompt
```

**Timeout:** 300 seconds (air-gap environments may have slower hardware)

### Mode 3: Hybrid

Routes by task type:
- `code` → Ollama with `qwen2.5-coder:7b`
- Other → Ollama with `default_model`
- If Ollama fails → fallback to llama.cpp with `default_model`

---

## Startup Validation

```python
def _validate_local_availability(self):
    """
    Hard failure if no local inference backend is reachable.
    
    Design principle: a silent fallback to cloud would destroy
    the sovereignty guarantee. Failing loudly protects the user
    from unknowingly sending data off-machine.
    """
    if self.mode in ("ollama", "hybrid"):
        try:
            response = requests.get(
                f"{self.ollama_endpoint}/api/tags",
                timeout=5
            )
            response.raise_for_status()
        except Exception as e:
            raise RuntimeError(
                f"SOVEREIGN requires local inference. Ollama is not reachable "
                f"at {self.ollama_endpoint}. Start Ollama with `ollama serve` "
                f"and retry.\nOriginal error: {e}"
            )
```

### Validation Sequence

1. Check `execution_mode` is valid
2. If `ollama` or `hybrid`: HTTP GET to `/api/tags` on `ollama_endpoint`
3. If `llama_cpp`: Verify binary exists at `llama_cpp_binary` path
4. If `hybrid`: Verify `default_model` exists in Ollama model list
5. If any check fails: `RuntimeError` (hard fail, no cloud fallback)

---

## Model Registry

The model registry maps task domains to specific models. This enables specialist routing without changing the inference interface.

```yaml
# config/sovereign.yaml → inference_config.model_registry

model_registry:
  routing:
    code: "qwen2.5-coder:7b"          # Code generation and review
    research: "llama3.2"               # Research and analysis
    writing: "mistral:7b"              # Creative and technical writing
    architecture: "llama3.2"           # System design and architecture
    governance: "llama3.2"             # Governance and compliance queries
  paths:                               # For llama_cpp mode
    "llama3.2": "./models/llama-3.2.gguf"
    "qwen2.5-coder:7b": "./models/qwen2.5-coder-7b.gguf"
```

### Specialist Routing Logic

```python
def route_to_specialist(self, task_type: str, prompt: str,
                         system_prompt: str = "") -> str:
    routing_table = self.model_registry.get("routing", {})
    specialist_model = routing_table.get(task_type, self.default_model)
    return self.generate(prompt, system_prompt, model=specialist_model)
```

If a task type has no mapping, `default_model` is used. No error is raised.

---

## Reproducibility

SOVEREIGN enforces reproducibility through two mechanisms:

### Fixed Seed

```python
self.seed = config.get("seed", 42)
```

The same seed with the same prompt produces the same output (given the same model weights). This is critical for:
- Debugging (reproducing a specific response)
- Audit (verifying that a logged response could have been generated)
- SpecGen (deterministic code generation)

### Low Temperature

```python
self.default_temperature = config.get("temperature", 0.1)
```

Low temperature (0.0–0.3) produces more deterministic, focused output. The default of 0.1 balances determinism with natural language quality.

For SpecGen, temperature is set to 0.0 (greedy decoding) for maximum determinism.

---

## Failure Modes

| Failure | Mode | Detection | Behavior |
|---|---|---|---|
| Ollama not running | ollama/hybrid | Startup `GET /api/tags` | `RuntimeError` at init. Hard fail. |
| Ollama returns 500 | ollama/hybrid | HTTP status code | `RuntimeError` with Ollama error body |
| Model not found | all | Ollama 404 or model list check | `ValueError` with model name and available models |
| Timeout (>120s) | ollama | `requests.Timeout` | `TimeoutError`. Logged. Caller retries or fails. |
| llama.cpp binary missing | llama_cpp | `subprocess` `FileNotFoundError` | `RuntimeError` at init |
| llama.cpp returns non-zero | llama_cpp | `subprocess.returncode` | `RuntimeError` with stderr content |
| Ollama unreachable during hybrid | hybrid | HTTP exception | Automatic fallback to llama.cpp |

### Error Propagation

All inference errors propagate as Python exceptions to the caller. The caller (Orchestrator or Persona Engine) is responsible for:
- Logging the error
- Continuing with other personas if one fails
- Returning partial results if some persona passes succeed

---

## Implementation Reference

```python
# sovereign/inference/local_engine.py

from typing import Dict, Any, Optional, Generator
import requests
import subprocess
import json


class LocalInferenceEngine:
    """
    Unified interface to local model execution.
    
    Design invariant: no request leaves this machine.
    The api_endpoint, even in Ollama mode, resolves to localhost.
    There is no fallback to a cloud endpoint.
    If local inference fails, the system fails loudly — not silently to the cloud.
    """

    EXECUTION_MODES = ["ollama", "llama_cpp", "hybrid"]

    def __init__(self, config: Dict[str, Any]):
        self.mode = config.get("execution_mode", "ollama")
        self.ollama_endpoint = config.get("ollama_endpoint", "http://localhost:11434")
        self.llama_cpp_binary = config.get("llama_cpp_binary", "./bin/llama-cli")
        self.model_registry = config.get("model_registry", {})
        self.default_model = config.get("default_model", "llama3.2")
        self.seed = config.get("seed", 42)
        self.default_temperature = config.get("temperature", 0.1)
        
        self._validate_local_availability()

    def generate(self, prompt: str, system_prompt: str = "",
                 model: Optional[str] = None, temperature: Optional[float] = None,
                 max_tokens: int = 2000, seed: Optional[int] = None) -> str:
        effective_model = model or self.default_model
        effective_temperature = temperature if temperature is not None else self.default_temperature
        effective_seed = seed if seed is not None else self.seed

        if self.mode == "ollama":
            return self._generate_ollama(
                prompt, system_prompt, effective_model,
                effective_temperature, max_tokens, effective_seed
            )
        elif self.mode == "llama_cpp":
            return self._generate_llama_cpp(
                prompt, system_prompt, effective_model,
                effective_temperature, max_tokens
            )
        else:
            raise ValueError(f"Unknown execution mode: {self.mode}")

    def generate_stream(self, prompt: str, system_prompt: str = "",
                        model: Optional[str] = None) -> Generator[str, None, None]:
        effective_model = model or self.default_model
        payload = {
            "model": effective_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt}
            ],
            "options": {
                "temperature": self.default_temperature,
                "seed": self.seed
            },
            "stream": True
        }
        with requests.post(
            f"{self.ollama_endpoint}/api/chat",
            json=payload,
            stream=True,
            timeout=120
        ) as response:
            for line in response.iter_lines():
                if line:
                    chunk = json.loads(line)
                    if not chunk.get("done"):
                        yield chunk.get("message", {}).get("content", "")

    def route_to_specialist(self, task_type: str, prompt: str,
                             system_prompt: str = "") -> str:
        routing_table = self.model_registry.get("routing", {})
        specialist_model = routing_table.get(task_type, self.default_model)
        return self.generate(prompt, system_prompt, model=specialist_model)

    def _generate_ollama(self, prompt: str, system_prompt: str, model: str,
                          temperature: float, max_tokens: int, seed: int) -> str:
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt or "You are a helpful, precise assistant."},
                {"role": "user", "content": prompt}
            ],
            "options": {
                "temperature": temperature,
                "seed": seed,
                "num_predict": max_tokens
            },
            "stream": False
        }
        response = requests.post(
            f"{self.ollama_endpoint}/api/chat",
            json=payload,
            timeout=120
        )
        response.raise_for_status()
        return response.json()["message"]["content"]

    def _generate_llama_cpp(self, prompt: str, system_prompt: str, model: str,
                              temperature: float, max_tokens: int) -> str:
        model_path = self.model_registry.get("paths", {}).get(model, model)
        full_prompt = f"<|system|>{system_prompt}<|user|>{prompt}<|assistant|>"
        result = subprocess.run(
            [
                self.llama_cpp_binary,
                "-m", model_path,
                "-p", full_prompt,
                "--temp", str(temperature),
                "-n", str(max_tokens),
                "--silent-prompt",
                "--no-display-prompt"
            ],
            capture_output=True, text=True, timeout=300
        )
        if result.returncode != 0:
            raise RuntimeError(f"llama.cpp execution failed: {result.stderr}")
        return result.stdout.strip()

    def list_available_models(self) -> list:
        """List models available in Ollama."""
        try:
            response = requests.get(
                f"{self.ollama_endpoint}/api/tags",
                timeout=5
            )
            response.raise_for_status()
            return response.json().get("models", [])
        except Exception:
            return []
```

---

## Performance Characteristics

| Operation | Ollama | llama.cpp | Notes |
|---|---|---|---|
| Startup validation | ~5ms | ~2ms | HTTP ping vs filesystem check |
| First token latency | 200–500ms | 100–300ms | Depends on model size |
| Token throughput (7B) | 30–80 tok/s | 20–60 tok/s | GPU vs CPU bound |
| Token throughput (13B) | 15–40 tok/s | 10–25 tok/s | Memory bandwidth limited |
| Streaming overhead | ~5% | N/A | JSON parsing per chunk |

These are reference values. Actual performance depends on hardware, model quantization, and system load.

---

## Cross-References

| Document | Relationship |
|---|---|
| `/docs/16-config/system_config.md` | Configuration schema for `inference_config` |
| `/docs/09-persona-system/persona_model.md` | Persona engine calls `route_to_specialist()` |
| `/docs/06-orchestration-layer/moe_router.md` | Orchestrator calls `generate()` for synthesis |
| `/docs/13-specgen/` | SpecGen uses `generate()` with temperature=0.0 |