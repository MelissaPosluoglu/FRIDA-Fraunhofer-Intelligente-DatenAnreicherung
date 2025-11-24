from langgraph.graph import StateGraph, START, END # type: ignore
from langchain_core.messages import SystemMessage, HumanMessage
from app.core.types import AppState
from app.core.ollama.models_ollama  import get_llm_summarizer
from app.core.prompts import SUMMARIZER_SYSTEM, SUMMARIZER_USER_TEMPLATE
from app.core.outputs import SummaryOut
from app.core.ollama.router_ollama import router_node
from app.core.ollama.agents_ollama import (
    fda_node, mietwagen_node, scraping_node, general_node
)


# Helper: Convert a LangChain message to a compact role tag used in the transcript.
# - human -> "user"
# - ai    -> "assistant"
# - else  -> passthrough m.type
def _role_tag(m): return "user" if m.type=="human" else "assistant" if m.type=="ai" else m.type

# Summarizer node (async):
# - Gets a specialized summarizer LLM and configures it to return a structured SummaryOut.
# - Builds a plain-text transcript from the conversation messages with role tags.
# - Sends a System + Human prompt pair to the model using an async call.
# - Returns a dict that stores the trimmed summary string under "summary" in the state.
async def summarize_node(state: AppState):
    llm = get_llm_summarizer().with_structured_output(SummaryOut)

    transcript = "\n".join(f"[{_role_tag(m)}] {m.content}" for m in state["messages"])

    sys = SystemMessage(content=SUMMARIZER_SYSTEM)
    usr = HumanMessage(content=SUMMARIZER_USER_TEMPLATE.format(transcript=transcript))

    out: SummaryOut = await llm.ainvoke([sys, usr])
    return {"summary": out.text.strip()}

# Graph builder:
# - Constructs the LangGraph state machine wiring for the Ollama-based agents.
# - Adds nodes: summarize (pre-routing summary), route (decides use-case), and the 4 agent nodes.
# - Edges:
#     START -> summarize -> route -> (conditional to one of: fda/mietwagen/scraping/general) -> END
# - The conditional routing is decided by edge_selector reading state["route"]["use_case"].
# - Returns the compiled graph ready for execution.
def build_graph_ollama():
    g = StateGraph(AppState)

    g.add_node("summarize", summarize_node)   # same summarizer (already using structured)
    g.add_node("route", router_node)
    g.add_node("fda", fda_node)
    g.add_node("mietwagen", mietwagen_node)
    g.add_node("scraping", scraping_node)
    g.add_node("general", general_node)

    g.add_edge(START, "summarize")
    g.add_edge("summarize", "route")

    def edge_selector(state: AppState):
        uc = state.get("route", {}).get("use_case", "general")
        return {"fda_letters": "fda", "mietwagen": "mietwagen", "scraping": "scraping"}.get(uc, "general")

    g.add_conditional_edges("route", edge_selector, {
        "fda": "fda",
        "mietwagen": "mietwagen",
        "scraping": "scraping",
        "general": "general",
    })

    # No *.tools nodes in the Ollama structured path
    g.add_edge("fda", END)
    g.add_edge("mietwagen", END)
    g.add_edge("scraping", END)
    g.add_edge("general", END)

    return g.compile()
