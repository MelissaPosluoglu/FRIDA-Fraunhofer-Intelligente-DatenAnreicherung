from fastapi import APIRouter, Depends
from app.auth.auth import get_current_user
from app.schemas.user_schema import UserResponse

# ─── ROUTER SETUP ────────────────────────────────────────────────────────────────
router = APIRouter(
    prefix="/users",
    tags=["Users"],
    dependencies=[Depends(get_current_user)] # All routes require authentication
)

# ─── GET CURRENT USER ────────────────────────────────────────────────────────────
@router.get("/me", response_model=UserResponse, summary="Get current user")
def read_current_user(
    current_user: UserResponse = Depends(get_current_user),
):
    """
    Return the record of the currently authenticated user.
    - Requires a valid Bearer token (handled by get_current_user)
    - Useful for "My Profile" or checking session info
    """
    return current_user
