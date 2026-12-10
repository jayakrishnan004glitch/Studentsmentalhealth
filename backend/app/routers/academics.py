"""Academics: courses, attendance, exams and timetable, marks, notices.

Staff (counsellors/coordinators and admins) manage; students read their own
data through GET /me/academics. A course's roster is every approved student
whose profile department (case-insensitive) and year match the course.
"""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import delete, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import ConsentedStudent, CurrentUser, DbSession, require_roles
from app.db.models import Course, Exam, Notice, NoticeKind, Profile, UserRole
from app.schemas.academics import (
    AttendanceIn,
    CourseCreate,
    CourseOut,
    ExamCreate,
    ExamOut,
    ExamUpdate,
    MarkRow,
    MarksIn,
    NoticeCreate,
    NoticeOut,
    Overview,
    RosterStudent,
    SessionOut,
    StudentAcademics,
    StudentCourseAttendance,
    StudentMark,
)
from app.services import audit

router = APIRouter(tags=["academics"])
Staff = Annotated[CurrentUser, Depends(require_roles(UserRole.counsellor, UserRole.admin))]

# Approved students of a department/year (no pending/rejected sign-up request).
_ROSTER_WHERE = """
    p.role = 'student'
    and upper(btrim(p.department)) = :dept and p.year = :year
    and not exists (select 1 from public.signup_requests r
                    where r.user_id = p.id and r.status <> 'approved')
"""

_ROSTER = text(
    f"""
    select p.id as student_id, p.display_name as name, u.email,
           count(ar.session_id) filter (where ar.present) as attended,
           count(ar.session_id) as total
    from public.profiles p
    join auth.users u on u.id = p.id
    left join public.attendance_records ar
      on ar.student_id = p.id
     and ar.session_id in (select id from public.attendance_sessions where course_id = :course)
    where {_ROSTER_WHERE}
    group by p.id, p.display_name, u.email
    order by p.display_name nulls last, u.email
    """
)


def _pct(attended: int, total: int) -> float | None:
    return round(100 * attended / total, 1) if total else None


async def _course(db: AsyncSession, course_id: int) -> Course:
    course = await db.get(Course, course_id)
    if course is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Course not found")
    return course


async def _roster(db: AsyncSession, course: Course) -> list[RosterStudent]:
    rows = await db.execute(
        _ROSTER, {"course": course.id, "dept": course.department, "year": course.year}
    )
    return [
        RosterStudent(
            student_id=r.student_id,
            name=r.name,
            email=r.email,
            attended=r.attended,
            total=r.total,
            attendance_pct=_pct(r.attended, r.total),
        )
        for r in rows
    ]


# ------------------------------------------------------------------ courses


_COURSES = text(
    """
    select c.id, c.code, c.name, c.department, c.year,
      (select count(*) from public.profiles p
        where p.role = 'student' and upper(btrim(p.department)) = c.department
          and p.year = c.year
          and not exists (select 1 from public.signup_requests r
                          where r.user_id = p.id and r.status <> 'approved')) as students,
      (select count(*) from public.attendance_sessions s where s.course_id = c.id) as sessions,
      (select round(100.0 * count(*) filter (where ar.present) / nullif(count(*), 0), 1)
         from public.attendance_records ar
         join public.attendance_sessions s on s.id = ar.session_id
        where s.course_id = c.id) as attendance_pct
    from public.courses c
    order by c.department, c.year, c.code
    """
)


@router.get("/academics/courses", response_model=list[CourseOut])
async def list_courses(db: DbSession, staff: Staff) -> list[CourseOut]:
    rows = await db.execute(_COURSES)
    return [
        CourseOut(
            **{
                **r._mapping,
                "attendance_pct": None if r.attendance_pct is None else float(r.attendance_pct),
            }
        )
        for r in rows
    ]


@router.post("/academics/courses", response_model=CourseOut, status_code=status.HTTP_201_CREATED)
async def create_course(body: CourseCreate, db: DbSession, staff: Staff) -> CourseOut:
    exists = await db.scalar(
        select(Course.id).where(
            Course.department == body.department,
            Course.year == body.year,
            Course.code == body.code,
        )
    )
    if exists:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="That class already has this course")
    course = Course(**body.model_dump(), created_by=staff.profile.id)
    db.add(course)
    await db.flush()
    students = len(await _roster(db, course))
    await db.commit()
    return CourseOut(
        id=course.id,
        code=course.code,
        name=course.name,
        department=course.department,
        year=course.year,
        students=students,
    )


@router.delete("/academics/courses/{course_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_course(course_id: int, db: DbSession, staff: Staff) -> Response:
    course = await _course(db, course_id)
    audit.record(db, staff.profile.id, "course.deleted", "course", course.id, {"code": course.code})
    await db.delete(course)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/academics/courses/{course_id}/roster", response_model=list[RosterStudent])
async def roster(course_id: int, db: DbSession, staff: Staff) -> list[RosterStudent]:
    return await _roster(db, await _course(db, course_id))


# ------------------------------------------------------------------ attendance


@router.post(
    "/academics/courses/{course_id}/attendance",
    response_model=SessionOut,
    status_code=status.HTTP_201_CREATED,
)
async def take_attendance(
    course_id: int, body: AttendanceIn, db: DbSession, staff: Staff
) -> SessionOut:
    """Saves one class session; re-saving the same date + period replaces it."""
    course = await _course(db, course_id)
    if body.held_on > date.today():
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Attendance date is in the future"
        )
    students = [s.student_id for s in await _roster(db, course)]
    unknown = set(body.present) - set(students)
    if unknown:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Some students are not in this class"
        )
    session_id = (
        await db.execute(
            text(
                """
                insert into public.attendance_sessions (course_id, held_on, period, created_by)
                values (:c, :d, :p, :by)
                on conflict (course_id, held_on, period)
                do update set created_by = excluded.created_by
                returning id
                """
            ),
            {"c": course.id, "d": body.held_on, "p": body.period, "by": staff.profile.id},
        )
    ).scalar_one()
    await db.execute(
        text("delete from public.attendance_records where session_id = :s"), {"s": session_id}
    )
    present = set(body.present)
    if students:
        await db.execute(
            text(
                "insert into public.attendance_records (session_id, student_id, present) "
                "values (:s, :st, :p)"
            ),
            [{"s": session_id, "st": st, "p": st in present} for st in students],
        )
    await db.commit()
    return SessionOut(
        id=session_id,
        held_on=body.held_on,
        period=body.period,
        present=len(present),
        total=len(students),
    )


@router.get("/academics/courses/{course_id}/attendance", response_model=list[SessionOut])
async def sessions(course_id: int, db: DbSession, staff: Staff) -> list[SessionOut]:
    await _course(db, course_id)
    rows = await db.execute(
        text(
            """
            select s.id, s.held_on, s.period,
                   count(ar.*) filter (where ar.present) as present, count(ar.*) as total
            from public.attendance_sessions s
            left join public.attendance_records ar on ar.session_id = s.id
            where s.course_id = :c
            group by s.id order by s.held_on desc, s.period desc limit 100
            """
        ),
        {"c": course_id},
    )
    return [SessionOut(**r._mapping) for r in rows]


# ------------------------------------------------------------------ exams

_EXAMS = """
    select e.id, e.course_id, c.code as course_code, c.name as course_name, c.department, c.year,
           e.title, e.kind, e.max_marks::float as max_marks, e.exam_date, e.start_time,
           e.end_time, e.venue, e.published, e.results_published,
           (select count(*) from public.exam_marks m where m.exam_id = e.id) as marks_entered,
           (select round(avg(m.marks), 1)::float from public.exam_marks m
             where m.exam_id = e.id and not m.absent) as class_average
    from public.exams e join public.courses c on c.id = e.course_id
"""


async def _exam_out(db: AsyncSession, exam_id: int) -> ExamOut:
    row = (await db.execute(text(_EXAMS + " where e.id = :id"), {"id": exam_id})).one_or_none()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Exam not found")
    return ExamOut(**row._mapping)


@router.get("/academics/exams", response_model=list[ExamOut])
async def list_exams(db: DbSession, staff: Staff, course_id: int | None = None) -> list[ExamOut]:
    where = " where e.course_id = :c" if course_id else ""
    rows = await db.execute(
        text(_EXAMS + where + " order by e.exam_date, e.start_time nulls last"),
        {"c": course_id} if course_id else {},
    )
    return [ExamOut(**r._mapping) for r in rows]


@router.post("/academics/exams", response_model=ExamOut, status_code=status.HTTP_201_CREATED)
async def create_exam(body: ExamCreate, db: DbSession, staff: Staff) -> ExamOut:
    await _course(db, body.course_id)
    exam = Exam(**body.model_dump(), created_by=staff.profile.id)
    db.add(exam)
    await db.commit()
    return await _exam_out(db, exam.id)


def _when(exam: ExamOut) -> str:
    when = exam.exam_date.strftime("%a %d %b %Y")
    if exam.start_time:
        when += f", {exam.start_time.strftime('%I:%M %p').lstrip('0')}"
        if exam.end_time:
            when += f" to {exam.end_time.strftime('%I:%M %p').lstrip('0')}"
    return when + (f", {exam.venue}" if exam.venue else "")


@router.patch("/academics/exams/{exam_id}", response_model=ExamOut)
async def update_exam(exam_id: int, body: ExamUpdate, db: DbSession, staff: Staff) -> ExamOut:
    exam = await db.get(Exam, exam_id, with_for_update=True)
    if exam is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Exam not found")
    before = await _exam_out(db, exam_id)
    if body.results_published and not (body.published or exam.published):
        raise HTTPException(
            status.HTTP_409_CONFLICT, detail="Publish the exam timetable before its results"
        )
    notice = None
    if body.published is not None:
        exam.published = body.published
        if not body.published:
            exam.results_published = False
        elif not before.published:
            notice = Notice(
                title=f"Exam scheduled: {before.course_code} {before.title}",
                body=f"{before.course_name} – {before.title} on {_when(before)}. "
                f"Maximum marks {before.max_marks:g}.",
                kind=NoticeKind.exam,
            )
    if body.results_published is not None:
        exam.results_published = body.results_published
        if body.results_published and not before.results_published:
            notice = Notice(
                title=f"Results published: {before.course_code} {before.title}",
                body=f"Marks for {before.course_name} – {before.title} are now available "
                "in My academics → Marks.",
                kind=NoticeKind.exam,
            )
    if notice is not None:
        notice.department = before.department
        notice.year = before.year
        notice.exam_id = exam.id
        notice.created_by = staff.profile.id
        db.add(notice)
    await db.commit()
    return await _exam_out(db, exam_id)


@router.delete("/academics/exams/{exam_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_exam(exam_id: int, db: DbSession, staff: Staff) -> Response:
    exam = await db.get(Exam, exam_id)
    if exam is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Exam not found")
    await db.delete(exam)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/academics/exams/{exam_id}/marks", response_model=list[MarkRow])
async def exam_marks(exam_id: int, db: DbSession, staff: Staff) -> list[MarkRow]:
    exam = await db.get(Exam, exam_id)
    if exam is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Exam not found")
    course = await _course(db, exam.course_id)
    rows = await db.execute(
        text(
            f"""
            select p.id as student_id, p.display_name as name, u.email,
                   m.marks::float as marks, coalesce(m.absent, false) as absent
            from public.profiles p
            join auth.users u on u.id = p.id
            left join public.exam_marks m on m.exam_id = :exam and m.student_id = p.id
            where {_ROSTER_WHERE}
            order by p.display_name nulls last, u.email
            """
        ),
        {"exam": exam_id, "dept": course.department, "year": course.year},
    )
    return [MarkRow(**r._mapping) for r in rows]


@router.put("/academics/exams/{exam_id}/marks", response_model=ExamOut)
async def save_marks(exam_id: int, body: MarksIn, db: DbSession, staff: Staff) -> ExamOut:
    exam = await db.get(Exam, exam_id)
    if exam is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Exam not found")
    roster_ids = {s.student_id for s in await _roster(db, await _course(db, exam.course_id))}
    for e in body.entries:
        if e.student_id not in roster_ids:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Some students are not in this class"
            )
        if e.marks is not None and e.marks > exam.max_marks:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"Marks cannot be more than {exam.max_marks:g}",
            )
    keep = [e for e in body.entries if e.absent or e.marks is not None]
    clear = [e.student_id for e in body.entries if not e.absent and e.marks is None]
    if clear:
        await db.execute(
            text("delete from public.exam_marks where exam_id = :e and student_id = any(:ids)"),
            {"e": exam_id, "ids": clear},
        )
    if keep:
        await db.execute(
            text(
                """
                insert into public.exam_marks (exam_id, student_id, marks, absent)
                values (:e, :s, :m, :a)
                on conflict (exam_id, student_id) do update
                  set marks = excluded.marks, absent = excluded.absent, updated_at = now()
                """
            ),
            [
                {"e": exam_id, "s": e.student_id, "m": None if e.absent else e.marks, "a": e.absent}
                for e in keep
            ],
        )
    audit.record(db, staff.profile.id, "marks.saved", "exam", exam_id, {"entries": len(keep)})
    await db.commit()
    return await _exam_out(db, exam_id)


# ------------------------------------------------------------------ notices


@router.get("/academics/notices", response_model=list[NoticeOut])
async def list_notices(
    db: DbSession, staff: Staff, limit: Annotated[int, Query(ge=1, le=200)] = 50
) -> list[Notice]:
    return list(
        (await db.scalars(select(Notice).order_by(Notice.created_at.desc()).limit(limit))).all()
    )


@router.post("/academics/notices", response_model=NoticeOut, status_code=status.HTTP_201_CREATED)
async def create_notice(body: NoticeCreate, db: DbSession, staff: Staff) -> Notice:
    notice = Notice(**body.model_dump(), created_by=staff.profile.id)
    db.add(notice)
    await db.commit()
    await db.refresh(notice)
    return notice


@router.delete("/academics/notices/{notice_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_notice(notice_id: int, db: DbSession, staff: Staff) -> Response:
    await db.execute(delete(Notice).where(Notice.id == notice_id))
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ------------------------------------------------------------------ overview


@router.get("/academics/overview", response_model=Overview)
async def overview(db: DbSession, staff: Staff) -> Overview:
    stats = (
        await db.execute(
            text(
                """
                with per_student as (
                  select ar.student_id,
                         100.0 * count(*) filter (where ar.present) / count(*) as pct
                  from public.attendance_records ar group by ar.student_id
                )
                select
                  (select count(*) from public.profiles p where p.role = 'student'
                     and not exists (select 1 from public.signup_requests r
                                     where r.user_id = p.id and r.status <> 'approved'))
                    as students,
                  (select count(*) from public.courses) as courses,
                  (select round(100.0 * count(*) filter (where present) / nullif(count(*), 0), 1)
                     from public.attendance_records)::float as attendance_pct,
                  (select count(*) from per_student where pct < 75) as below_75
                """
            )
        )
    ).one()
    upcoming = await db.execute(
        text(_EXAMS + " where e.exam_date >= current_date order by e.exam_date limit 8")
    )
    notices = (await db.scalars(select(Notice).order_by(Notice.created_at.desc()).limit(5))).all()
    return Overview(
        **stats._mapping,
        upcoming_exams=[ExamOut(**r._mapping) for r in upcoming],
        recent_notices=[NoticeOut.model_validate(n) for n in notices],
    )


# ------------------------------------------------------------------ student view


# Notices for everyone, or for the student's department and/or year.
_FOR_CLASS = "(n.department is null or n.department = :dept) and (n.year is null or n.year = :year)"


async def academics_for(
    db: AsyncSession, p: Profile, *, staff_view: bool = False
) -> StudentAcademics:
    """One student's academics. staff_view also includes draft marks and
    unpublished exams (students never see those)."""
    dept = (p.department or "").strip().upper() or None
    params = {"me": p.id, "dept": dept, "year": p.year}
    attendance = await db.execute(
        text(
            """
            select c.id as course_id, c.code, c.name,
                   count(ar.*) filter (where ar.present) as attended, count(ar.*) as total
            from public.courses c
            left join public.attendance_sessions s on s.course_id = c.id
            left join public.attendance_records ar
              on ar.session_id = s.id and ar.student_id = :me
            where c.department = :dept and c.year = :year
            group by c.id order by c.code
            """
        ),
        params,
    )
    marks = await db.execute(
        text(
            f"""
            select e.id as exam_id, e.title, e.kind, c.code as course_code,
                   c.name as course_name, e.exam_date, e.max_marks::float as max_marks,
                   m.marks::float as marks, coalesce(m.absent, false) as absent,
                   (select round(avg(x.marks), 1)::float from public.exam_marks x
                     where x.exam_id = e.id and not x.absent) as class_average
            from public.exams e
            join public.courses c on c.id = e.course_id
            join public.exam_marks m on m.exam_id = e.id and m.student_id = :me
            where {"true" if staff_view else "e.results_published"}
            order by e.exam_date desc
            """
        ),
        params,
    )
    timetable = await db.execute(
        text(
            _EXAMS
            + f""" where {"true" if staff_view else "e.published"}
                  and c.department = :dept and c.year = :year
                  and e.exam_date >= current_date
                  order by e.exam_date, e.start_time nulls last"""
        ),
        params,
    )
    notices = await db.execute(
        text(
            "select n.id, n.title, n.body, n.kind, n.department, n.year, n.created_at "
            f"from public.notices n where {_FOR_CLASS} "
            "order by n.created_at desc limit 50"
        ),
        params,
    )
    return StudentAcademics(
        department=dept,
        year=p.year,
        attendance=[
            StudentCourseAttendance(**r._mapping, attendance_pct=_pct(r.attended, r.total))
            for r in attendance
        ],
        marks=[StudentMark(**r._mapping) for r in marks],
        timetable=[ExamOut(**r._mapping) for r in timetable],
        notices=[NoticeOut(**r._mapping) for r in notices],
    )


@router.get("/me/academics", response_model=StudentAcademics)
async def my_academics(db: DbSession, user: ConsentedStudent) -> StudentAcademics:
    return await academics_for(db, user.profile)
