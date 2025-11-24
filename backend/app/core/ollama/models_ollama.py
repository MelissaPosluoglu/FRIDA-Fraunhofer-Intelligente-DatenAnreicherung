# app/llm/llm.py
from langchain_ollama import ChatOllama
from app.config import settings

def _base_llm():
    return ChatOllama(
        model=settings.OLLAMA_MODEL,        
        base_url=settings.OLLAMA_HOST,      
        temperature=0
    )

def get_llm_summarizer():
    return _base_llm()

def get_llm_router():
    return _base_llm()

def get_llm_agent():
    return _base_llm()
