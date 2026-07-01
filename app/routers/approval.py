"""Approval request router — thin HTTP layer."""

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth import AuthContext, get_auth_context, require_permission
from app.database import get_db
from app.dependencies import get_idempotency_key
from app.schemas.approval import (
    ApprovalRequestCreate,
    ApprovalRequestListResponse,
    ApprovalRequestResponse,
    DecisionCreate,
)
from app.services import ApprovalService

router = APIRouter(
    prefix="/api/v1/workspaces/{workspace_id}/approval-requests",
    tags=["approval"],
)


def _service(db: Session = Depends(get_db)) -> ApprovalService:
    """Dependency that builds an ApprovalService from DB session."""
    return ApprovalService(db=db)


@router.post("", response_model=ApprovalRequestResponse, status_code=201)
def create_approval_request(
    workspace_id: str,
    body: ApprovalRequestCreate,
    svc: ApprovalService = Depends(_service),
    auth: AuthContext = Depends(require_permission("approval:create")),
    idempotency_key: str | None = Depends(get_idempotency_key),
):
    return svc.create_request(workspace_id, body, idempotency_key, auth.user_id)


@router.get("", response_model=ApprovalRequestListResponse)
def list_approval_requests(
    workspace_id: str,
    svc: ApprovalService = Depends(_service),
    auth: AuthContext = Depends(require_permission("approval:read")),
):
    return svc.list_requests(workspace_id)


@router.get("/{request_id}", response_model=ApprovalRequestResponse)
def get_approval_request(
    workspace_id: str,
    request_id: uuid.UUID,
    svc: ApprovalService = Depends(_service),
    auth: AuthContext = Depends(require_permission("approval:read")),
):
    return svc.get_request(workspace_id, request_id)


@router.post("/{request_id}/approve", response_model=ApprovalRequestResponse)
def approve_request(
    workspace_id: str,
    request_id: uuid.UUID,
    body: DecisionCreate,
    svc: ApprovalService = Depends(_service),
    auth: AuthContext = Depends(require_permission("approval:decide")),
):
    return svc.make_decision(workspace_id, request_id, "approve", body, auth.user_id)


@router.post("/{request_id}/reject", response_model=ApprovalRequestResponse)
def reject_request(
    workspace_id: str,
    request_id: uuid.UUID,
    body: DecisionCreate,
    svc: ApprovalService = Depends(_service),
    auth: AuthContext = Depends(require_permission("approval:decide")),
):
    return svc.make_decision(workspace_id, request_id, "reject", body, auth.user_id)


@router.post("/{request_id}/cancel", response_model=ApprovalRequestResponse)
def cancel_request(
    workspace_id: str,
    request_id: uuid.UUID,
    body: DecisionCreate,
    svc: ApprovalService = Depends(_service),
    auth: AuthContext = Depends(require_permission("approval:cancel")),
):
    return svc.make_decision(workspace_id, request_id, "cancel", body, auth.user_id)
