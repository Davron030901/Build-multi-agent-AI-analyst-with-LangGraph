"""F1 - Configuration.

Loads every credential from a local `.env` (never committed). Rules:

* REQUIRED  - the LLM provider key. Missing => fail fast with an actionable
              message naming the exact env var and where to get the key.
* OPTIONAL  - Tavily (F4), Langfuse (F12). Missing => the feature degrades
              gracefully; nothing crashes and nothing is silently faked.

Nothing here reads the network, so it is safe to import from tests.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv

# backend/app/config.py -> backend/
BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent
DATA_DIR = BACKEND_DIR / "data"
DOCS_DIR = DATA_DIR / "docs"

# Load backend/.env first, then the repo-root .env as a fallback. `override=False`
# means a real environment variable (e.g. one set by Render) always wins over a
# committed-by-accident file.
load_dotenv(BACKEND_DIR / ".env", override=False)
load_dotenv(PROJECT_ROOT / ".env", override=False)

Provider = Literal["openai", "gemini", "deepseek"]

# Where to send a user who is missing a key.
_KEY_HELP: dict[str, str] = {
    "OPENAI_API_KEY": "https://platform.openai.com/api-keys  (requires a card)",
    "GOOGLE_API_KEY": "https://aistudio.google.com/apikey  (free, no card)",
    "DEEPSEEK_API_KEY": "https://platform.deepseek.com",
    "TAVILY_API_KEY": "https://app.tavily.com/home  (1,000 free searches/month)",
}


class ConfigError(RuntimeError):
    """Raised when a REQUIRED credential or setting is missing/invalid."""


def _env(name: str, default: str = "") -> str:
    """Read an env var, tolerating the quotes and stray spaces people paste in."""
    raw = os.getenv(name, default) or ""
    return raw.strip().strip('"').strip("'")


def _flag(name: str, default: bool) -> bool:
    raw = _env(name).lower()
    if not raw:
        return default
    return raw in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    """Immutable, fully-resolved configuration for one process."""

    # --- LLM provider ---
    provider: Provider
    openai_api_key: str
    google_api_key: str
    deepseek_api_key: str
    chat_model: str
    embedding_model: str
    embedding_dim: int
    temperature: float

    # --- vector store (F2) ---
    qdrant_url: str  # "" => embedded/local mode
    qdrant_api_key: str
    qdrant_path: Path
    collection_docs: str
    collection_memory: str

    # --- tools ---
    tavily_api_key: str  # "" => F4 degrades to a no-op
    sqlite_path: Path  # F5

    # --- observability (F12) ---
    langfuse_public_key: str
    langfuse_secret_key: str
    langfuse_host: str

    # --- graph safety rails (F9) ---
    recursion_limit: int
    max_revisions: int
    max_supervisor_steps: int

    # --- code sandbox (F6) ---
    code_timeout_s: int
    code_max_output_chars: int
    # Escape hatch: let generated code import installed packages (pandas,
    # matplotlib). Off by default — the sandbox runs `python -I -S`, so the
    # child sees only the standard library and cannot reach the network
    # through an installed HTTP client.
    sandbox_allow_packages: bool

    # --- api (F13) ---
    cors_origins: list[str] = field(default_factory=list)
    # Vercel gives every preview deployment its own random subdomain
    # (`my-app-h1t7b5hvj.vercel.app`), so a fixed origin list only ever covers
    # production. This regex is matched against the Origin header in addition
    # to `cors_origins`; blank disables it.
    cors_origin_regex: str = ""

    # ------------------------------------------------------------------ #
    # Capability flags - callers branch on these instead of on raw keys.  #
    # ------------------------------------------------------------------ #
    @property
    def has_tavily(self) -> bool:
        return bool(self.tavily_api_key)

    @property
    def has_langfuse(self) -> bool:
        return bool(self.langfuse_public_key and self.langfuse_secret_key)

    @property
    def qdrant_is_remote(self) -> bool:
        return bool(self.qdrant_url)

    @property
    def llm_key(self) -> str:
        return {
            "openai": self.openai_api_key,
            "gemini": self.google_api_key,
            "deepseek": self.deepseek_api_key,
        }[self.provider]

    @property
    def llm_key_name(self) -> str:
        return {
            "openai": "OPENAI_API_KEY",
            "gemini": "GOOGLE_API_KEY",
            "deepseek": "DEEPSEEK_API_KEY",
        }[self.provider]

    @property
    def embedding_provider(self) -> Provider:
        """DeepSeek serves no embedding endpoint, so embeddings fall back.

        Preference order: whichever of OpenAI / Gemini has a key.
        """
        if self.provider != "deepseek":
            return self.provider
        if self.openai_api_key:
            return "openai"
        if self.google_api_key:
            return "gemini"
        raise ConfigError(
            "LLM_PROVIDER=deepseek, but DeepSeek has no embeddings API. "
            "Set OPENAI_API_KEY or GOOGLE_API_KEY as well so documents can be embedded."
        )

    def require_llm(self) -> None:
        """Fail fast, with the exact variable name and where to get it."""
        if not self.llm_key:
            name = self.llm_key_name
            raise ConfigError(
                f"Missing {name}.\n"
                f"  LLM_PROVIDER is '{self.provider}', which needs {name}.\n"
                f"  Get a key: {_KEY_HELP.get(name, '')}\n"
                f"  Then add it to backend/.env  (copy backend/.env.example first).\n"
                f"  Free alternative with no credit card: set LLM_PROVIDER=gemini "
                f"and GOOGLE_API_KEY."
            )

    def describe(self) -> str:
        """Human-readable startup banner - never prints a secret value."""
        def mark(ok: bool) -> str:
            return "ok" if ok else "-- (disabled, degrades gracefully)"

        store = self.qdrant_url if self.qdrant_is_remote else f"local:{self.qdrant_path}"
        return "\n".join(
            [
                f"  provider      : {self.provider}",
                f"  chat model    : {self.chat_model}",
                f"  embeddings    : {self.embedding_model} (dim {self.embedding_dim})",
                f"  {self.llm_key_name:<14}: {mark(bool(self.llm_key))}",
                f"  qdrant        : {store}",
                f"  sqlite        : {self.sqlite_path}",
                f"  tavily  (F4)  : {mark(self.has_tavily)}",
                f"  langfuse(F12) : {mark(self.has_langfuse)}",
                f"  limits        : recursion={self.recursion_limit} "
                f"max_revisions={self.max_revisions} code_timeout={self.code_timeout_s}s",
                "  sandbox       : installed packages ALLOWED in generated code"
                if self.sandbox_allow_packages
                else "  sandbox       : stdlib only",
            ]
        )


# Default chat + embedding model per provider. `embedding_dim` MUST match the
# Qdrant collection's vector size (F2 "watch out"); it is asserted at ingest time.
_PROVIDER_DEFAULTS: dict[str, dict] = {
    "openai": {
        "chat": "gpt-4o-mini",
        "embed": "text-embedding-3-small",
        "dim": 1536,
    },
    "gemini": {
        "chat": "gemini-2.0-flash",
        "embed": "models/text-embedding-004",
        "dim": 768,
    },
    "deepseek": {
        "chat": "deepseek-chat",
        "embed": "",  # resolved from the embedding fallback provider
        "dim": 0,
    },
}


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Resolve settings once per process."""
    provider = (_env("LLM_PROVIDER", "openai") or "openai").lower()
    if provider not in _PROVIDER_DEFAULTS:
        raise ConfigError(
            f"LLM_PROVIDER='{provider}' is not supported. "
            f"Use one of: openai, gemini, deepseek."
        )

    openai_key = _env("OPENAI_API_KEY") or _env("OPEN_API_KEY")  # common typo
    google_key = _env("GOOGLE_API_KEY") or _env("GEMINI_API_KEY")
    deepseek_key = _env("DEEPSEEK_API_KEY")

    defaults = _PROVIDER_DEFAULTS[provider]

    # Embeddings may come from a different provider than chat (deepseek case).
    embed_provider = provider
    if provider == "deepseek":
        embed_provider = "openai" if openai_key else "gemini"
    embed_defaults = _PROVIDER_DEFAULTS[embed_provider]

    chat_model = _env("CHAT_MODEL") or defaults["chat"]
    embedding_model = _env("EMBEDDING_MODEL") or embed_defaults["embed"]
    embedding_dim = int(_env("EMBEDDING_DIM") or embed_defaults["dim"] or 0)

    origins = _env("CORS_ORIGINS", "*")
    cors = [o.strip() for o in origins.split(",") if o.strip()] or ["*"]

    return Settings(
        provider=provider,  # type: ignore[arg-type]
        openai_api_key=openai_key,
        google_api_key=google_key,
        deepseek_api_key=deepseek_key,
        chat_model=chat_model,
        embedding_model=embedding_model,
        embedding_dim=embedding_dim,
        temperature=float(_env("LLM_TEMPERATURE", "0") or 0),
        qdrant_url=_env("QDRANT_URL"),
        qdrant_api_key=_env("QDRANT_API_KEY"),
        qdrant_path=Path(_env("QDRANT_PATH") or (DATA_DIR / "qdrant")),
        collection_docs=_env("QDRANT_COLLECTION", "analyst_docs"),
        collection_memory=_env("QDRANT_MEMORY_COLLECTION", "analyst_memory"),
        tavily_api_key=_env("TAVILY_API_KEY"),
        sqlite_path=Path(_env("SQLITE_PATH") or (DATA_DIR / "company.db")),
        langfuse_public_key=_env("LANGFUSE_PUBLIC_KEY"),
        langfuse_secret_key=_env("LANGFUSE_SECRET_KEY"),
        langfuse_host=_env("LANGFUSE_HOST", "https://cloud.langfuse.com"),
        recursion_limit=int(_env("RECURSION_LIMIT", "25")),
        max_revisions=int(_env("MAX_REVISIONS", "2")),
        max_supervisor_steps=int(_env("MAX_SUPERVISOR_STEPS", "6")),
        code_timeout_s=int(_env("CODE_TIMEOUT_S", "15")),
        code_max_output_chars=int(_env("CODE_MAX_OUTPUT_CHARS", "4000")),
        sandbox_allow_packages=_flag("SANDBOX_ALLOW_PACKAGES", False),
        cors_origins=cors,
        cors_origin_regex=_env("CORS_ORIGIN_REGEX"),
    )


def reset_settings_cache() -> None:
    """Drop the cached Settings - used by tests that monkeypatch env vars."""
    get_settings.cache_clear()


if __name__ == "__main__":  # `python -m app.config` = config doctor
    s = get_settings()
    print("Multi-Agent AI Analyst - configuration")
    print(s.describe())
    try:
        s.require_llm()
        print("\nREQUIRED keys: present. Ready to run.")
    except ConfigError as exc:
        print(f"\nREQUIRED key missing:\n{exc}")
        # `from None`: the message above is the whole story for a CLI doctor,
        # and a traceback here would bury it.
        raise SystemExit(1) from None
