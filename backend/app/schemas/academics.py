from datetime import date, datetime, time
from typing import Annotated
from uuid import UUID

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

from app.db.models import ExamKind, NoticeKind


def _upper(v: object) -> object:
    return v.strip().upper() if isinstance(v, str) else v


Department = Annotated[
    str, BeforeValidator(_upper), StringConstraints(pattern=r"^[A-Z0-9 &-]{1,20}$")
]
Code = Annotated[str, BeforeValidator(_upper), StringConstraints(pattern=r"^[A-Z0-9 -]{2,20}$")]
Year = Annotated[int, Field(ge=1, le=6)]
Text120 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]


# ------------------------------------------------------------------ courses


class CourseCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: Code
    name: Text120
    department: Department
    year: Year


class CourseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    code: str
    name: str
    department: str
    year: int
    students: int = 0
    sessions: int = 0
    attendance_pct: float | None = None


class RosterStudent(BaseModel):
    student_id: UUID
    name: str | None
    email: str | None
    attended: int
    total: int
    attendance_pct: float | None


class AttendanceIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    held_on: date
    period: Annotated[int, Field(ge=1, le=8)] = 1
    present: Annotated[list[UUID], Field(max_length=500)]


class SessionOut(BaseModel):
    id: int
    held_on: date
    period: int
    present: int
    total: int


# ------------------------------------------------------------------ exams


class ExamCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    course_id: int
    title: Text120
    kind: ExamKind = ExamKind.series_test
    max_marks: Annotated[float, Field(gt=0, le=1000)]
    exam_date: date
    start_time: time | None = None
    end_time: time | None = None
    venue: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)] | None
    ) = None

    @model_validator(mode="after")
    def times_in_order(self) -> "ExamCreate":
        if self.start_time and self.end_time and self.end_time <= self.start_time:
            raise ValueError("End time must be after start time")
        return self


class ExamUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    published: bool | None = None
    results_published: bool | None = None


class ExamOut(BaseModel):
    id: int
    course_id: int
    course_code: str
    course_name: str
    department: str
    year: int
    title: str
    kind: ExamKind
    max_marks: float
    exam_date: date
    start_time: time | None
    end_time: time | None
    venue: str | None
    published: bool
    results_published: bool
    marks_entered: int = 0
    class_average: float | None = None


class MarkRow(BaseModel):
    student_id: UUID
    name: str | None
    email: str | None
    marks: float | None
    absent: bool


class MarkIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    student_id: UUID
    marks: Annotated[float, Field(ge=0)] | None = None
    absent: bool = False


class MarksIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    entries: Annotated[list[MarkIn], Field(max_length=500)]


# ------------------------------------------------------------------ notices


class NoticeCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: Text120
    body: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]
    kind: NoticeKind = NoticeKind.general
    department: Department | None = None
    year: Year | None = None


class NoticeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    body: str
    kind: NoticeKind
    department: str | None
    year: int | None
    created_at: datetime


# ------------------------------------------------------------------ overview / student


class Overview(BaseModel):
    students: int
    courses: int
    attendance_pct: float | None
    below_75: int
    upcoming_exams: list[ExamOut]
    recent_notices: list[NoticeOut]


class StudentCourseAttendance(BaseModel):
    course_id: int
    code: str
    name: str
    attended: int
    total: int
    attendance_pct: float | None


class StudentMark(BaseModel):
    exam_id: int
    title: str
    kind: ExamKind
    course_code: str
    course_name: str
    exam_date: date
    max_marks: float
    marks: float | None
    absent: bool
    class_average: float | None


class StudentAcademics(BaseModel):
    department: str | None
    year: int | None
    attendance: list[StudentCourseAttendance]
    marks: list[StudentMark]
    timetable: list[ExamOut]
    notices: list[NoticeOut]
