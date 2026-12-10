"""Direct messages between a student and the college coordinator team, and
the student records coordinators can open."""

from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, StringConstraints
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from ai.responses import URGENT
from ai.safety import check_text
from app.core.deps import AuthUser, CurrentUser, DbSession, require_roles
from app.db.models import DmMessage, DmThread, Profile, SafetySource, UserRole
from app.routers.academics import academics_for
from app.schemas.academics import StudentAcademics
from app.schemas.support import SupportOut
from app.services import approvals as approval_service
from app.services import audit
from app.services import safety as safety_service

router = APIRouter(tags=["messages"])
Staff = Annotated[CurrentUser, Depends(require_roles(UserRole.counsellor, UserRole.admin))]

Body = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class MessageIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    body: Body


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    from_staff: bool
    sender_name: str | None = None
    body: str
    flagged: bool
    created_at: datetime


class SentOut(BaseModel):
    message: MessageOut
    # Set when a student's message matched the safety rules.
    support: SupportOut | None = None


class ThreadOut(BaseModel):
    student_id: UUID
    name: str | None
    email: str | None
    department: str | None
    year: int | None
    last_message: str | None
    last_from_staff: bool | None
    last_message_at: datetime
    unread: int


class StudentRow(BaseModel):
    student_id: UUID
    name: str | None
    email: str | None
    department: str | None
    year: int | None
    approval: str
    attendance_pct: float | None
    created_at: datetime


class StudentRecord(StudentRow):
    """Profile + academics. Wellbeing data (mood, screenings, alerts) is not
    part of a named record: it stays pseudonymous by design."""

    academics: StudentAcademics
    unread_messages: int


async def _messages(db: AsyncSession, student_id: UUID) -> list[MessageOut]:
    rows = await db.execute(
        text(
            """
            select m.id, m.from_staff, p.display_name as sender_name, m.body, m.flagged,
                   m.created_at
            from public.dm_messages m
            left join public.profiles p on p.id = m.sender_id
            where m.student_id = :s order by m.id limit 500
            """
        ),
        {"s": student_id},
    )
    return [MessageOut(**r._mapping) for r in rows]


async def _post(
    db: AsyncSession, student_id: UUID, sender_id: UUID, body: str, *, from_staff: bool
) -> DmMessage:
    now = datetime.now(UTC)
    thread = await db.get(DmThread, student_id, with_for_update=True)
    if thread is None:
        thread = DmThread(student_id=student_id)
        db.add(thread)
        await db.flush()
    thread.last_message_at = now
    # Sending counts as having read the thread.
    if from_staff:
        thread.staff_last_read_at = now
    else:
        thread.student_last_read_at = now
    msg = DmMessage(student_id=student_id, sender_id=sender_id, from_staff=from_staff, body=body)
    db.add(msg)
    await db.flush()
    return msg


def _out(msg: DmMessage, sender_name: str | None) -> MessageOut:
    return MessageOut(
        id=msg.id,
        from_staff=msg.from_staff,
        sender_name=sender_name,
        body=msg.body,
        flagged=msg.flagged,
        created_at=msg.created_at,
    )


# ------------------------------------------------------------------ student side


async def _student(user: AuthUser, db: DbSession) -> CurrentUser:
    if user.role != UserRole.student:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Students only")
    if await approval_service.approval_status(db, user.profile.id) != "approved":
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Account awaiting approval")
    return user


Student = Annotated[CurrentUser, Depends(_student)]


@router.get("/me/messages", response_model=list[MessageOut])
async def my_messages(db: DbSession, user: Student) -> list[MessageOut]:
    msgs = await _messages(db, user.profile.id)
    thread = await db.get(DmThread, user.profile.id)
    if thread is not None:
        thread.student_last_read_at = datetime.now(UTC)
        await db.commit()
    return msgs


@router.post("/me/messages", response_model=SentOut, status_code=status.HTTP_201_CREATED)
async def send_to_coordinator(body: MessageIn, db: DbSession, user: Student) -> SentOut:
    msg = await _post(db, user.profile.id, user.profile.id, body.body, from_staff=False)
    support = None
    safety = check_text(body.body)
    if safety.flagged:
        msg.flagged = True
        await safety_service.record_event(
            db, user.profile.id, SafetySource.chat, msg.id, safety.categories
        )
        support = SupportOut.of(URGENT)
    await db.commit()
    await db.refresh(msg)
    return SentOut(message=_out(msg, user.profile.display_name), support=support)


@router.get("/me/messages/unread")
async def my_unread(db: DbSession, user: Student) -> dict[str, int]:
    n = await db.scalar(
        text(
            "select count(*) from public.dm_messages m join public.dm_threads t "
            "on t.student_id = m.student_id where m.student_id = :s and m.from_staff "
            "and m.created_at > t.student_last_read_at"
        ),
        {"s": user.profile.id},
    )
    return {"unread": n or 0}


# ------------------------------------------------------------------ staff side


@router.get("/messages/threads", response_model=list[ThreadOut])
async def threads(db: DbSession, staff: Staff) -> list[ThreadOut]:
    rows = await db.execute(
        text(
            """
            select t.student_id, p.display_name as name, u.email, p.department, p.year,
                   last.body as last_message, last.from_staff as last_from_staff,
                   t.last_message_at,
                   (select count(*) from public.dm_messages m
                     where m.student_id = t.student_id and not m.from_staff
                       and m.created_at > t.staff_last_read_at) as unread
            from public.dm_threads t
            join public.profiles p on p.id = t.student_id
            join auth.users u on u.id = t.student_id
            left join lateral (
              select body, from_staff from public.dm_messages m
              where m.student_id = t.student_id order by m.id desc limit 1
            ) last on true
            order by t.last_message_at desc
            limit 200
            """
        )
    )
    return [ThreadOut(**r._mapping) for r in rows]


async def _require_student(db: AsyncSession, student_id: UUID) -> Profile:
    profile = await db.get(Profile, student_id)
    if profile is None or profile.role != UserRole.student:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Student not found")
    return profile


@router.get("/messages/threads/{student_id}", response_model=list[MessageOut])
async def thread_messages(student_id: UUID, db: DbSession, staff: Staff) -> list[MessageOut]:
    await _require_student(db, student_id)
    msgs = await _messages(db, student_id)
    thread = await db.get(DmThread, student_id)
    if thread is not None:
        thread.staff_last_read_at = datetime.now(UTC)
        await db.commit()
    return msgs


@router.post(
    "/messages/threads/{student_id}", response_model=SentOut, status_code=status.HTTP_201_CREATED
)
async def reply(student_id: UUID, body: MessageIn, db: DbSession, staff: Staff) -> SentOut:
    await _require_student(db, student_id)
    msg = await _post(db, student_id, staff.profile.id, body.body, from_staff=True)
    await db.commit()
    await db.refresh(msg)
    return SentOut(message=_out(msg, staff.profile.display_name))


# ------------------------------------------------------------------ student records

_STUDENTS = """
    select p.id as student_id, p.display_name as name, u.email, p.department, p.year,
           coalesce(r.status::text, 'approved') as approval, p.created_at,
           (select round(100.0 * count(*) filter (where ar.present) / nullif(count(*), 0), 1)
              from public.attendance_records ar where ar.student_id = p.id)::float
             as attendance_pct
    from public.profiles p
    join auth.users u on u.id = p.id
    left join public.signup_requests r on r.user_id = p.id
    where p.role = 'student'
"""


def _like(q: str) -> str:
    return "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


@router.get("/students", response_model=list[StudentRow])
async def list_students(
    db: DbSession,
    staff: Staff,
    q: Annotated[str | None, Query(max_length=100)] = None,
    department: Annotated[str | None, Query(max_length=20)] = None,
    year: Annotated[int | None, Query(ge=1, le=6)] = None,
) -> list[StudentRow]:
    where, params = [], {}
    if q and q.strip():
        where.append("(p.display_name ilike :q or u.email ilike :q)")
        params["q"] = _like(q.strip())
    if department and department.strip():
        where.append("upper(btrim(p.department)) = :dept")
        params["dept"] = department.strip().upper()
    if year:
        where.append("p.year = :year")
        params["year"] = year
    sql = _STUDENTS + "".join(f" and {w}" for w in where)
    sql += " order by p.department nulls last, p.year, p.display_name nulls last limit 500"
    return [StudentRow(**r._mapping) for r in await db.execute(text(sql), params)]


@router.get("/students/{student_id}", response_model=StudentRecord)
async def student_record(student_id: UUID, db: DbSession, staff: Staff) -> StudentRecord:
    profile = await _require_student(db, student_id)
    row = (await db.execute(text(_STUDENTS + " and p.id = :id"), {"id": student_id})).one()
    unread = await db.scalar(
        text(
            "select count(*) from public.dm_messages m join public.dm_threads t "
            "on t.student_id = m.student_id where m.student_id = :s and not m.from_staff "
            "and m.created_at > t.staff_last_read_at"
        ),
        {"s": student_id},
    )
    audit.record(db, staff.profile.id, "student.viewed", "profile", student_id)
    await db.commit()
    return StudentRecord(
        **row._mapping,
        academics=await academics_for(db, profile, staff_view=True),
        unread_messages=unread or 0,
    )
