"""Centralized prompt registry, rendering service, and LangChain adapter."""

from __future__ import annotations

import importlib.util
from typing import Any

from pydantic import BaseModel

from app.ai.prompts.templates import (
    DEFAULT_PROMPT_SPECS,
    FOUNDATION_SUPERVISOR_PROMPT,
    PromptTemplateSpec,
)
from app.core.exceptions import ConfigurationError
from app.core.logging import get_logger

logger = get_logger("app.ai.prompts")


class RenderedPrompt(BaseModel):
    """Rendered prompt messages paired with safe version metadata."""

    prompt_id: str
    version: str
    domain: str
    status: str
    messages: list[dict[str, str]]


class PromptRegistry:
    """Single source of truth for versioned prompts and safe rendering."""

    def __init__(
        self,
        specs: tuple[PromptTemplateSpec, ...] | list[PromptTemplateSpec] | None = None,
    ) -> None:
        self._versions: dict[tuple[str, str], PromptTemplateSpec] = {}
        self._latest: dict[str, PromptTemplateSpec] = {}
        for spec in specs if specs is not None else DEFAULT_PROMPT_SPECS:
            self.register(spec)

    def register(self, spec: PromptTemplateSpec) -> None:
        """Register a versioned prompt specification."""
        self._versions[(spec.prompt_id, spec.version)] = spec
        self._latest[spec.prompt_id] = spec

    def get(self, prompt_id: str, version: str | None = None) -> PromptTemplateSpec:
        """Resolve a prompt by identifier and optional version."""
        if version is not None:
            spec = self._versions.get((prompt_id, version))
            if spec is None:
                raise KeyError(
                    f"Prompt '{prompt_id}' version '{version}' is not registered."
                )
            return spec

        spec = self._latest.get(prompt_id)
        if spec is None:
            raise KeyError(f"Unknown prompt template '{prompt_id}'.")
        return spec

    def list_prompts(self) -> list[PromptTemplateSpec]:
        """Return all registered prompt versions."""
        return list(self._versions.values())

    def render(
        self,
        prompt_id: str,
        variables: dict[str, Any],
        *,
        version: str | None = None,
        strict_extra_variables: bool = True,
    ) -> RenderedPrompt:
        """Resolve, validate variables, and render messages without logging values."""
        spec = self.get(prompt_id, version=version)
        messages = spec.render_messages(
            variables,
            strict_extra_variables=strict_extra_variables,
        )
        logger.info(
            "ai_prompt_rendered",
            prompt_id=spec.prompt_id,
            prompt_version=spec.version,
            domain=spec.domain,
            status=spec.status,
        )
        return RenderedPrompt(
            prompt_id=spec.prompt_id,
            version=spec.version,
            domain=spec.domain,
            status=spec.status,
            messages=messages,
        )

    def to_langchain_prompt(
        self,
        prompt_id: str,
        *,
        version: str | None = None,
    ) -> Any:
        """Build a LangChain ChatPromptTemplate from the single source of truth."""
        if importlib.util.find_spec("langchain_core") is None:
            raise ConfigurationError(
                "The 'langchain-core' package is not installed in this environment."
            )
        from langchain_core.prompts import (  # type: ignore[import-not-found]
            ChatPromptTemplate,
        )

        spec = self.get(prompt_id, version=version)
        return ChatPromptTemplate.from_messages(
            [
                ("system", spec.system_prompt),
                ("human", spec.task_template),
            ]
        )


default_prompt_registry = PromptRegistry()

PROMPT_CATALOG: dict[str, PromptTemplateSpec] = {
    spec.prompt_id: spec for spec in DEFAULT_PROMPT_SPECS
}


def get_prompt_template(
    prompt_id: str,
    version: str | None = None,
) -> PromptTemplateSpec:
    """Retrieve a versioned prompt template from the default PromptRegistry."""
    return default_prompt_registry.get(prompt_id, version=version)


__all__ = [
    "FOUNDATION_SUPERVISOR_PROMPT",
    "PROMPT_CATALOG",
    "PromptRegistry",
    "PromptTemplateSpec",
    "RenderedPrompt",
    "default_prompt_registry",
    "get_prompt_template",
]
