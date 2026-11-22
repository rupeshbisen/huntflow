import httpx
from typing import Optional, Dict, Any
from backend.app.core.config import settings

class UniversalLLMGateway:
    """
    Universal AI Gateway abstracting any LLM provider:
    - Google Gemini (Flash, Pro)
    - OpenAI (GPT-4o, GPT-4o-mini, o1)
    - Anthropic Claude (3.5 Sonnet, 3.5 Haiku)
    - Custom / Private / Self-Hosted LLMs (Ollama, vLLM, Groq, DeepSeek, LocalAI)
    - Built-in Offline Fallback
    """
    def __init__(self):
        self.active_provider = settings.LLM_PROVIDER
        self.runtime_overrides: Dict[str, Any] = {}

    def get_active_provider(self) -> str:
        if "provider" in self.runtime_overrides:
            return self.runtime_overrides["provider"]
        if settings.LLM_PROVIDER != "auto":
            return settings.LLM_PROVIDER
        
        # Auto-detect from available credentials
        if self._get_config_val("CUSTOM_LLM_BASE_URL"):
            return "custom"
        if self._get_config_val("CLAUDE_API_KEY"):
            return "claude"
        if self._get_config_val("OPENAI_API_KEY"):
            return "openai"
        if self._get_config_val("GEMINI_API_KEY"):
            return "gemini"
        
        return "builtin"

    def _get_config_val(self, key: str, default: Any = None) -> Any:
        return self.runtime_overrides.get(key, getattr(settings, key, default))

    def set_runtime_config(self, config: Dict[str, Any]):
        """Allows dynamic switching of provider/key/model from the UI or API at runtime."""
        self.runtime_overrides.update(config)

    def get_info(self) -> Dict[str, Any]:
        provider = self.get_active_provider()
        return {
            "active_provider": provider,
            "gemini_configured": bool(self._get_config_val("GEMINI_API_KEY")),
            "openai_configured": bool(self._get_config_val("OPENAI_API_KEY")),
            "claude_configured": bool(self._get_config_val("CLAUDE_API_KEY")),
            "custom_llm_configured": bool(self._get_config_val("CUSTOM_LLM_BASE_URL")),
            "custom_base_url": self._get_config_val("CUSTOM_LLM_BASE_URL"),
            "active_model": self._get_active_model(provider)
        }

    def _get_active_model(self, provider: str) -> str:
        if provider == "gemini":
            return self._get_config_val("GEMINI_MODEL", "gemini-1.5-flash")
        elif provider == "openai":
            return self._get_config_val("OPENAI_MODEL", "gpt-4o-mini")
        elif provider == "claude":
            return self._get_config_val("CLAUDE_MODEL", "claude-3-5-sonnet-20241022")
        elif provider == "custom":
            return self._get_config_val("CUSTOM_LLM_MODEL", "llama3.1")
        return "built-in-context-engine"

    async def generate_completion(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.2,
        max_tokens: int = 1024
    ) -> Optional[str]:
        """
        Executes a completion request against the configured LLM provider.
        Returns None if provider is builtin or fails (allowing graceful agent fallback).
        """
        provider = self.get_active_provider()
        if provider == "builtin":
            return None

        try:
            # 1. Custom / Self-Hosted Private LLM (OpenAI-compatible protocol)
            if provider == "custom":
                return await self._call_custom_llm(prompt, system_prompt, temperature, max_tokens)

            # 2. Anthropic Claude API
            elif provider == "claude":
                return await self._call_claude(prompt, system_prompt, temperature, max_tokens)

            # 3. OpenAI API
            elif provider == "openai":
                return await self._call_openai(prompt, system_prompt, temperature, max_tokens)

            # 4. Google Gemini API
            elif provider == "gemini":
                return await self._call_gemini(prompt, system_prompt, temperature, max_tokens)

        except Exception as err:
            print(f"[LLM Gateway Error] Provider '{provider}' invocation failed: {err}")
            return None

        return None

    # --- Provider Implementations ---

    async def _call_custom_llm(self, prompt: str, system_prompt: Optional[str], temp: float, max_tok: int) -> Optional[str]:
        base_url = (self._get_config_val("CUSTOM_LLM_BASE_URL") or "http://localhost:11434/v1").rstrip("/")
        api_key = self._get_config_val("CUSTOM_LLM_API_KEY", "custom-token")
        model = self._get_config_val("CUSTOM_LLM_MODEL", "llama3.1")

        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        payload = {
            "model": model,
            "messages": messages,
            "temperature": temp,
            "max_tokens": max_tok
        }

        async with httpx.AsyncClient(timeout=30.0) as client:
            res = await client.post(f"{base_url}/chat/completions", headers=headers, json=payload)
            if res.status_code == 200:
                data = res.json()
                return data["choices"][0]["message"]["content"].strip()
            else:
                print(f"[Custom LLM Error]: HTTP {res.status_code} - {res.text}")
        return None

    async def _call_claude(self, prompt: str, system_prompt: Optional[str], temp: float, max_tok: int) -> Optional[str]:
        api_key = self._get_config_val("CLAUDE_API_KEY")
        model = self._get_config_val("CLAUDE_MODEL", "claude-3-5-sonnet-20241022")
        if not api_key:
            return None

        headers = {
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json"
        }
        payload = {
            "model": model,
            "max_tokens": max_tok,
            "temperature": temp,
            "messages": [{"role": "user", "content": prompt}]
        }
        if system_prompt:
            payload["system"] = system_prompt

        async with httpx.AsyncClient(timeout=30.0) as client:
            res = await client.post("https://api.anthropic.com/v1/messages", headers=headers, json=payload)
            if res.status_code == 200:
                data = res.json()
                return data["content"][0]["text"].strip()
            else:
                print(f"[Claude Error]: HTTP {res.status_code} - {res.text}")
        return None

    async def _call_openai(self, prompt: str, system_prompt: Optional[str], temp: float, max_tok: int) -> Optional[str]:
        api_key = self._get_config_val("OPENAI_API_KEY")
        base_url = (self._get_config_val("OPENAI_BASE_URL") or "https://api.openai.com/v1").rstrip("/")
        model = self._get_config_val("OPENAI_MODEL", "gpt-4o-mini")
        if not api_key:
            return None

        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        payload = {
            "model": model,
            "messages": messages,
            "temperature": temp,
            "max_tokens": max_tok
        }

        async with httpx.AsyncClient(timeout=30.0) as client:
            res = await client.post(f"{base_url}/chat/completions", headers=headers, json=payload)
            if res.status_code == 200:
                data = res.json()
                return data["choices"][0]["message"]["content"].strip()
            else:
                print(f"[OpenAI Error]: HTTP {res.status_code} - {res.text}")
        return None

    async def _call_gemini(self, prompt: str, system_prompt: Optional[str], temp: float, max_tok: int) -> Optional[str]:
        api_key = self._get_config_val("GEMINI_API_KEY")
        model = self._get_config_val("GEMINI_MODEL", "gemini-1.5-flash")
        if not api_key:
            return None

        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        full_text = f"System: {system_prompt}\n\nUser: {prompt}" if system_prompt else prompt

        payload = {
            "contents": [{"parts": [{"text": full_text}]}],
            "generationConfig": {"temperature": temp, "maxOutputTokens": max_tok}
        }

        async with httpx.AsyncClient(timeout=30.0) as client:
            res = await client.post(url, json=payload)
            if res.status_code == 200:
                data = res.json()
                return data["candidates"][0]["content"]["parts"][0]["text"].strip()
            else:
                print(f"[Gemini Error]: HTTP {res.status_code} - {res.text}")
        return None

llm_gateway = UniversalLLMGateway()
