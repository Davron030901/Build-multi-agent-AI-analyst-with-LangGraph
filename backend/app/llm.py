"""Provider layer for chat + embeddings.

The spec names Gemini as the free default and DeepSeek as an alternative; this
project's `.env` selects OpenAI. Rather than hard-wiring one vendor into eight
agent files, every agent calls `get_llm()` / `get_embeddings()` and the provider
is a single `LLM_PROVIDER=` line in `.env`.

Swapping providers therefore requires **no code change**:

    LLM_PROVIDER=openai   + OPENAI_API_KEY      (default here)
    LLM_PROVIDER=gemini   + GOOGLE_API_KEY      (free tier, no credit card)
    LLM_PROVIDER=deepseek + DEEPSEEK_API_KEY    (+ an embeddings key, see below)

Clients are cached per process: building a `ChatOpenAI` on every node call would
re-create an HTTP pool on each graph step.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Any, Type, TypeVar

from langchain_core.embeddings import Embeddings
from langchain_core.language_models.chat_models import BaseChatModel
from pydantic import BaseModel

from app.config import ConfigError, Provider, Settings, get_settings

TModel = TypeVar("TModel", bound=BaseModel)

DEEPSEEK_BASE_URL = "https://api.deepseek.com/v1"


# --------------------------------------------------------------------------- #
# Chat                                                                         #
# --------------------------------------------------------------------------- #
@lru_cache(maxsize=8)
def _build_chat(provider: Provider, model: str, temperature: float, key: str) -> BaseChatModel:
    if provider == "openai":
        from langchain_openai import ChatOpenAI

        return ChatOpenAI(model=model, temperature=temperature, api_key=key, timeout=60, max_retries=3)

    if provider == "deepseek":
        # DeepSeek exposes an OpenAI-compatible endpoint.
        from langchain_openai import ChatOpenAI

        return ChatOpenAI(
            model=model,
            temperature=temperature,
            api_key=key,
            base_url=DEEPSEEK_BASE_URL,
            timeout=60,
            max_retries=3,
        )

    if provider == "gemini":
        from langchain_google_genai import ChatGoogleGenerativeAI

        return ChatGoogleGenerativeAI(
            model=model,
            temperature=temperature,
            google_api_key=key,
            timeout=60,
            max_retries=3,
        )

    raise ConfigError(f"Unsupported LLM provider: {provider}")


def get_llm(temperature: float | None = None, settings: Settings | None = None) -> BaseChatModel:
    """Return the configured chat model. Raises ConfigError if its key is absent."""
    s = settings or get_settings()
    s.require_llm()
    temp = s.temperature if temperature is None else temperature
    return _build_chat(s.provider, s.chat_model, temp, s.llm_key)


def structured(schema: Type[TModel], temperature: float = 0.0) -> Any:
    """Chat model constrained to emit `schema`.

    Used by the supervisor (F7 `Route`) and the critic (F8 `Verdict`). DeepSeek's
    JSON-schema mode is unreliable, so it is pinned to plain function calling.
    """
    s = get_settings()
    llm = get_llm(temperature=temperature, settings=s)
    if s.provider == "deepseek":
        return llm.with_structured_output(schema, method="function_calling")
    return llm.with_structured_output(schema)


# --------------------------------------------------------------------------- #
# Embeddings                                                                   #
# --------------------------------------------------------------------------- #
@lru_cache(maxsize=4)
def _build_embeddings(provider: Provider, model: str, key: str) -> Embeddings:
    if provider == "openai":
        from langchain_openai import OpenAIEmbeddings

        return OpenAIEmbeddings(model=model, api_key=key)

    if provider == "gemini":
        from langchain_google_genai import GoogleGenerativeAIEmbeddings

        return GoogleGenerativeAIEmbeddings(model=model, google_api_key=key)

    raise ConfigError(
        f"Provider '{provider}' has no embeddings endpoint. "
        f"Set OPENAI_API_KEY or GOOGLE_API_KEY."
    )


def get_embeddings(settings: Settings | None = None) -> Embeddings:
    """Return the configured embedding model (may differ from the chat provider)."""
    s = settings or get_settings()
    provider = s.embedding_provider  # raises a clear ConfigError for deepseek-only setups
    key = s.openai_api_key if provider == "openai" else s.google_api_key
    if not key:
        name = "OPENAI_API_KEY" if provider == "openai" else "GOOGLE_API_KEY"
        raise ConfigError(f"Embeddings need {name}, which is not set in .env.")
    return _build_embeddings(provider, s.embedding_model, key)


def probe_embedding_dim(settings: Settings | None = None) -> int:
    """Embed one short string to learn the true vector width.

    F2's documented failure mode is a collection created with the wrong size, so
    ingestion measures the dimension instead of trusting the configured constant.
    """
    s = settings or get_settings()
    vector = get_embeddings(s).embed_query("dimension probe")
    return len(vector)


def reset_clients() -> None:
    """Clear cached clients - used by tests that swap provider settings."""
    _build_chat.cache_clear()
    _build_embeddings.cache_clear()
