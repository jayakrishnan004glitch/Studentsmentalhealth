from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.deps import CurrentUser, DbSession, require_roles
from app.db.models import UserRole
from app.schemas.alerts import AlertDetail, AlertSummary, AlertUpdate
from app.services import alerts as alert_service
from app.services import audit

router = APIRouter(prefix="/alerts", tags=["alerts"])

Staff = Annotated[CurrentUser, Depends(require_roles(UserRole.counsellor, UserRole.admin))]


@router.get("", response_model=list[AlertSummary])
async def list_alerts(
    db: DbSession,
    staff: Staff,
    view: Literal["active", "resolved"] = "active",
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
) -> list[AlertSummary]:
    return await alert_service.list_alerts(db, active=view == "active", limit=limit)


@router.get("/{alert_id}", response_model=AlertDetail)
async def get_alert(alert_id: int, db: DbSession, staff: Staff) -> AlertDetail:
    detail = await alert_service.get_detail(db, alert_id)
    if detail is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Alert not found")
    # Every look at a student's data is recorded.
    audit.record(db, staff.profile.id, "alert.viewed", "alert", alert_id)
    await db.commit()
    return detail


@router.patch("/{alert_id}", response_model=AlertDetail)
async def update_alert(
    alert_id: int, body: AlertUpdate, db: DbSession, staff: Staff
) -> AlertDetail:
    try:
        change = await alert_service.update_status(db, alert_id, body, staff.profile.id)
    except alert_service.InvalidTransition as exc:
        await db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, detail=str(exc)) from None
    if change is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Alert not found")
    old, new = change
    audit.record(
        db,
        staff.profile.id,
        f"alert.{new.value}",
        "alert",
        alert_id,
        {"from": old.value, "to": new.value, "has_note": body.note is not None},
    )
    await db.commit()
    detail = await alert_service.get_detail(db, alert_id)
    assert detail is not None
    return detail
