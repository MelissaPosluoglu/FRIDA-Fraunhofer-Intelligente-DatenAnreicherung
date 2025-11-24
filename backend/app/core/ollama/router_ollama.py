from langchain.schema import SystemMessage, HumanMessage
from app.core.ollama.models_ollama import get_llm_router
from app.core.prompts import ROUTER_SYSTEM, ROUTER_USER_TEMPLATE
from app.core.types import AppState
from app.core.outputs import RouteOut

# Allowed routing destinations for the conditional edges in the graph.
ROUTABLE = {"fda_letters","mietwagen","scraping","general"}

# Router node:
# - Configures a specialized routing LLM to return a structured RouteOut.
# - Builds System + Human prompts where the Human message injects:
#     • a conversation summary (state["summary"]) and
#     • the current raw user input (state["user_input"]).
# - Invokes the LLM to decide the target use_case and confidence.
# - Falls back to "general" if the returned use_case is not in ROUTABLE.
# - Prints the chosen use_case (for debugging/observability).
# - Defaults confidence to 0.85 if the model returned None.
# - Returns the routing decision under state key "route".
def router_node(state: AppState):
    llm = get_llm_router().with_structured_output(RouteOut)
    sys = SystemMessage(content=ROUTER_SYSTEM)
    usr = HumanMessage(content=ROUTER_USER_TEMPLATE.format(
        summary=state.get("summary") or "",
        user_message=state.get("user_input") or ""
    ))
    res: RouteOut = llm.invoke([sys, usr])
    use_case = res.use_case if res.use_case in ROUTABLE else "general"
    print(use_case)
    conf = res.confidence if res.confidence is not None else 0.85
    return {"route": {"use_case": use_case, "confidence": conf}}
