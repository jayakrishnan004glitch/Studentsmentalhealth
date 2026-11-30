"""Coordinator (counsellor) access requests and their admin approval."""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError

from app.core.deps import AuthUser, CurrentUser, DbSession, require_roles
from app.db.models import Profile, StaffRequest, StaffRequestStatus, UserRole
from app.schemas.staff_requests import (
    AdminStaffRequestOut,
    StaffRequestCreate,
    StaffRequestDecision,
    StaffRequestOut,
)
from app.services import audit

router = APIRouter(tags=["staff requests"])

Admin = Annotated[CurrentUser, Depends(require_roles(UserRole.admin))]

PENDING_EXISTS = "You already have a request waiting for approval"


async def _latest(db: DbSession, user_id) -> StaffRequest | None:
    return (
        await db.scalars(
            select(StaffRequest)
            .where(StaffRequest.user_id == user_id)
            .order_by(StaffRequest.created_at.desc(), StaffRequest.id.desc())
            .limit(1)
        )
    ).one_or_none()


# ------------------------------------------------------------------ applicant


@router.get("/staff-requests/me", response_model=StaffRequestOut | None)
async def my_request(db: DbSession, user: AuthUser) -> StaffRequest | None:
    """The caller's most recent request (null if they never asked)."""
    return await _latest(db, user.profile.id)


@router.post("/staff-requests", response_model=StaffRequestOut, status_code=status.HTTP_201_CREATED)
async def create_request(body: StaffRequestCreate, db: DbSession, user: AuthUser) -> StaffRequest:
    """For accounts that signed up without the portal form (e.g. in the app)."""
    if user.role != UserRole.student:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="You already have staff access")
    req = StaffRequest(user_id=user.profile.id, **body.model_dump())
    db.add(req)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, detail=PENDING_EXISTS) from None
    await db.refresh(req)
    return req


# ------------------------------------------------------------------ admin

_ADMIN_LIST = text(
    """
    select r.id, r.user_id, u.email, r.full_name, r.designation, r.department,
           r.status, r.created_at, r.decided_at
    from public.staff_requests r join auth.users u on u.id = r.user_id
    where r.status = cast(:status as public.staff_request_status)
    order by r.created_at
    limit 200
    """
)


@router.get("/admin/staff-requests", response_model=list[AdminStaffRequestOut])
async def list_requests(
    db: DbSession,
    admin: Admin,
    status_: Annotated[StaffRequestStatus, Query(alias="status")] = StaffRequestStatus.pending,
) -> list[AdminStaffRequestOut]:
    rows = await db.execute(_ADMIN_LIST, {"status": status_.value})
    return [AdminStaffRequestOut(**r._mapping) for r in rows]


@router.patch("/admin/staff-requests/{request_id}", response_model=StaffRequestOut)
async def decide(
    request_id: int, body: StaffRequestDecision, db: DbSession, admin: Admin
) -> StaffRequest:
    req = await db.get(StaffRequest, request_id, with_for_update=True)
    if req is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Request not found")
    if req.status != StaffRequestStatus.pending:
        raise HTTPException(status.HTTP_409_CONFLICT, detail=f"Already {req.status.value}")

    req.status = body.decision
    req.decided_by = admin.profile.id
    req.decided_at = datetime.now(UTC)
    detail: dict = {"decision": body.decision.value}
    if body.decision == StaffRequestStatus.approved:
        profile = await db.get(Profile, req.user_id, with_for_update=True)
        assert profile is not None  # FK + cascade
        if profile.role == UserRole.student:  # never downgrade an admin
            detail["role"] = {"from": profile.role.value, "to": UserRole.counsellor.value}
            profile.role = UserRole.counsellor
        # Shown to colleagues as "Acknowledged by …".
        profile.display_name = profile.display_name or req.full_name
        profile.department = profile.department or req.department
    audit.record(
        db,
        admin.profile.id,
        f"staff_request.{body.decision.value}",
        "staff_request",
        req.id,
        detail,
    )
    await db.commit()
    await db.refresh(req)
    return req
