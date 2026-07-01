"""Approval service — business logic layer."""

import json
import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.events import log_event
from app.models.approval import ApprovalRequest, ApprovalRequestStatus, Decision
from app.schemas.approval import (
    ApprovalRequestCreate,
    ApprovalRequestListResponse,
    ApprovalRequestResponse,
    DecisionCreate,
    DecisionResponse,
)

STATUS_MAP: dict[str, ApprovalRequestStatus] = {
    "approve": ApprovalRequestStatus.approved,
    "reject": ApprovalRequestStatus.rejected,
    "cancel": ApprovalRequestStatus.cancelled,
}


class ApprovalService:
    """Encapsulates all approval request business logic."""

    def __init__(self, db: Session):
        self.db = db

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _get_request_or_404(
        self, workspace_id: str, request_id: uuid.UUID
    ) -> ApprovalRequest:
        req = (
            self.db.query(ApprovalRequest)
            .filter(
                ApprovalRequest.id == request_id,
                ApprovalRequest.workspace_id == workspace_id,
            )
            .first()
        )
        if not req:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Approval request not found",
            )
        return req

    def _build_response(self, req: ApprovalRequest) -> ApprovalRequestResponse:
        decisions = (
            self.db.query(Decision)
            .filter(Decision.request_id == req.id)
            .order_by(Decision.created_at.asc())
            .all()
        )
        return ApprovalRequestResponse.from_orm_with_decisions(
            req,
            decisions=[
                DecisionResponse(
                    id=d.id,
                    request_id=d.request_id,
                    user_id=d.user_id,
                    decision_type=d.decision_type,
                    comment=d.comment,
                    reason=d.reason,
                    created_at=d.created_at,
                )
                for d in decisions
            ],
        )

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def create_request(
        self,
        workspace_id: str,
        body: ApprovalRequestCreate,
        idempotency_key: Optional[str] = None,
        user_id: str = "",
    ) -> ApprovalRequestResponse:
        """Create a new approval request (idempotent)."""
        if idempotency_key:
            existing = (
                self.db.query(ApprovalRequest)
                .filter(
                    ApprovalRequest.idempotency_key == idempotency_key,
                    ApprovalRequest.workspace_id == workspace_id,
                )
                .first()
            )
            if existing:
                return self._build_response(existing)

        req = ApprovalRequest(
            id=uuid.uuid4(),
            workspace_id=workspace_id,
            source_type=body.source_type.value,
            source_id=body.source_id,
            title=body.title,
            description=body.description,
            reviewer_user_ids=json.dumps(body.reviewer_user_ids),
            status=ApprovalRequestStatus.pending.value,
            idempotency_key=idempotency_key,
            created_by=user_id,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )
        self.db.add(req)
        self.db.commit()
        self.db.refresh(req)

        log_event(
            self.db,
            event_type="approval_request.created",
            aggregate_type="approval_request",
            aggregate_id=str(req.id),
            payload={
                "workspace_id": workspace_id,
                "source_type": body.source_type.value,
                "source_id": body.source_id,
                "title": body.title,
                "created_by": user_id,
            },
        )

        return self._build_response(req)

    def list_requests(self, workspace_id: str) -> ApprovalRequestListResponse:
        """List all approval requests in a workspace."""
        total = (
            self.db.query(func.count(ApprovalRequest.id))
            .filter(ApprovalRequest.workspace_id == workspace_id)
            .scalar()
        )
        requests = (
            self.db.query(ApprovalRequest)
            .filter(ApprovalRequest.workspace_id == workspace_id)
            .order_by(ApprovalRequest.created_at.desc())
            .all()
        )
        items = [self._build_response(r) for r in requests]
        return ApprovalRequestListResponse(items=items, total=total)

    def get_request(
        self, workspace_id: str, request_id: uuid.UUID
    ) -> ApprovalRequestResponse:
        """Get a single approval request."""
        req = self._get_request_or_404(workspace_id, request_id)
        return self._build_response(req)

    def make_decision(
        self,
        workspace_id: str,
        request_id: uuid.UUID,
        decision_type: str,
        body: DecisionCreate,
        user_id: str,
    ) -> ApprovalRequestResponse:
        """Apply a decision (approve / reject / cancel) to a request."""
        req = self._get_request_or_404(workspace_id, request_id)

        if req.is_final_status:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Cannot {decision_type} — request is already in final status '{req.status}'",
            )

        if (
            decision_type in ("approve", "reject")
            and req.status != ApprovalRequestStatus.pending.value
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Cannot {decision_type} — request status is '{req.status}'",
            )

        decision = Decision(
            id=uuid.uuid4(),
            request_id=req.id,
            user_id=user_id,
            decision_type=decision_type,
            comment=body.comment if decision_type == "approve" else None,
            reason=body.reason if decision_type in ("reject", "cancel") else None,
            created_at=datetime.now(timezone.utc),
        )
        self.db.add(decision)

        req.status = STATUS_MAP[decision_type].value
        req.updated_at = datetime.now(timezone.utc)
        self.db.commit()
        self.db.refresh(req)

        log_event(
            self.db,
            event_type=f"approval_request.{STATUS_MAP[decision_type].value}",
            aggregate_type="approval_request",
            aggregate_id=str(req.id),
            payload={
                "workspace_id": workspace_id,
                "decision_type": decision_type,
                "user_id": user_id,
            },
        )

        return self._build_response(req)
