from typing import Optional, Dict, Any
from datetime import datetime
from sqlmodel import SQLModel, Field
from sqlalchemy import Column, JSON


class MessageMeta(SQLModel, table=True):
    """
    Per-message metadata container to persist typed payload for assistant replies
    (e.g., Mietwagen media keys like car_screenshot_key, screenshot_data_url, agent_gif_key).

    We keep this in a separate table to avoid altering the existing Message table schema.
    """
    id: Optional[int] = Field(default=None, primary_key=True)
    message_id: int = Field(foreign_key="message.id")
    payload: Optional[Dict[str, Any]] = Field(default=None, sa_column=Column(JSON))
    created_at: datetime = Field(default_factory=datetime.utcnow)
