from langchain.schema import SystemMessage, HumanMessage
from app.core.openai.models_openai     import get_llm_router
from app.core.prompts import ROUTER_SYSTEM, ROUTER_USER_TEMPLATE
from app.core.types import AppState
from app.core.outputs import RouteOut

# Allowed route targets
ROUTABLE = {"fda_letters","mietwagen","scraping","general"}

def router_node(state: AppState):
    # Initialize router LLM with structured output
    llm = get_llm_router().with_structured_output(RouteOut)

    # Build system and user messages
    sys = SystemMessage(content=ROUTER_SYSTEM)
    usr = HumanMessage(content=ROUTER_USER_TEMPLATE.format(
        summary=state.get("summary") or "",
        user_message=state.get("user_input") or ""
    ))

    # Run model and parse response
    res: RouteOut = llm.invoke([sys, usr])

    # Pick valid route or fallback to "general"
    use_case = res.use_case if res.use_case in ROUTABLE else "general"
    print(use_case)
    
    # Default confidence if not set
    conf = res.confidence if res.confidence is not None else 0.85
    # Return route info
    return {"route": {"use_case": use_case, "confidence": conf}}
