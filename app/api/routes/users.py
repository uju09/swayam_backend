from typing import Any
from fastapi import APIRouter
from app.schemas.responses import APIResponse

router = APIRouter()

@router.get("/users", response_model=APIResponse[list[dict[str, Any]]], summary="List users")
async def list_users() -> APIResponse[list[dict[str, Any]]]:
    """List users (stub)."""
    return APIResponse(success=True, data=[])
