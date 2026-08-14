"""Pydantic AI agent wired to Ollama.

Provider is pluggable via settings.llm_provider so the monthly assessment can
be routed to a frontier API if local scores prove noisy (docs D5).
"""

import os

from pydantic_ai import Agent
from pydantic_ai.models.ollama import OllamaModel

from app.agent.personas import COACH
from app.agent.tools import add_vocab, get_progress, log_evidence, log_session
from app.config import get_settings


def build_agent() -> Agent:
    """Construct the agent with Coach persona and Phase 1 tools."""
    settings = get_settings()

    # OllamaModel reads OLLAMA_BASE_URL from env if not passed explicitly
    os.environ.setdefault("OLLAMA_BASE_URL", settings.ollama_base_url)

    model = OllamaModel(model_name=settings.ollama_model)

    agent = Agent(
        model=model,
        system_prompt=COACH,
        retries=1,  # Retry once on malformed tool call — routine with local models
    )

    # Register tools — flat signatures, validated in the tool body
    agent.tool(log_session)
    agent.tool(get_progress)
    agent.tool(log_evidence)
    agent.tool(add_vocab)

    return agent


# Module-level singleton so the bot and web share one instance
agent = build_agent()
