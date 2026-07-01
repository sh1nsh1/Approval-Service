from datetime import datetime
from enum import Enum
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.approval import ApprovalRequestStatus


def _to_camel_case(snake_str: str) -> str:
    """Convert snake_case to camelCase for JSON field aliases."""
    parts = snake_str.split("_")
    return parts[0] + "".join(p.capitalize() for p in parts[1:])


class SourceType(str, Enum):
    publication = "publication"
    scenario = "scenario"
    edit = "edit"
    external = "external"


class ApprovalRequestCreate(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        alias_generator=_to_camel_case,
        populate_by_name=True,
    )

    source_type: SourceType
    source_id: str = Field(..., min_length=1, max_length=255)
    title: str = Field(..., min_length=1, max_length=500)
    description: Optional[str] = Field(None, max_length=2000)
    reviewer_user_ids: list[str] = Field(default_factory=list)


class DecisionCreate(BaseModel):
    model_config = ConfigDict(
        alias_generator=_to_camel_case,
        populate_by_name=True,
    )

    comment: Optional[str] = Field(None, max_length=2000)
    reason: Optional[str] = Field(None, max_length=2000)


class DecisionResponse(BaseModel):
    id: UUID
    request_id: UUID
    user_id: str
    decision_type: str
    comment: Optional[str] = None
    reason: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class ApprovalRequestResponse(BaseModel):
    id: UUID
    workspace_id: str
    source_type: str
    source_id: str
    title: str
    description: Optional[str] = None
    reviewer_user_ids: list[str] = []
    status: ApprovalRequestStatus
    created_by: str
    created_at: datetime
    updated_at: datetime
    decisions: list[DecisionResponse] = []

    model_config = {"from_attributes": True}

    @classmethod
    def from_orm_with_decisions(
        cls, request, decisions: Optional[list] = None
    ) -> "ApprovalRequestResponse":
        reviewer_ids = []
        if request.reviewer_user_ids:
            import json

            try:
                reviewer_ids = json.loads(request.reviewer_user_ids)
            except (json.JSONDecodeError, TypeError):
                reviewer_ids = []

        return cls(
            id=request.id,
            workspace_id=request.workspace_id,
            source_type=request.source_type,
            source_id=request.source_id,
            title=request.title,
            description=request.description,
            reviewer_user_ids=reviewer_ids,
            status=request.status,
            created_by=request.created_by,
            created_at=request.created_at,
            updated_at=request.updated_at,
            decisions=decisions or [],
        )


class ApprovalRequestListResponse(BaseModel):
    items: list[ApprovalRequestResponse]
    total: int


class ErrorResponse(BaseModel):
    detail: str


class IdempotencyKey(BaseModel):
    idempotency_key: Optional[str] = Field(None, max_length=255)
