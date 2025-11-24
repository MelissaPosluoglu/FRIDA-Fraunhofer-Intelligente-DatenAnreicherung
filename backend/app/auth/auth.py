# app/auth/auth.py

from datetime import datetime, timedelta
from typing import Optional

from fastapi import Depends, HTTPException, status,Security
from fastapi.security import APIKeyCookie
from jose import JWTError, jwt, ExpiredSignatureError
from sqlmodel import Session, select
from fastapi.params import Cookie   

from app.config import settings
from app.database.postgres import get_postgres_session
from app.models.user_model import User
from app.auth.hashing import verify_password

# ─── JWT CREATION ────────────────────────────────────────────────────────────────
def create_access_token(
    data: dict,
    expires_delta: Optional[timedelta] = None
) -> str:
    
    """
    Generate a new JWT access token.
    - Encodes user data and expiration time.
    - Uses SECRET_KEY and ALGORITHM from settings.
    """

    to_encode = data.copy()
    expire = datetime.utcnow() + (
        expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)

# ─── AUTHENTICATION HELPER ──────────────────────────────────────────────────────
def authenticate_user(
    session: Session,
    username: str,
    password: str
) -> Optional[User]:
    """
    Verify username and password against the database.
    - Returns User object if authentication is successful.
    - Returns None if user does not exist or password is invalid.
    """
    stmt = select(User).where(User.username == username)
    user = session.exec(stmt).first()
    if not user:
        return None  # user not found
    if not verify_password(password, user.hashed_password):
        return None  # bad password
    return user

# ─── SECURITY SCHEME ─────────────────────────────────────────────────────────────
# Defines how the app retrieves the access token from a cookie
cookie_scheme = APIKeyCookie(name="access_token", auto_error=False)

# ─── CURRENT USER DEPENDENCY ────────────────────────────────────────────────────
async def get_current_user(
    access_token: str | None = Security(cookie_scheme),
    session: Session = Depends(get_postgres_session),
) -> User:
    """
    Dependency that retrieves the currently authenticated user.
    - Extracts and validates JWT from 'access_token' cookie.
    - Checks if token is valid, not expired, and contains 'sub' claim.
    - Loads the corresponding User from the database.
    - Raises HTTP 401 if authentication fails.
    """
    if not access_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated (no access_token cookie)",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        # Decode and validate JWT
        payload = jwt.decode(
            access_token,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM],
        )
        username: str = payload.get("sub")
        if not username:
            raise JWTError("Missing 'sub' claim")
    except ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except JWTError as err:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid token: {err}",
            headers={"WWW-Authenticate": "Bearer"},
        )

 # Load user from database
    stmt = select(User).where(User.username == username)
    user = session.exec(stmt).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return user