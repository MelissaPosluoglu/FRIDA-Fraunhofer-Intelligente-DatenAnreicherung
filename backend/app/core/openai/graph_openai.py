from langgraph.graph import StateGraph, START, END
from langchain_core.messages import SystemMessage, HumanMessage
from app.core.types import AppState
from app.core.ollama.models_ollama  import get_llm_summarizer
from app.core.prompts import SUMMARIZER_SYSTEM, SUMMARIZER_USER_TEMPLATE
from app.core.outputs import SummaryOut
from app.core.openai.router_openai import router_node
from app.core.openai.agents_openai import (
    fda_node, mietwagen_node, scraping_node, general_node
)
from app.core.tools import fetch_fda_letters, search_mietwagen, save_scrape_job
from app.core.openai.custom_tool_executor import make_safe_tool_node

def _role_tag(m): 
    # Map message type to readable role
    return "user" if m.type=="human" else "assistant" if m.type=="ai" else m.type

# Summarizer: simple/normal summary of the entire history
async def summarize_node(state: AppState):
    llm = get_llm_summarizer().with_structured_output(SummaryOut)
    # Build plain text transcript
    transcript = "\n".join(f"[{_role_tag(m)}] {m.content}" for m in state["messages"])

    sys = SystemMessage(content=SUMMARIZER_SYSTEM)
    usr = HumanMessage(content=SUMMARIZER_USER_TEMPLATE.format(transcript=transcript))
    # Call summarizer LLM
    out: SummaryOut = await llm.ainvoke([sys, usr])
    return {"summary": out.text.strip()}

def build_graph():
    # Safe tool executors for each branch
    fda_tools_safe = make_safe_tool_node([fetch_fda_letters])
    mietwagen_tools_safe = make_safe_tool_node([search_mietwagen])
    scraping_tools_safe = make_safe_tool_node([save_scrape_job])

    # Graph definition
    g = StateGraph(AppState)

    # Core nodes
    g.add_node("summarize", summarize_node)
    g.add_node("route", router_node)

    # Domain nodes
    g.add_node("fda", fda_node)
    g.add_node("fda.tools", fda_tools_safe)

    g.add_node("mietwagen", mietwagen_node)
    g.add_node("mietwagen.tools", mietwagen_tools_safe)

    g.add_node("scraping", scraping_node)
    g.add_node("scraping.tools", scraping_tools_safe)

    g.add_node("general", general_node)

    # Entry flow
    g.add_edge(START, "summarize")
    g.add_edge("summarize", "route")

    # Route user by use_case
    def edge_selector(state: AppState):
        uc = state.get("route", {}).get("use_case", "general")
        return {"fda_letters": "fda", "mietwagen": "mietwagen", "scraping": "scraping"}.get(uc, "general")

    g.add_conditional_edges("route", edge_selector, {
        "fda": "fda",
        "mietwagen": "mietwagen",
        "scraping": "scraping",
        "general": "general",
    })

    # Tool execution after LLM nodes
    g.add_edge("fda", "fda.tools")
    g.add_edge("mietwagen", "mietwagen.tools")
    g.add_edge("scraping", "scraping.tools")

    # Exit points
    g.add_edge("fda.tools", END)
    g.add_edge("mietwagen.tools", END)
    g.add_edge("scraping.tools", END)
    g.add_edge("general", END)

    # Compile graph
    final =  g.compile()
    

    return final
