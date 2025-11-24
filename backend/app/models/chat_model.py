from sqlalchemy import Column
from sqlmodel import JSON, SQLModel, Field, Relationship
from typing import Any, Dict, Optional, List
from datetime import datetime
import uuid

from app.models.user_model import User

# -----------------------------
# Enum: supported chat use cases
# -----------------------------
from enum import Enum

class UseCaseType(str, Enum):
    fda_letters = "fda_letters"
    mietwagen = "mietwagen"
    scraping  = "scraping" 
    general = "general"  # fallback / catch-all

# -----------------------------
# Chat table
# -----------------------------
class Chat(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id")     # FK → User.id
    title:str
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow, sa_column_kwargs={"onupdate": datetime.utcnow})
    # ✅ Relationships 
    user: Optional["User"] = Relationship(back_populates="chats")
    messages: List["Message"] = Relationship(back_populates="chat")

# -----------------------------
# Message table
# -----------------------------  
class Message(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    chat_id: int = Field(foreign_key="chat.id")  # FK → Chat.id
    role: str  # "user" or "assistant"           # "user" or "assistant"
    content: str
    created_at: datetime = Field(default_factory=datetime.utcnow)

    # ✅ Relationship
    chat: Optional["Chat"] = Relationship(back_populates="messages")
