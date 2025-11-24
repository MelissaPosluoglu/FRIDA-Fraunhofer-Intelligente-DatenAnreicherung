# app/models/user_model.py
from enum import Enum
from typing import Optional, List
from pydantic import BaseModel
from sqlmodel import SQLModel, Field, Relationship
from datetime import datetime

# -----------------------------
# Enum: user roles
# -----------------------------
class Role(str, Enum):
    admin = "admin"
    user = "user"

# -----------------------------
# User table
# -----------------------------
class User(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    username: str
    role: Role
    hashed_password: str  # password hash (bcrypt etc.)

    created_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="Timestamp when this user was created"
    )
    updated_at: datetime = Field(
        default_factory=datetime.utcnow,
        sa_column_kwargs={"onupdate": datetime.utcnow},
        description="Timestamp when this user was last updated"
    )

    # ✅ Relationship: User has many chats
    chats: List["Chat"] = Relationship(back_populates="user")


# Import placed at bottom to avoid circular import issues
from app.models.chat_model import Chat