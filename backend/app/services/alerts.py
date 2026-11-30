"""Counsellor alert queue: listing, detail (minimum necessary data) and status changes."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import Select, case, select, text
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from ai import scoring
from ai.scoring import DEFINITIONS
from app.db.models import (
    Alert,
    AlertStatus,
    ConsentKind,
    Profile,
    QuestionnaireResult,
    SafetyEvent,
)
from app.schemas.alerts import (
    AlertDetail,
    AlertEvent,
    AlertSummary,
    AlertUpdate,
    LatestScreening,
    StudentContact,
)
from app.services import consents as consent_service
from app.services import journal as journal_service

IST_OFFSET_MINUTES = 330
MOOD_DAYS = 14

Student = aliased(Profile, name="student")
Acker = aliased(Profile, name="acker")
Resolver = aliased(Profile, name="resolver")


class InvalidTransition(Exception):
    pass


def _base() -> Select:
    return (
        select(Alert, Student, Acker.display_name, Resolver.display_name)
        .join(Student, Student.id == Alert.student_id)
        .outerjoin(Acker, Acker.id == Alert.acknowledged_by)
        .outerjoin(Resolver, Resolver.id == Alert.resolved_by)
    )


def _summary_fields(alert: Alert, student: Profile, acker: str | None) -> dict:
    return {
        "id": alert.id,
        "status": alert.status,
        "pseudonym": student.pseudonym,
        "department": student.department,
        "year": student.year,
        "sources": sorted(alert.sources),
        "categories": alert.categories,
        "event_count": alert.event_count,
        "created_at": alert.created_at,
        "last_event_at": alert.last_event_at,
        "acknowledged_at": alert.acknowledged_at,
        "acknowledged_by_name": acker,
        "resolved_at": alert.resolved_at,
    }


async def list_alerts(db: AsyncSession, *, active: bool, limit: int) -> list[AlertSummary]:
    stmt = _base()
    if active:
        # Open first (needs action), then acknowledged; newest activity first.
        stmt = stmt.where(Alert.status != AlertStatus.resolved).order_by(
            case((Alert.status == AlertStatus.open, 0), else_=1),
            Alert.last_event_at.desc(),
            Alert.id.desc(),
        )
    else:
        stmt = stmt.where(Alert.status == AlertStatus.resolved).order_by(
            Alert.resolved_at.desc(), Alert.id.desc()
        )
    rows = (await db.execute(stmt.limit(limit))).all()
    return [AlertSummary(**_summary_fields(a, s, ack)) for a, s, ack, _ in rows]


async def _contact(db: AsyncSession, student: Profile) -> StudentContact | None:
    states = await consent_service.current_consents(db, student.id)
    if not any(s.kind == ConsentKind.counsellor_contact and s.granted for s in states):
        return None
    email = (
        await db.execute(text("select email from auth.users where id = :id"), {"id": student.id})
    ).scalar_one_or_none()
    return StudentContact(display_name=student.display_name, email=email)


async def _screenings(db: AsyncSession, student_id: UUID) -> list[LatestScreening]:
    rows = (
        await db.scalars(
            select(QuestionnaireResult)
            .where(QuestionnaireResult.user_id == student_id)
            .ext(distinct_on(QuestionnaireResult.instrument))
            .order_by(QuestionnaireResult.instrument, QuestionnaireResult.created_at.desc())
        )
    ).all()
    out = []
    for r in rows:
        d = DEFINITIONS[r.instrument]
        rescored = scoring.score(r.instrument, list(r.answers))  # authoritative max_level
        out.append(
            LatestScreening(
                instrument=r.instrument,
                short_name=d.short_name,
                severity_label=r.score.get("severity_label", r.severity),
                level=r.level,
                max_level=rescored.max_level,
                item9_flag=r.item9_flag,
                created_at=r.created_at,
            )
        )
    return out


async def get_detail(
    db: AsyncSession, alert_id: int, *, now_utc: datetime | None = None
) -> AlertDetail | None:
    row = (await db.execute(_base().where(Alert.id == alert_id))).first()
    if row is None:
        return None
    alert, student, acker, resolver = row
    events = (
        await db.scalars(
            select(SafetyEvent)
            .where(SafetyEvent.alert_id == alert.id)
            .order_by(SafetyEvent.created_at.desc(), SafetyEvent.id.desc())
            .limit(50)
        )
    ).all()
    mood = await journal_service.insights(
        db,
        student.id,
        range_days=MOOD_DAYS,
        offset_minutes=IST_OFFSET_MINUTES,
        now_utc=now_utc or datetime.now(UTC),
    )
    return AlertDetail(
        **_summary_fields(alert, student, acker),
        resolution_note=alert.resolution_note,
        resolved_by_name=resolver,
        contact=await _contact(db, student),
        mood_days=mood.days,
        screenings=await _screenings(db, student.id),
        events=[
            AlertEvent(source=e.source, categories=e.categories, created_at=e.created_at)
            for e in events
        ],
    )


async def update_status(
    db: AsyncSession, alert_id: int, body: AlertUpdate, actor_id: UUID
) -> tuple[AlertStatus, AlertStatus] | None:
    """Applies the transition (row locked). Returns (old, new); None if missing.
    Raises InvalidTransition for resolved alerts or a repeated acknowledge."""
    alert = (
        await db.scalars(select(Alert).where(Alert.id == alert_id).with_for_update())
    ).one_or_none()
    if alert is None:
        return None
    old = alert.status
    now = datetime.now(UTC)
    if old == AlertStatus.resolved:
        raise InvalidTransition("This alert is already resolved")
    if body.status == AlertStatus.acknowledged:
        if old != AlertStatus.open:
            raise InvalidTransition("This alert is already acknowledged")
        alert.status = AlertStatus.acknowledged
        alert.acknowledged_by = actor_id
        alert.acknowledged_at = now
    else:
        alert.status = AlertStatus.resolved
        alert.resolved_by = actor_id
        alert.resolved_at = now
        alert.resolution_note = body.note
        if alert.acknowledged_at is None:
            alert.acknowledged_by = actor_id
            alert.acknowledged_at = now
    return old, alert.status
