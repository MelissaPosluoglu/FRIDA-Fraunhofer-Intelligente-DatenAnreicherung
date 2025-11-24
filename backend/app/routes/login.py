# app/api/auth.py

from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, status,Response
from sqlmodel import Session
from pydantic import BaseModel
from app.database.postgres import get_postgres_session
from app.auth.auth import authenticate_user, create_access_token

# ─── ROUTER ──────────────────────────────────────────────────────────────────────
router = APIRouter(prefix="/auth", tags=["Auth"])

# ─── REQUEST/RESPONSE MODELS ─────────────────────────────────────────────────────
class LoginRequest(BaseModel):
    """Incoming request for user login (username + password)."""
    username: str
    password: str

class MessageResponse(BaseModel):
    """Generic response with a simple message string."""
    message: str

# ─── LOGIN ENDPOINT ──────────────────────────────────────────────────────────────
@router.post(
    "/login",
    response_model=MessageResponse,
    summary="Login and set HttpOnly cookie",
)
async def login(
    data: LoginRequest,
    response: Response, # Injected FastAPI response to set cookies
    session: Session = Depends(get_postgres_session),
):
    """
    Authenticate a user with {username, password}.
    - Verifies credentials against the database
    - On success, issues a JWT access token
    - Stores the token in an HttpOnly cookie (not accessible by JavaScript)
    """
    user = authenticate_user(session, data.username, data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = create_access_token({"sub": user.username})

    # Set the cookie (HttpOnly so JS cannot read it)
    expires = datetime.utcnow() + timedelta(hours=1)
    response.set_cookie(
        "access_token",
        token,
        httponly=True,
        max_age=60 * 60,
        path="/",
    )


    return MessageResponse(message="Logged in successfully")

# ─── LOGOUT ENDPOINT ─────────────────────────────────────────────────────────────
@router.post("/logout", status_code=204, summary="Logout and clear cookie")
async def logout(response: Response):
    """
    Logout by clearing the HttpOnly access_token cookie.
    This effectively invalidates the client session.
    """
    response.delete_cookie("access_token", path="/")
