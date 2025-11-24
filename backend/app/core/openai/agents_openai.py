from langchain_core.messages import SystemMessage
from app.core.openai.models_openai import get_llm_agent
from app.core.prompts import FDA_SYSTEM_OPENAI, MIETWAGEN_SYSTEM_OPENAI, SCRAPING_SYSTEM_OPENAI, GENERAL_SYSTEM
from app.core.types import AppState
from app.core.tools import fetch_fda_letters, search_mietwagen, save_scrape_job

# ─── LLM AGENTS WITH BOUND TOOLS ────────────────────────────────────────────────
# Each LLM agent is pre-configured with specific tools for its domain.
# Tool-capable agents (emit tool calls naturally)
_llm_fda = get_llm_agent().bind_tools([fetch_fda_letters]) # For FDA letters
_llm_car = get_llm_agent().bind_tools([search_mietwagen])  # For car rental search
_llm_scr = get_llm_agent().bind_tools([save_scrape_job])   # For scraping jobs
_llm_gen = get_llm_agent()                                 # General-purpose agent

# ─── FDA NODE ───────────────────────────────────────────────────────────────────
def fda_node(state: AppState):
    msgs = [SystemMessage(content=FDA_SYSTEM_OPENAI)] + state["messages"]
    out = _llm_fda.invoke(msgs)      # AIMessage possibly with tool_calls
    return {"messages": [out]}

# ─── CAR RENTAL NODE ────────────────────────────────────────────────────────────
def mietwagen_node(state: AppState):
    msgs = [SystemMessage(content=MIETWAGEN_SYSTEM_OPENAI)] + state["messages"]
    out = _llm_car.invoke(msgs)     # LLM may return an AIMessage with tool calls
    return {"messages": [out]}

# ─── SCRAPING NODE ─────────────────────────────────────────────────────────────
def scraping_node(state: AppState):
    # Hint: ensure user_id is present when calling the job tool
    """
    Node for scraping job execution.
    - Ensures user_id is passed when calling save_scrape_job.
    - Uses the scraping system prompt plus user messages.
    - Invokes LLM agent with save_scrape_job tool.
    """
    preface = SystemMessage(content=f"When calling save_scrape_job, include user_id={state['ctx']['user_id']}.")
    msgs = [preface, SystemMessage(content=SCRAPING_SYSTEM_OPENAI)] + state["messages"]
    out = _llm_scr.invoke(msgs)
    return {"messages": [out]}

def general_node(state: AppState):
    """
    General-purpose node for conversations without a special domain.
    - Uses GENERAL_SYSTEM instructions.
    - Invokes the default LLM agent without special tools.
    """
    msgs = [SystemMessage(content=GENERAL_SYSTEM)] + state["messages"]
    out = _llm_gen.invoke(msgs)
    return {"messages": [out]}
