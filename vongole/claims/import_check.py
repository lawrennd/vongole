"""Find imports of LLM clients in the code behind a component (CIP-000F).

This prompts a reviewer. It is not a verdict: importing a client does not show that
a model is asked to generate anything. Nor can the check see everything. It misses:

- models called over plain HTTP;
- imports built at run time, for example with ``importlib``;
- callables passed in by the caller, such as ``complete=``; and
- code in other packages, including lynguine.
"""

from __future__ import annotations

import ast
import sys
from functools import lru_cache
from typing import NamedTuple

from vongole.evidence import digest

# Clients for hosted models, libraries that run models locally, and frameworks that
# call either. A name covers its submodules. General cloud SDKs, such as boto3, are
# left out because importing one says little.
LLM_CLIENTS = (
    # Hosted
    "anthropic",
    "azure.ai.inference",
    "cohere",
    "google.genai",
    "google.generativeai",
    "groq",
    "mistralai",
    "openai",
    "replicate",
    "together",
    "vertexai",
    # Local
    "ctransformers",
    "gpt4all",
    "huggingface_hub",
    "llama_cpp",
    "mlx_lm",
    "ollama",
    "transformers",
    "vllm",
    # Frameworks
    "dspy",
    "guidance",
    "haystack",
    "instructor",
    "langchain",
    "langchain_anthropic",
    "langchain_community",
    "langchain_core",
    "langchain_openai",
    "litellm",
    "llama_index",
    "outlines",
    "semantic_kernel",
)


class ExternalImport(NamedTuple):
    """One import from outside vongole, the module's package and the standard library."""

    module: str
    imported: str
    line: int


@lru_cache(maxsize=None)
def _external_imports(module: str, _digest: str) -> tuple[ExternalImport, ...]:
    found: set[ExternalImport] = set()
    own = {"vongole", module.partition(".")[0]}
    for name, (_, source) in digest._covered_sources(module).items():
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.Import):
                targets = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and not node.level:
                # The full name tells ``from google import genai`` from other
                # packages that share the ``google`` namespace.
                targets = [f"{node.module}.{alias.name}" for alias in node.names]
            else:
                continue
            for target in targets:
                top = target.partition(".")[0]
                if top not in own and top not in sys.stdlib_module_names:
                    found.add(ExternalImport(name, target, node.lineno))
    return tuple(sorted(found))


def external_imports(module: str) -> tuple[ExternalImport, ...]:
    """Third-party imports in ``module`` and the covered modules it depends on."""
    # The digest is part of the cache key, so edited source is read again.
    return _external_imports(module, digest.module_digest(module))


def llm_client_imports(module: str) -> tuple[ExternalImport, ...]:
    """The :func:`external_imports` that belong to a known LLM client."""
    return tuple(
        item
        for item in external_imports(module)
        if any(
            item.imported == client or item.imported.startswith(client + ".")
            for client in LLM_CLIENTS
        )
    )
