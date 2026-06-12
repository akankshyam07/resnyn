"""Loads .env and exposes provider factories and all configuration."""

import os
import re

from dotenv import load_dotenv

load_dotenv()


def _require(key: str) -> str:
    """Get a required env var, raising clearly if missing or empty."""
    value = os.getenv(key, "").strip()
    if not value:
        raise ValueError(f"Required environment variable {key!r} is not set")
    return value


def _optional(key: str, default: str = "") -> str:
    return os.getenv(key, default).strip()


def _normalize_azure_endpoint(raw: str) -> str:
    """Strip any path suffix so AzureOpenAI SDK can construct its own paths."""
    return re.sub(r"/openai.*$", "", raw.rstrip("/"))


# ── Azure OpenAI ──────────────────────────────────────────────────────────────
# Validated lazily in factory functions so importing config never raises.
AZURE_ENDPOINT: str = _normalize_azure_endpoint(_optional("AZURE_OPENAI_ENDPOINT"))
AZURE_API_KEY: str = _optional("AZURE_OPENAI_API_KEY")
AZURE_API_VERSION: str = _optional("AZURE_API_VERSION", "2025-01-01-preview")
AZURE_NANO_DEPLOYMENT: str = _optional("AZURE_NANO_DEPLOYMENT")
AZURE_SMART_DEPLOYMENT: str = _optional("AZURE_SMART_DEPLOYMENT")
AZURE_VISION_DEPLOYMENT: str = _optional("AZURE_VISION_DEPLOYMENT")

# ── Search ────────────────────────────────────────────────────────────────────
# Validated lazily inside each tool so get_research_history() never fails at startup.
TAVILY_API_KEY: str = _optional("TAVILY_API_KEY")
FIRECRAWL_API_KEY: str = _optional("FIRECRAWL_API_KEY")
YOUTUBE_API_KEY: str = _optional("YOUTUBE_API_KEY")

# ── Output ────────────────────────────────────────────────────────────────────
NOTION_API_KEY: str = _optional("NOTION_API_KEY")
DEFAULT_OUTPUT_DIR: str = _optional("DEFAULT_OUTPUT_DIR", "./outputs")

# ── Memory / Preferences ──────────────────────────────────────────────────────
MEMORY_DIR: str = _optional("MEMORY_DIR", "./memory/db")
DEFAULT_DEPTH: str = _optional("DEFAULT_DEPTH", "deep")
DEFAULT_OUTPUT_FORMAT: str = _optional("DEFAULT_OUTPUT_FORMAT", "docx")
DEFAULT_DOC_TYPE: str = _optional("DEFAULT_DOC_TYPE", "research")
DEFAULT_OUTPUT_DESTINATION: str = _optional("DEFAULT_OUTPUT_DESTINATION", "file")

# ── Provider selection ────────────────────────────────────────────────────────
MODEL_PROVIDER: str = _optional("MODEL_PROVIDER", "azure")
VISION_PROVIDER: str = _optional("VISION_PROVIDER", "azure")

# ── Open-source providers (optional — only needed when MODEL_PROVIDER != "azure") ──
OPENAI_API_KEY: str = _optional("OPENAI_API_KEY")
OPENAI_NANO_MODEL: str = _optional("OPENAI_NANO_MODEL", "gpt-4.1-nano")
OPENAI_SMART_MODEL: str = _optional("OPENAI_SMART_MODEL", "gpt-4.1-mini")
ANTHROPIC_API_KEY: str = _optional("ANTHROPIC_API_KEY")
ANTHROPIC_MODEL: str = _optional("ANTHROPIC_MODEL", "claude-haiku-4-5-20251001")


def _require_azure() -> None:
    """Raise clearly if Azure credentials are not configured."""
    missing = [k for k, v in {
        "AZURE_OPENAI_ENDPOINT": AZURE_ENDPOINT,
        "AZURE_OPENAI_API_KEY": AZURE_API_KEY,
    }.items() if not v]
    if missing:
        raise ValueError(
            f"Azure provider requires these env vars to be set: {', '.join(missing)}"
        )


def get_nano_provider() -> "ModelProvider":  # type: ignore[name-defined]  # noqa: F821
    """Return the cheap/fast provider for planning and gap detection."""
    if MODEL_PROVIDER == "azure":
        _require_azure()
        if not AZURE_NANO_DEPLOYMENT:
            raise ValueError("AZURE_NANO_DEPLOYMENT is not set")
        from providers.azure import AzureProvider
        return AzureProvider(deployment=AZURE_NANO_DEPLOYMENT)
    if MODEL_PROVIDER == "openai":
        if not OPENAI_API_KEY:
            raise ValueError("OPENAI_API_KEY is not set")
        from providers.openai import OpenAIProvider
        return OpenAIProvider(model=OPENAI_NANO_MODEL)
    if MODEL_PROVIDER == "anthropic":
        if not ANTHROPIC_API_KEY:
            raise ValueError("ANTHROPIC_API_KEY is not set")
        from providers.anthropic import AnthropicProvider
        return AnthropicProvider(model=ANTHROPIC_MODEL)
    raise ValueError(f"Unknown MODEL_PROVIDER: {MODEL_PROVIDER!r}")


def get_smart_provider() -> "ModelProvider":  # type: ignore[name-defined]  # noqa: F821
    """Return the quality provider for synthesis and document writing."""
    if MODEL_PROVIDER == "azure":
        _require_azure()
        if not AZURE_SMART_DEPLOYMENT:
            raise ValueError("AZURE_SMART_DEPLOYMENT is not set")
        from providers.azure import AzureProvider
        return AzureProvider(deployment=AZURE_SMART_DEPLOYMENT)
    if MODEL_PROVIDER == "openai":
        if not OPENAI_API_KEY:
            raise ValueError("OPENAI_API_KEY is not set")
        from providers.openai import OpenAIProvider
        return OpenAIProvider(model=OPENAI_SMART_MODEL)
    if MODEL_PROVIDER == "anthropic":
        if not ANTHROPIC_API_KEY:
            raise ValueError("ANTHROPIC_API_KEY is not set")
        from providers.anthropic import AnthropicProvider
        return AnthropicProvider(model=ANTHROPIC_MODEL)
    raise ValueError(f"Unknown MODEL_PROVIDER: {MODEL_PROVIDER!r}")


def get_vision_provider() -> "ModelProvider":  # type: ignore[name-defined]  # noqa: F821
    """Return the vision provider for video frame annotation."""
    deployment = AZURE_VISION_DEPLOYMENT or AZURE_SMART_DEPLOYMENT
    if VISION_PROVIDER == "azure":
        _require_azure()
        if not deployment:
            raise ValueError("AZURE_VISION_DEPLOYMENT (or AZURE_SMART_DEPLOYMENT as fallback) is not set")
        from providers.azure import AzureProvider
        return AzureProvider(deployment=deployment)
    raise ValueError(f"Unknown VISION_PROVIDER: {VISION_PROVIDER!r}")
