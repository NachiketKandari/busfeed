from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Query

from ..domain.enums import IssueCategory, IssueSeverity, IssueStatus
from ..domain.ops_schemas import (
    OpsIssueDetailOut,
    OpsIssueListItemOut,
    OpsIssueUpdate,
    OpsIssueUpdateResult,
)
from ..services import ops as ops_service
from .deps import DbSession

router = APIRouter(tags=["issues"])


@router.get("/issues", response_model=list[OpsIssueListItemOut])
def list_issues(
    db: DbSession,
    status: IssueStatus | None = None,
    category: IssueCategory | None = None,
    severity: IssueSeverity | None = None,
    owner: str | None = Query(default=None, min_length=1, max_length=160),
    unassigned: bool | None = None,
    q: str | None = Query(default=None, min_length=1, max_length=120),
    date_from: date | None = None,
    date_to: date | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> list[OpsIssueListItemOut]:
    return ops_service.list_issues(
        db,
        status=status,
        category=category,
        severity=severity,
        owner=owner,
        unassigned=unassigned,
        q=q,
        date_from=date_from,
        date_to=date_to,
        limit=limit,
        offset=offset,
    )


@router.get("/issues/{issue_id}", response_model=OpsIssueDetailOut)
def issue_detail(issue_id: str, db: DbSession) -> OpsIssueDetailOut:
    return ops_service.issue_detail(db, issue_id)


@router.patch("/issues/{issue_id}", response_model=OpsIssueUpdateResult)
def update_issue(
    issue_id: str, payload: OpsIssueUpdate, db: DbSession
) -> OpsIssueUpdateResult:
    return ops_service.update_issue(db, issue_id, payload)
