from typing import Literal, Optional, TypedDict
from langgraph.graph import MessagesState

# Allowed use cases for routing
UseCase = Literal["fda_letters", "mietwagen", "scraping", "general"]

# Router decision information
class RouteInfo(TypedDict, total=False):
    use_case: UseCase
    confidence: float

# Context identifiers (e.g. user and chat IDs)
class Ctx(TypedDict, total=False):
    user_id: str
    chat_id: str

# Global application state passed through the graph
class AppState(MessagesState):
    """
    messages: full chat history (HumanMessage/AIMessage)
    user_input: current user message text (this turn)
    summary: plain history summary text
    route: router decision payload
    ctx: ids
    (Typed payloads are optional — you can ignore or persist them.)
    """
    user_input: Optional[str]
    summary: Optional[str]
    route: Optional[RouteInfo]
    ctx: Optional[Ctx]

    fda_typed: Optional[dict]        # structured FDA results
    mietwagen_typed: Optional[dict]  # structured rental offers
    scraping_typed: Optional[dict]   # structured scraping ack/results
    general_typed: Optional[dict]    # structured general answers