"""Coordinators/counsellors and admins approve new student accounts."""

from datetime import UTC, datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import text

from app.core.deps import CurrentUser, DbSession, require_roles
from app.db.models import SignupRequest, StaffRequestStatus, UserRole
from app.services import audit

router = APIRouter(prefix="/approvals", tags=["approvals"])

Staff = Annotated[CurrentUser, Depends(require_roles(UserRole.counsellor, UserRole.admin))]


class SignupRequestOut(BaseModel):
    user_id: UUID
    email: str | None
    display_name: str | None
    department: str | None
    year: int | None
    status: StaffRequestStatus
    created_at: datetime
    decided_at: datetime | None


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Literal[StaffRequestStatus.approved, StaffRequestStatus.rejected]


_SELECT = """
    select r.user_id, u.email, p.display_name, p.department, p.year,
           r.status, r.created_at, r.decided_at
    from public.signup_requests r
    join public.profiles p on p.id = r.user_id
    join auth.users u on u.id = r.user_id
"""
_LIST = text(
    _SELECT
    + """
    where r.status = cast(:status as public.staff_request_status)
    order by r.created_at
    limit 200
    """
)
_ONE = text(_SELECT + " where r.user_id = :uid")


@router.get("", response_model=list[SignupRequestOut])
async def list_requests(
    db: DbSession,
    staff: Staff,
    status_: Annotated[StaffRequestStatus, Query(alias="status")] = StaffRequestStatus.pending,
) -> list[SignupRequestOut]:
    rows = await db.execute(_LIST, {"status": status_.value})
    return [SignupRequestOut(**r._mapping) for r in rows]


@router.patch("/{user_id}", response_model=SignupRequestOut)
async def decide(user_id: UUID, body: Decision, db: DbSession, staff: Staff) -> SignupRequestOut:
    req = await db.get(SignupRequest, user_id, with_for_update=True)
    if req is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Request not found")
    if req.status == body.decision:
        raise HTTPException(status.HTTP_409_CONFLICT, detail=f"Already {req.status.value}")
    # A rejected request can still be approved later (and vice versa).
    old = req.status
    req.status = body.decision
    req.decided_by = staff.profile.id
    req.decided_at = datetime.now(UTC)
    audit.record(
        db,
        staff.profile.id,
        f"signup.{body.decision.value}",
        "profile",
        user_id,
        {"from": old.value},
    )
    await db.commit()
    row = (await db.execute(_ONE, {"uid": user_id})).one()
    return SignupRequestOut(**row._mapping)
