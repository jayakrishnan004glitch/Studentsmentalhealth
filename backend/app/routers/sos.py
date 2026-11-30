from fastapi import APIRouter, HTTPException, status

from ai.responses import SOS_SENT
from app.core.deps import AuthUser, DbSession
from app.db.models import SafetySource, UserRole
from app.schemas.alerts import SosOut
from app.schemas.support import SupportOut
from app.services import safety as safety_service

router = APIRouter(prefix="/sos", tags=["sos"])


@router.post("", response_model=SosOut, status_code=status.HTTP_201_CREATED)
async def send_sos(db: DbSession, user: AuthUser) -> SosOut:
    """'Contact counsellor': raises (or bumps) the student's alert.

    Deliberately NOT consent-gated: asking for help must always work, even
    before the student has finished onboarding. Only the request itself is
    stored; no message text.
    """
    if user.role != UserRole.student:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Students only")
    await safety_service.record_event(
        db, user.profile.id, SafetySource.sos, None, [safety_service.SOS_CATEGORY]
    )
    await db.commit()
    return SosOut(support=SupportOut.of(SOS_SENT))
