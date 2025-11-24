# LLM factories
# These functions create configured ChatOpenAI clients for different purposes.
# Each factory pulls the correct model and parameters from settings and ensures
# consistent initialization across the app.

from langchain_openai import ChatOpenAI
from app.config import settings

def get_llm_summarizer():
    """
    Factory for the summarizer LLM.
    - Uses MODEL_SUMMARIZER from settings.
    - Deterministic output (temperature=0.0).
    - Requires valid OpenAI API key from settings.
    """
    return ChatOpenAI(
        model=settings.MODEL_SUMMARIZER,
        temperature=0.0,
        api_key=settings.OPENAI_API_KEY,
    )

def get_llm_router():
    """
    Factory for the router LLM.
    - Uses MODEL_ROUTER from settings.
    - Low temperature for stable classification/routing.
    - Responsible for selecting which domain/agent should handle the request.
    """
    return ChatOpenAI(
        model=settings.MODEL_ROUTER,
        temperature=0.0,
        api_key=settings.OPENAI_API_KEY,
    )

def get_llm_agent():
    """
    Factory for the general agent LLM.
    - Uses MODEL_AGENT from settings.
    - Temperature controlled by TEMP_AGENT (allows more/less creativity).
    - Intended for conversation and tool execution.
    """
    return ChatOpenAI(
        model=settings.MODEL_AGENT,
        temperature=settings.TEMP_AGENT,
        api_key=settings.OPENAI_API_KEY,
    )