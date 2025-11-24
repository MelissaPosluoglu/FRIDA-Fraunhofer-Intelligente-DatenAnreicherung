# app/routes/chat.py
from datetime import datetime, timedelta
import logging
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Any, List, Optional, Dict
from sqlmodel import Session, select
from app.database.minio import get_minio_client
from app.database.postgres import get_postgres_session
from app.auth.auth import get_current_user
from app.database.postgres import get_postgres_session
from app.models.chat_model import Chat, Message, UseCaseType
from app.models.message_meta_model import MessageMeta
from app.models.user_model import User
from app.core.ollama.graph_ollama import build_graph_ollama
from app.core.types import AppState
from langchain_core.messages import HumanMessage, AIMessage



class MessageDto(BaseModel):
    """Represents a chat message returned to the client, with optional media keys."""
    role: str
    content: str
    created_at: datetime
    # Optional typed fields (flattened for convenience)
    car_screenshot_key: Optional[str] = None
    screenshot_data_url: Optional[str] = None
    agent_gif_key: Optional[str] = None


class ResponseMessage(BaseModel):
    """Generic response wrapper with a message string."""
    message: str


class ChatCreateResponse(BaseModel):
    """Response after creating a new chat."""
    chatId: int
    title: str


class ChatRequest(BaseModel):
    """Request model for sending a message in an existing chat."""
    chatId: int
    message: str


class ChatResponse(BaseModel):
    """Response after sending a message to the chat system."""
    chatId: int
    title: str
    reply: Optional[str] = None
    payload: Optional[dict] = None  # structured typed payload (e.g. mietwagen_typed, fda_typed)


class ChatDetailsResponse(BaseModel):
    """Detailed view of a chat including its history."""
    chatId: int
    title: str
    username: str
    use_case: UseCaseType = UseCaseType.general 
    history: List[MessageDto]


class ChatNavBarResponse(BaseModel):
    """Minimal chat info for navigation bar listing."""
    chatId: int
    title: str

class RenameChatRequest(BaseModel):
    """Request to rename a chat."""
    chatId: int
    newTitle: str

# ─── ROUTER SETUP ────────────────────────────────────────────────────────────────
router = APIRouter(prefix="/api/chat", tags=["chat"])
COMPILED_GRAPH = build_graph_ollama()


# ─── HELPER ──────────────────────────────────────────────────────────────────────
def parse_interval_to_minutes(interval: str) -> int:
    """
    Parse time interval strings (like '5m', '2h', '1d') into minutes.
    Falls back to 60 minutes if parsing fails.
    """
    try:
        if interval.endswith("m"):
            return int(interval[:-1])
        elif interval.endswith("h"):
            return int(interval[:-1]) * 60
        elif interval.endswith("d"):
            return int(interval[:-1]) * 1440
        else:
            return int(interval)  # fallback to raw number
    except Exception:
        logging.warning(f"Could not parse interval string '{interval}'. Defaulting to 60 minutes.")
        return 60


# ─── ENDPOINTS ───────────────────────────────────────────────────────────────────
@router.post("/new", response_model=ChatCreateResponse)
def create_new_chat(
    session: Session = Depends(get_postgres_session),
    current_user: User = Depends(get_current_user),
):
    """
    Create a new empty chat for the authenticated user.
    Title is auto-generated based on the number of existing chats.
    """
    existing_chats = session.exec(select(Chat).where(Chat.user_id == current_user.id)).all()
    new_title = f"Chat {len(existing_chats) + 1}"
    chat = Chat(user_id=current_user.id, title=new_title)
    session.add(chat)
    session.commit()
    session.refresh(chat)
    return {"chatId": chat.id, "title": chat.title}


@router.get("/all", response_model=List[ChatNavBarResponse])
def get_all_chats(
    session: Session = Depends(get_postgres_session),
    current_user: User = Depends(get_current_user),
):
    """
    Return all chats belonging to the current user.
    Only includes chat IDs and titles (for navigation).
    """
    chats = session.exec(select(Chat).where(Chat.user_id == current_user.id)).all()
    return [ChatNavBarResponse(chatId=chat.id, title=chat.title) for chat in chats]


@router.get("/{chat_id}", response_model=ChatDetailsResponse)
def get_chat_by_id(
    chat_id: int,
    session: Session = Depends(get_postgres_session),
    current_user: User = Depends(get_current_user),
):
    """
    Retrieve a single chat (with history) by its ID.
    Only accessible by the chat's owner.
    """
    chat = session.exec(select(Chat).where(Chat.id == chat_id, Chat.user_id == current_user.id)).first()
    if not chat:
        raise HTTPException(status_code=404, detail="Chat not found.")

    messages = session.exec(select(Message).where(Message.chat_id == chat.id).order_by(Message.id)).all()
    # Load any stored metadata for these messages in one go
    mids = [m.id for m in messages if m.id is not None]
    meta_by_message: Dict[int, MessageMeta] = {}
    if mids:
        metas = session.exec(
            select(MessageMeta).where(MessageMeta.message_id.in_(mids))
        ).all()
        meta_by_message = {mm.message_id: mm for mm in metas}

    return ChatDetailsResponse(
        chatId=chat.id,
        title=chat.title,
        username=current_user.username,
        history=[
            _dto_from_models(m, meta_by_message.get(m.id)) for m in messages
        ]
    )



@router.post("/", response_model=ChatResponse)
async def chat_endpoint(
    req: ChatRequest,
    session=Depends(get_postgres_session),
    current_user=Depends(get_current_user),  # your auth dep
):
    """
    Main chat endpoint.
    - Saves the user message
    - Loads full history
    - Sends conversation to the AI graph
    - Saves and returns the assistant's reply
    """
    if not req.chatId:
        raise HTTPException(400, "chatId is required.")

    chat = session.exec(
        select(Chat).where(Chat.id == req.chatId, Chat.user_id == current_user.id)
    ).first()
    if not chat:
        raise HTTPException(404, "Chat not found.")

    # Save current user message
    session.add(Message(chat_id=chat.id, role="user", content=req.message))
    session.commit()

    # Load full history
    history = session.exec(
        select(Message).where(Message.chat_id == chat.id).order_by(Message.created_at)
    ).all()

    # Convert to LangChain messages
    lc_messages = [
        HumanMessage(m.content) if m.role == "user" else AIMessage(m.content)
        for m in history
    ]

    # Build state (EXPLICIT user_input)
    state: AppState = {
        "messages": lc_messages,
        "user_input": req.message,
        "ctx": {"user_id": str(current_user.id), "chat_id": str(chat.id)},
    }

    # Run the graph
  
    result = await  COMPILED_GRAPH.ainvoke(state)


    # Last AI reply
    ai_msgs = [m for m in result["messages"] if getattr(m, "type", "") == "ai"]
    reply = ai_msgs[-1].content if ai_msgs else "Sorry, something went wrong."

    # Collect typed blocks (everything except messages) for client side rich UI
    typed_payload = {
        k: v for k, v in result.items() if k != "messages" and not k.startswith("__")
    } or None
    try:
        if typed_payload and isinstance(typed_payload, dict):
            mw = typed_payload.get("mietwagen_typed")
            if mw:
                logging.info(
                    "[chat_endpoint] mietwagen_typed car_screenshot_key=%s data_url=%s offers=%s gif=%s",
                    mw.get("car_screenshot_key"),
                    bool(mw.get("screenshot_data_url")),
                    len(mw.get("offers") or []),
                    mw.get("agent_gif_key"),
                )
    except Exception:
        pass

    # Helper to persist assistant message and optional metadata
    def _save_assistant_with_meta(text: str, payload: Optional[dict]):
        msg = Message(chat_id=chat.id, role="assistant", content=text)
        session.add(msg)
        session.commit()
        session.refresh(msg)
        try:
            if payload and isinstance(payload, dict):
                meta = MessageMeta(message_id=msg.id, payload=payload)
                session.add(meta)
                session.commit()
        except Exception:
            # Do not fail the chat if metadata persistence fails
            session.rollback()
        return msg

    # Branch: If reply starts with ASK:, do NOT trigger downstream action
    if reply.strip().startswith("ASK:"):
        _save_assistant_with_meta(reply, typed_payload)
        return ChatResponse(chatId=chat.id, title=chat.title, reply=reply, payload=typed_payload)

    # Branch: READY replies (trigger downstream actions, e.g. service calls)
    if reply.strip().startswith("READY:"):
        # TODO: parse JSON, call domain service, save result, etc.
        _save_assistant_with_meta(reply, typed_payload)
        return ChatResponse(chatId=chat.id, title=chat.title, reply=reply, payload=typed_payload)

    # Default: just save and return the reply
    _save_assistant_with_meta(reply, typed_payload)
    return ChatResponse(chatId=chat.id, title=chat.title, reply=reply, payload=typed_payload)


# ─── INTERNAL: DTO mapping ─────────────────────────────────────────────────────
def _dto_from_models(m: Message, meta: Optional[MessageMeta]) -> MessageDto:
    car_key = None
    data_url = None
    gif_key = None
    try:
        if meta and isinstance(meta.payload, dict):
            # We accept either nested "mietwagen_typed" or direct keys (future-proof)
            src = meta.payload
            mw = src.get("mietwagen_typed") if isinstance(src.get("mietwagen_typed"), dict) else src
            if isinstance(mw, dict):
                car_key = mw.get("car_screenshot_key")
                data_url = mw.get("screenshot_data_url")
                gif_key = mw.get("agent_gif_key")
    except Exception:
        pass
    return MessageDto(
        role=m.role,
        content=m.content,
        created_at=m.created_at,
        car_screenshot_key=car_key,
        screenshot_data_url=data_url,
        agent_gif_key=gif_key,
    )


@router.delete("/{chat_id}", response_model=ResponseMessage)
def delete_chat(
    chat_id: int,
    session: Session = Depends(get_postgres_session),
    current_user: User = Depends(get_current_user),
):
    """
    Delete a chat and all associated messages.
    Only allowed for the owner of the chat.
    """
    chat = session.exec(
        select(Chat).where(Chat.id == chat_id, Chat.user_id == current_user.id)
    ).first()

    if not chat:
        raise HTTPException(status_code=404, detail="Chat not found.")

    # Delete metadata for messages first to satisfy FK constraints
    messages = session.exec(select(Message).where(Message.chat_id == chat_id)).all()
    msg_ids = [m.id for m in messages if m.id is not None]
    if msg_ids:
        metas = session.exec(select(MessageMeta).where(MessageMeta.message_id.in_(msg_ids))).all()
        for mm in metas:
            session.delete(mm)
        session.commit()
    # Then delete messages
    for msg in messages:
        session.delete(msg)

    # Then delete the chat
    session.delete(chat)
    session.commit()

    return {"message": f"Chat {chat_id} wurde gelöscht."}

@router.put("/rename", response_model=ResponseMessage)
def rename_chat(
    req: RenameChatRequest,
    session: Session = Depends(get_postgres_session),
    current_user: User = Depends(get_current_user),
):
    """
    Rename an existing chat by its ID.
    Only allowed for the chat owner.
    """
    chat = session.exec(
        select(Chat).where(Chat.id == req.chatId, Chat.user_id == current_user.id)
    ).first()

    if not chat:
        raise HTTPException(status_code=404, detail="Chat not found.")

    chat.title = req.newTitle
    session.add(chat)
    session.commit()

    return {"message": f"Chat {chat.id} renamed to '{chat.title}'."}