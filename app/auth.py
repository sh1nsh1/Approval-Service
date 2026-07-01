"""
Auth stub for local development.

Expected headers (configurable via APP_AUTH_USER_HEADER / APP_AUTH_ROLES_HEADER):
  X-User-Id: <user_id>
  X-User-Roles: <comma-separated permissions>

Permissions:
  approval:read     — read approval requests
  approval:create   — create approval requests
  approval:decide   — approve / reject
  approval:cancel   — cancel
"""

from dataclasses import dataclass

from fastapi import Depends, HTTPException, Request, status

from app.config import settings


@dataclass
class AuthContext:
    user_id: str
    permissions: set[str]


def get_auth_context(request: Request) -> AuthContext:
    """Extract auth context from request headers (stub)."""
    user_id = request.headers.get(settings.auth_user_header, "")
    roles_header = request.headers.get(settings.auth_roles_header, "")

    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authentication",
        )

    permissions = {p.strip() for p in roles_header.split(",") if p.strip()}
    return AuthContext(user_id=user_id, permissions=permissions)


def require_permission(*required: str):
    """Dependency factory that checks for required permissions."""

    def checker(auth: AuthContext = Depends(get_auth_context)) -> AuthContext:
        missing = [p for p in required if p not in auth.permissions]
        if missing:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing required permissions: {', '.join(missing)}",
            )
        return auth

    return checker
