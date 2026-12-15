"""Tool catalog assembly."""
from __future__ import annotations

from functools import lru_cache

from . import (
    computation_tools,
    knowledge_tools,
    learning_tools,
    memory_tools,
    practice_tools,
    project_tools,
    registry,
    revision_tools,
)
from .registry import ToolRegistry

_MODULES = (
    project_tools,
    memory_tools,
    learning_tools,
    practice_tools,
    revision_tools,
    knowledge_tools,
    computation_tools,
)


@lru_cache(maxsize=1)
def default_registry() -> ToolRegistry:
    instance = ToolRegistry()
    for module in _MODULES:
        module.register(instance)
    return instance


__all__ = ["default_registry", "registry"]
