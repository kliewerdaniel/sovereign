"""Local inference engine providing unified interface to Ollama and llama.cpp."""

import json
import logging
import subprocess
from typing import Any, Dict, Generator, List, Optional

import requests

logger = logging.getLogger(__name__)


class LocalInferenceEngine:
    """Unified local inference engine supporting Ollama HTTP API and llama.cpp subprocess.
    
    This engine provides a consistent interface for local model inference with
    no cloud fallback - all inference must happen locally.
    """

    REQUIRED_CONFIG_KEYS = [
        "execution_mode",
        "ollama_endpoint",
        "llama_cpp_binary",
        "model_registry",
        "default_model",
        "seed",
        "temperature",
    ]

    VALID_EXECUTION_MODES = ["ollama", "llama_cpp", "hybrid"]

    def __init__(self, config: Dict[str, Any]) -> None:
        """Initialize the local inference engine.
        
        Args:
            config: Configuration dictionary containing:
                - execution_mode: "ollama", "llama_cpp", or "hybrid"
                - ollama_endpoint: URL for Ollama API (e.g., "http://localhost:11434")
                - llama_cpp_binary: Path to llama.cpp binary
                - model_registry: Dict with model routing and paths
                - default_model: Default model name to use
                - seed: Random seed for generation
                - temperature: Default temperature for generation
                
        Raises:
            ValueError: If config is missing required keys or has invalid values
            RuntimeError: If local inference backends are unavailable
        """
        self._validate_config(config)
        
        self.execution_mode: str = config["execution_mode"]
        self.ollama_endpoint: str = config["ollama_endpoint"].rstrip("/")
        self.llama_cpp_binary: str = config["llama_cpp_binary"]
        self.model_registry: Dict[str, Any] = config["model_registry"]
        self.default_model: str = config["default_model"]
        self.seed: int = config["seed"]
        self.temperature: float = config["temperature"]
        
        # Extract routing map from model registry
        self.routing_map: Dict[str, str] = self.model_registry.get("routing", {})
        self.model_paths: Dict[str, str] = self.model_registry.get("paths", {})
        
        self._validate_local_availability()
        
        logger.info(
            f"LocalInferenceEngine initialized: mode={self.execution_mode}, "
            f"default_model={self.default_model}"
        )

    def _validate_config(self, config: Dict[str, Any]) -> None:
        """Validate configuration dictionary.
        
        Args:
            config: Configuration dictionary to validate
            
        Raises:
            ValueError: If config is missing required keys or has invalid values
        """
        missing_keys = [key for key in self.REQUIRED_CONFIG_KEYS if key not in config]
        if missing_keys:
            raise ValueError(f"Missing required config keys: {missing_keys}")
        
        if config["execution_mode"] not in self.VALID_EXECUTION_MODES:
            raise ValueError(
                f"Invalid execution_mode: {config['execution_mode']}. "
                f"Must be one of {self.VALID_EXECUTION_MODES}"
            )
        
        if not isinstance(config["model_registry"], dict):
            raise ValueError("model_registry must be a dictionary")
        
        if not isinstance(config["seed"], int):
            raise ValueError("seed must be an integer")
        
        if not isinstance(config["temperature"], (int, float)):
            raise ValueError("temperature must be a number")

    def _validate_local_availability(self) -> None:
        """Validate that required local inference backends are available.
        
        For ollama and hybrid modes, checks Ollama API reachability.
        For llama_cpp and hybrid modes, checks binary existence.
        
        Raises:
            RuntimeError: If required backends are unavailable
        """
        if self.execution_mode in ("ollama", "hybrid"):
            self._check_ollama_availability()
        
        if self.execution_mode in ("llama_cpp", "hybrid"):
            self._check_llama_cpp_availability()

    def _check_ollama_availability(self) -> None:
        """Check if Ollama API is reachable.
        
        Raises:
            RuntimeError: If Ollama API is not reachable
        """
        try:
            response = requests.get(f"{self.ollama_endpoint}/api/tags", timeout=5)
            response.raise_for_status()
            logger.info("Ollama API is available")
        except requests.RequestException as e:
            raise RuntimeError(
                f"Ollama API not reachable at {self.ollama_endpoint}: {e}. "
                "Local inference unavailable - no cloud fallback permitted."
            ) from e

    def _check_llama_cpp_availability(self) -> None:
        """Check if llama.cpp binary exists and is executable.
        
        Raises:
            RuntimeError: If llama.cpp binary is not available
        """
        import os
        import stat
        
        if not os.path.isfile(self.llama_cpp_binary):
            raise RuntimeError(
                f"llama.cpp binary not found at {self.llama_cpp_binary}. "
                "Local inference unavailable - no cloud fallback permitted."
            )
        
        if not os.access(self.llama_cpp_binary, os.X_OK):
            raise RuntimeError(
                f"llama.cpp binary at {self.llama_cpp_binary} is not executable. "
                "Local inference unavailable - no cloud fallback permitted."
            )
        
        logger.info(f"llama.cpp binary available at {self.llama_cpp_binary}")

    def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        seed: Optional[int] = None,
    ) -> str:
        """Generate a complete response from a prompt.
        
        Args:
            prompt: The user prompt to generate from
            system_prompt: Optional system prompt for context
            model: Model name to use (defaults to self.default_model)
            temperature: Sampling temperature (defaults to self.temperature)
            max_tokens: Maximum tokens to generate
            seed: Random seed (defaults to self.seed)
            
        Returns:
            Generated text response
            
        Raises:
            RuntimeError: If generation fails
        """
        model = model or self.default_model
        temperature = temperature if temperature is not None else self.temperature
        seed = seed if seed is not None else self.seed
        
        if self.execution_mode == "ollama":
            return self._generate_ollama(prompt, system_prompt, model, temperature, max_tokens, seed, stream=False)
        elif self.execution_mode == "llama_cpp":
            return self._generate_llama_cpp(prompt, system_prompt, model, temperature, max_tokens, seed)
        elif self.execution_mode == "hybrid":
            # Default to Ollama for hybrid mode, fallback to llama.cpp if model not in Ollama
            try:
                return self._generate_ollama(prompt, system_prompt, model, temperature, max_tokens, seed, stream=False)
            except RuntimeError as e:
                logger.warning(f"Ollama generation failed, trying llama.cpp: {e}")
                return self._generate_llama_cpp(prompt, system_prompt, model, temperature, max_tokens, seed)
        else:
            raise RuntimeError(f"Unknown execution mode: {self.execution_mode}")

    def generate_stream(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        seed: Optional[int] = None,
    ) -> Generator[str, None, None]:
        """Generate a streaming response from a prompt.
        
        Args:
            prompt: The user prompt to generate from
            system_prompt: Optional system prompt for context
            model: Model name to use (defaults to self.default_model)
            temperature: Sampling temperature (defaults to self.temperature)
            max_tokens: Maximum tokens to generate
            seed: Random seed (defaults to self.seed)
            
        Yields:
            Text chunks as they are generated
            
        Raises:
            RuntimeError: If streaming generation fails
        """
        model = model or self.default_model
        temperature = temperature if temperature is not None else self.temperature
        seed = seed if seed is not None else self.seed
        
        if self.execution_mode in ("ollama", "hybrid"):
            yield from self._generate_ollama(prompt, system_prompt, model, temperature, max_tokens, seed, stream=True)
        elif self.execution_mode == "llama_cpp":
            # llama.cpp doesn't support streaming in the same way, yield full response
            yield self._generate_llama_cpp(prompt, system_prompt, model, temperature, max_tokens, seed)
        else:
            raise RuntimeError(f"Unknown execution mode: {self.execution_mode}")

    def _generate_ollama(
        self,
        prompt: str,
        system_prompt: Optional[str],
        model: str,
        temperature: float,
        max_tokens: Optional[int],
        seed: int,
        stream: bool = False,
    ) -> Any:
        """Generate response using Ollama HTTP API.
        
        Args:
            prompt: The user prompt
            system_prompt: Optional system prompt
            model: Model name
            temperature: Sampling temperature
            max_tokens: Maximum tokens to generate
            seed: Random seed
            stream: Whether to stream the response
            
        Returns:
            If stream=False: Complete response text
            If stream=True: Generator yielding text chunks
            
        Raises:
            RuntimeError: If Ollama API request fails
        """
        url = f"{self.ollama_endpoint}/api/generate"
        
        payload: Dict[str, Any] = {
            "model": model,
            "prompt": prompt,
            "stream": stream,
            "options": {
                "temperature": temperature,
                "seed": seed,
            }
        }
        
        if system_prompt:
            payload["system"] = system_prompt
        
        if max_tokens:
            payload["options"]["num_predict"] = max_tokens
        
        try:
            if stream:
                return self._ollama_stream_request(url, payload)
            else:
                response = requests.post(url, json=payload, timeout=120)
                response.raise_for_status()
                result = response.json()
                return result.get("response", "")
        except requests.RequestException as e:
            raise RuntimeError(f"Ollama generation failed: {e}") from e

    def _ollama_stream_request(self, url: str, payload: Dict[str, Any]) -> Generator[str, None, None]:
        """Handle streaming request to Ollama API.
        
        Args:
            url: API endpoint URL
            payload: Request payload
            
        Yields:
            Text chunks as they arrive
            
        Raises:
            RuntimeError: If streaming request fails
        """
        try:
            response = requests.post(url, json=payload, stream=True, timeout=120)
            response.raise_for_status()
            
            for line in response.iter_lines():
                if line:
                    chunk = json.loads(line)
                    if "response" in chunk:
                        yield chunk["response"]
                    if chunk.get("done", False):
                        break
        except requests.RequestException as e:
            raise RuntimeError(f"Ollama streaming failed: {e}") from e

    def _generate_llama_cpp(
        self,
        prompt: str,
        system_prompt: Optional[str],
        model: str,
        temperature: float,
        max_tokens: Optional[int],
        seed: int,
    ) -> str:
        """Generate response using llama.cpp subprocess.
        
        Args:
            prompt: The user prompt
            system_prompt: Optional system prompt
            model: Model name (used to lookup path in model_paths)
            temperature: Sampling temperature
            max_tokens: Maximum tokens to generate
            seed: Random seed
            
        Returns:
            Generated text response
            
        Raises:
            RuntimeError: If llama.cpp execution fails
        """
        model_path = self.model_paths.get(model, model)
        
        cmd = [
            self.llama_cpp_binary,
            "-m", model_path,
            "-p", prompt,
            "--temp", str(temperature),
            "--seed", str(seed),
            "--no-display-prompt",
        ]
        
        if system_prompt:
            cmd.extend(["--system-prompt", system_prompt])
        
        if max_tokens:
            cmd.extend(["-n", str(max_tokens)])
        
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=300,
            )
            
            if result.returncode != 0:
                raise RuntimeError(
                    f"llama.cpp exited with code {result.returncode}: {result.stderr}"
                )
            
            return result.stdout.strip()
        except subprocess.TimeoutExpired as e:
            raise RuntimeError(f"llama.cpp generation timed out: {e}") from e
        except FileNotFoundError as e:
            raise RuntimeError(f"llama.cpp binary not found: {e}") from e

    def route_to_specialist(
        self,
        task_type: str,
        prompt: str,
        system_prompt: Optional[str] = None,
    ) -> str:
        """Route a task to a specialist model based on task type.
        
        Args:
            task_type: Type of task (e.g., "code", "research", "writing", "architecture", "governance")
            prompt: The user prompt
            system_prompt: Optional system prompt
            
        Returns:
            Generated response from the specialist model
            
        Raises:
            ValueError: If task_type has no routing configured
            RuntimeError: If generation fails
        """
        model = self.routing_map.get(task_type)
        
        if not model:
            available_types = list(self.routing_map.keys())
            raise ValueError(
                f"No specialist model configured for task_type '{task_type}'. "
                f"Available types: {available_types}"
            )
        
        logger.info(f"Routing task_type '{task_type}' to model '{model}'")
        return self.generate(prompt, system_prompt, model=model)

    def list_available_models(self) -> List[str]:
        """List all available models.
        
        Returns:
            List of available model names
            
        Raises:
            RuntimeError: If unable to retrieve model list
        """
        models = set()
        
        # Add default model
        models.add(self.default_model)
        
        # Add models from routing map
        models.update(self.routing_map.keys())
        
        # Add models from paths
        models.update(self.model_paths.keys())
        
        # If Ollama is available, get its model list
        if self.execution_mode in ("ollama", "hybrid"):
            try:
                response = requests.get(f"{self.ollama_endpoint}/api/tags", timeout=5)
                response.raise_for_status()
                data = response.json()
                for model_info in data.get("models", []):
                    models.add(model_info.get("name", ""))
            except requests.RequestException as e:
                logger.warning(f"Could not fetch Ollama models: {e}")
        
        # Remove empty strings and return sorted list
        return sorted([m for m in models if m])

    def get_model_info(self, model: Optional[str] = None) -> Dict[str, Any]:
        """Get information about a model.
        
        Args:
            model: Model name (defaults to self.default_model)
            
        Returns:
            Dictionary with model information
            
        Raises:
            RuntimeError: If model info retrieval fails
        """
        model = model or self.default_model
        
        info = {
            "name": model,
            "execution_mode": self.execution_mode,
            "is_default": model == self.default_model,
            "is_specialist": model in self.routing_map.values(),
        }
        
        # Check if model has a local path
        if model in self.model_paths:
            info["local_path"] = self.model_paths[model]
        
        # Get Ollama model info if available
        if self.execution_mode in ("ollama", "hybrid"):
            try:
                response = requests.post(
                    f"{self.ollama_endpoint}/api/show",
                    json={"name": model},
                    timeout=5,
                )
                if response.status_code == 200:
                    ollama_info = response.json()
                    info["ollama_details"] = {
                        "size": ollama_info.get("size"),
                        "digest": ollama_info.get("digest"),
                        "modified_at": ollama_info.get("modified_at"),
                    }
            except requests.RequestException:
                pass
        
        return info
