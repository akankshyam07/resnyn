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

# ── Custom OpenAI-compatible provider (only needed when MODEL_PROVIDER=custom) ──
# Works with any endpoint speaking the OpenAI chat API: OpenAI, OpenRouter, Together,
# Groq, DeepSeek, or local servers (Ollama, vLLM, LM Studio). See guides/PROVIDERS.md.
CUSTOM_BASE_URL: str = _optional("CUSTOM_BASE_URL")
CUSTOM_API_KEY: str = _optional("CUSTOM_API_KEY")
CUSTOM_PLANNING_MODEL: str = _optional("CUSTOM_PLANNING_MODEL")  # cheap/fast role
CUSTOM_WRITING_MODEL: str = _optional("CUSTOM_WRITING_MODEL")    # quality/synthesis role
CUSTOM_VISION_MODEL: str = _optional("CUSTOM_VISION_MODEL")      # optional; for video frames


# Bundled providers. To add another, create providers/<name>.py implementing
# ModelProvider and register it in the factories below — see guides/PROVIDERS.md.
_SUPPORTED_PROVIDERS = ("azure", "custom")


def _unknown_provider(var: str, value: str) -> ValueError:
    """Build a clear error pointing the user at the provider guide."""
    return ValueError(
        f"{var}={value!r} is not bundled. Supported values: "
        f"{', '.join(_SUPPORTED_PROVIDERS)}. To add your own provider, create "
        f"providers/{value}.py and register it in config.py — see guides/PROVIDERS.md."
    )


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


def _require_custom() -> None:
    """Raise clearly if the custom OpenAI-compatible endpoint is not configured."""
    if not CUSTOM_BASE_URL:
        raise ValueError(
            "Custom provider requires CUSTOM_BASE_URL to be set "
            "(the OpenAI-compatible endpoint) — see guides/PROVIDERS.md."
        )


def get_nano_provider() -> "ModelProvider":  # type: ignore[name-defined]  # noqa: F821
    """Return the cheap/fast provider for planning and gap detection."""
    if MODEL_PROVIDER == "azure":
        _require_azure()
        if not AZURE_NANO_DEPLOYMENT:
            raise ValueError("AZURE_NANO_DEPLOYMENT is not set")
        from providers.azure import AzureProvider
        return AzureProvider(deployment=AZURE_NANO_DEPLOYMENT)
    if MODEL_PROVIDER == "custom":
        _require_custom()
        if not CUSTOM_PLANNING_MODEL:
            raise ValueError("CUSTOM_PLANNING_MODEL is not set")
        from providers.custom import CustomProvider
        return CustomProvider(model=CUSTOM_PLANNING_MODEL)
    raise _unknown_provider("MODEL_PROVIDER", MODEL_PROVIDER)


def get_smart_provider() -> "ModelProvider":  # type: ignore[name-defined]  # noqa: F821
    """Return the quality provider for synthesis and document writing."""
    if MODEL_PROVIDER == "azure":
        _require_azure()
        if not AZURE_SMART_DEPLOYMENT:
            raise ValueError("AZURE_SMART_DEPLOYMENT is not set")
        from providers.azure import AzureProvider
        return AzureProvider(deployment=AZURE_SMART_DEPLOYMENT)
    if MODEL_PROVIDER == "custom":
        _require_custom()
        if not CUSTOM_WRITING_MODEL:
            raise ValueError("CUSTOM_WRITING_MODEL is not set")
        from providers.custom import CustomProvider
        return CustomProvider(model=CUSTOM_WRITING_MODEL)
    raise _unknown_provider("MODEL_PROVIDER", MODEL_PROVIDER)


def get_vision_provider() -> "ModelProvider":  # type: ignore[name-defined]  # noqa: F821
    """Return the vision provider for video frame annotation."""
    if VISION_PROVIDER == "azure":
        _require_azure()
        deployment = AZURE_VISION_DEPLOYMENT or AZURE_SMART_DEPLOYMENT
        if not deployment:
            raise ValueError(
                "AZURE_VISION_DEPLOYMENT (or AZURE_SMART_DEPLOYMENT as fallback) is not set"
            )
        from providers.azure import AzureProvider
        return AzureProvider(deployment=deployment)
    if VISION_PROVIDER == "custom":
        _require_custom()
        model = CUSTOM_VISION_MODEL or CUSTOM_WRITING_MODEL
        if not model:
            raise ValueError(
                "CUSTOM_VISION_MODEL (or CUSTOM_WRITING_MODEL as fallback) is not set"
            )
        from providers.custom import CustomProvider
        return CustomProvider(model=model)
    raise _unknown_provider("VISION_PROVIDER", VISION_PROVIDER)
