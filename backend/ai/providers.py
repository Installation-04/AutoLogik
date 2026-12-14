"""Clients HTTP minimalistes : OpenAI-compatible (OpenAI, Ollama /v1, LM Studio, Gemini, OpenRouter…), Ollama natif, Anthropic."""
from dataclasses import dataclass

import httpx

PRESETS = {
    "ollama": {"label": "Ollama (local)", "base_url": "http://localhost:11434", "needs_key": False},
    "openai": {"label": "OpenAI", "base_url": "https://api.openai.com/v1", "needs_key": True},
    "anthropic": {"label": "Anthropic (Claude)", "base_url": "https://api.anthropic.com", "needs_key": True},
    "gemini": {"label": "Google Gemini", "base_url": "https://generativelanguage.googleapis.com/v1beta/openai", "needs_key": True},
    "openrouter": {"label": "OpenRouter", "base_url": "https://openrouter.ai/api/v1", "needs_key": True},
    "custom": {"label": "Compatible OpenAI (LM Studio, vLLM…)", "base_url": "http://localhost:1234/v1", "needs_key": False},
}


class AIError(RuntimeError):
    pass


@dataclass
class AIConfig:
    provider: str = "ollama"
    base_url: str = ""
    api_key: str = ""
    model: str = ""
    timeout: float = 600.0

    @property
    def url(self) -> str:
        return (self.base_url or PRESETS.get(self.provider, {}).get("base_url", "")).rstrip("/")


def _request(method: str, url: str, cfg: AIConfig, transport: httpx.BaseTransport | None = None, **kw) -> dict:
    try:
        with httpx.Client(timeout=cfg.timeout, transport=transport) as c:
            r = c.request(method, url, **kw)
    except httpx.ConnectError as exc:
        raise AIError(f"Connexion impossible à {url}. Le serveur est-il démarré ? ({exc})") from exc
    except httpx.TimeoutException as exc:
        raise AIError("Délai dépassé : le modèle met trop de temps à répondre.") from exc
    except httpx.HTTPError as exc:
        raise AIError(f"Erreur réseau : {exc}") from exc
    if r.status_code >= 400:
        detail = r.text[:400]
        try:
            j = r.json()
            detail = (j.get("error", {}).get("message") if isinstance(j.get("error"), dict) else j.get("error")) or detail
        except ValueError:
            pass
        hint = " Clé API invalide ou manquante ?" if r.status_code in (401, 403) else ""
        raise AIError(f"Le fournisseur a répondu {r.status_code} : {detail}.{hint}")
    try:
        return r.json()
    except ValueError as exc:
        raise AIError("Réponse non-JSON du fournisseur.") from exc


def _headers(cfg: AIConfig) -> dict:
    if cfg.provider == "anthropic":
        return {"x-api-key": cfg.api_key, "anthropic-version": "2023-06-01", "content-type": "application/json"}
    return {"Authorization": f"Bearer {cfg.api_key}"} if cfg.api_key else {}


def list_models(cfg: AIConfig, transport: httpx.BaseTransport | None = None) -> list[str]:
    if cfg.provider == "ollama":
        data = _request("GET", f"{cfg.url}/api/tags", cfg, transport)
        return sorted(m["name"] for m in data.get("models", []))
    if cfg.provider == "anthropic":
        data = _request("GET", f"{cfg.url}/v1/models?limit=100", cfg, transport, headers=_headers(cfg))
        return [m["id"] for m in data.get("data", [])]
    data = _request("GET", f"{cfg.url}/models", cfg, transport, headers=_headers(cfg))
    return sorted(m["id"].removeprefix("models/") for m in data.get("data", []))


def chat(cfg: AIConfig, system: str, messages: list[dict], transport: httpx.BaseTransport | None = None) -> str:
    if not cfg.model:
        raise AIError("Aucun modèle choisi : ouvre Paramètres → IA et sélectionne un modèle.")
    if cfg.provider == "anthropic":
        data = _request("POST", f"{cfg.url}/v1/messages", cfg, transport, headers=_headers(cfg),
                        json={"model": cfg.model, "max_tokens": 16000, "system": system, "temperature": 0.2, "messages": messages})
        return "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
    if cfg.provider == "ollama":
        data = _request("POST", f"{cfg.url}/api/chat", cfg, transport,
                        json={"model": cfg.model, "stream": False, "options": {"temperature": 0.2, "num_ctx": 16384},
                              "messages": [{"role": "system", "content": system}, *messages]})
        return data.get("message", {}).get("content", "")
    data = _request("POST", f"{cfg.url}/chat/completions", cfg, transport, headers=_headers(cfg),
                    json={"model": cfg.model, "temperature": 0.2, "messages": [{"role": "system", "content": system}, *messages]})
    try:
        return data["choices"][0]["message"]["content"] or ""
    except (KeyError, IndexError) as exc:
        raise AIError("Réponse inattendue du fournisseur.") from exc
