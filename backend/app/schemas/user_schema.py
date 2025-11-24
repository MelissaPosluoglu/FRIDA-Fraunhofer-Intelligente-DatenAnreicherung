from datetime import datetime
from pydantic import BaseModel
from app.models.user_model import Role


# ─── USER RESPONSE DTO ───────────────────────────────────────────────────────────
class UserResponse(BaseModel):
    """
    Data Transfer Object (DTO) for returning user information
    in API responses.

    Notes:
    - Excludes sensitive fields (e.g., hashed_password)
    - Includes metadata such as creation and update timestamps
    """

    id: int                  # Unique user ID
    username: str            # Chosen username (login identifier)
    role: Role               # User role (e.g., admin, standard user)
    created_at: datetime     # When the user record was created
    updated_at: datetime     # When the user record was last updated

    # Allow constructing from ORM models (e.g., SQLModel/SQLAlchemy)
    model_config = {
        "from_attributes": True
    }
