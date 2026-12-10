"""SQLAlchemy models that MIRROR tables created by supabase/migrations.

The schema is owned by the SQL migrations (Supabase CLI). Never call
Base.metadata.create_all() against Supabase.
"""

import enum
from datetime import date, datetime, time
from uuid import UUID

from sqlalchemy import (
    ARRAY,
    BigInteger,
    Boolean,
    Date,
    DateTime,
    Enum,
    FetchedValue,
    ForeignKey,
    Numeric,
    SmallInteger,
    Text,
    Time,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from ai.scoring import Instrument


class Base(DeclarativeBase):
    pass


class UserRole(enum.StrEnum):
    student = "student"
    counsellor = "counsellor"
    admin = "admin"


class ConsentKind(enum.StrEnum):
    terms = "terms"
    ai_processing = "ai_processing"
    camera = "camera"
    microphone = "microphone"
    counsellor_contact = "counsellor_contact"


def _pg_enum(cls: type[enum.Enum], name: str) -> Enum:
    return Enum(
        cls,
        name=name,
        schema="public",
        create_type=False,
        values_callable=lambda e: [m.value for m in e],
    )


class Profile(Base):
    __tablename__ = "profiles"
    __table_args__ = {"schema": "public"}

    id: Mapped[UUID] = mapped_column(primary_key=True)
    role: Mapped[UserRole] = mapped_column(
        _pg_enum(UserRole, "user_role"), server_default=FetchedValue()
    )
    display_name: Mapped[str | None] = mapped_column(Text)
    department: Mapped[str | None] = mapped_column(Text)
    year: Mapped[int | None] = mapped_column(SmallInteger)
    # KTU study profile: decides which subjects the student sees.
    ktu_scheme: Mapped[str | None] = mapped_column(ForeignKey("public.ktu_schemes.code"))
    branch: Mapped[str | None] = mapped_column(ForeignKey("public.ktu_branches.code"))
    semester: Mapped[int | None] = mapped_column(SmallInteger)
    pseudonym: Mapped[str] = mapped_column(Text, server_default=FetchedValue())
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=FetchedValue()
    )
    # Set by the profiles_set_updated_at trigger.
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=FetchedValue(), server_onupdate=FetchedValue()
    )


class StudyLinkKind(enum.StrEnum):
    notes = "notes"
    question_paper = "question_paper"
    syllabus = "syllabus"
    video = "video"
    textbook = "textbook"
    other = "other"


class KtuScheme(Base):
    __tablename__ = "ktu_schemes"
    __table_args__ = {"schema": "public"}

    code: Mapped[str] = mapped_column(Text, primary_key=True)
    name: Mapped[str] = mapped_column(Text)


class KtuBranch(Base):
    __tablename__ = "ktu_branches"
    __table_args__ = {"schema": "public"}

    code: Mapped[str] = mapped_column(Text, primary_key=True)
    name: Mapped[str] = mapped_column(Text)


class KtuSubject(Base):
    __tablename__ = "ktu_subjects"
    __table_args__ = {"schema": "public"}

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    scheme: Mapped[str] = mapped_column(ForeignKey("public.ktu_schemes.code"))
    code: Mapped[str] = mapped_column(Text)
    name: Mapped[str] = mapped_column(Text)


class KtuSubjectOffering(Base):
    __tablename__ = "ktu_subject_offerings"
    __table_args__ = {"schema": "public"}

    subject_id: Mapped[int] = mapped_column(ForeignKey("public.ktu_subjects.id"), primary_key=True)
    branch: Mapped[str] = mapped_column(ForeignKey("public.ktu_branches.code"), primary_key=True)
    semester: Mapped[int] = mapped_column(SmallInteger, primary_key=True)


class StudyLink(Base):
    __tablename__ = "study_links"
    __table_args__ = {"schema": "public"}

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    subject_id: Mapped[int] = mapped_column(ForeignKey("public.ktu_subjects.id"))
    module: Mapped[int | None] = mapped_column(SmallInteger)
    kind: Mapped[StudyLinkKind] = mapped_column(_pg_enum(StudyLinkKind, "study_link_kind"))
    title: Mapped[str] = mapped_column(Text)
    url: Mapped[str] = mapped_column(Text)
    source_name: Mapped[str | None] = mapped_column(Text)
    active: Mapped[bool] = mapped_column(Boolean, server_default=FetchedValue())
    created_by: Mapped[UUID | None] = mapped_column(ForeignKey("public.profiles.id"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=FetchedValue()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=FetchedValue(), server_onupdate=FetchedValue()
    )


class MoodLog(Base):
    __tablename__ = "mood_logs"
    __table_args__ = {"schema": "public"}

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("public.profiles.id"))
    mood_score: Mapped[int] = mapped_column(SmallInteger)
    sleep_hours: Mapped[float | None] = mapped_column(Numeric(3, 1, asdecimal=False))
    energy: Mapped[int | None] = mapped_column(SmallInteger)
    tags: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default=FetchedValue())
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=FetchedValue()
    )


class Consent(Base):
    __tablename__ = "consents"
    __table_args__ = {"schema": "public"}

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("public.profiles.id"))
    kind: Mapped[ConsentKind] = mapped_column(_pg_enum(ConsentKind, "consent_kind"))
    granted: Mapped[bool] = mapped_column(Boolean)
    policy_version: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=FetchedValue()
    )


class SafetySource(enum.StrEnum):
    journal = "journal"
    questionnaire = "questionnaire"
    chat = "chat"
    sos = "sos"


class QuestionnaireResult(Base):
    __tablename__ = "questionnaire_results"
    __table_args__ = {"schema": "public"}

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("public.profiles.id"))
    instrument: Mapped[Instrument] = mapped_column(_pg_enum(Instrument, "questionnaire_instrument"))
    answers: Mapped[list[int]] = mapped_column(ARRAY(SmallInteger))
    score: Mapped[dict] = mapped_column(JSONB)
    severity: Mapped[str] = mapped_column(Text)
    level: Mapped[int] = mapped_column(SmallInteger)
    item9_flag: Mapped[bool] = mapped_column(Boolean)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=FetchedValue()
    )


class SafetyEvent(Base):
    __tablename__ = "safety_events"
    __table_args__ = {"schema": "public"}

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("public.profiles.id"))
    source: Mapped[SafetySource] = mapped_column(_pg_enum(SafetySource, "safety_source"))
    source_id: Mapped[int | None] = mapped_column(BigInteger)
    categories: Mapped[list[str]] = mapped_column(ARRAY(Text))
    alert_id: Mapped[int | None] = mapped_column(ForeignKey("public.alerts.id"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=FetchedValue()
    )


class AlertStatus(enum.StrEnum):
    open = "open"
    acknowledged = "acknowledged"
    resolved = "resolved"


class Alert(Base):
    __tablename__ = "alerts"
    __table_args__ = {"schema": "public"}

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    student_id: Mapped[UUID] = mapped_column(ForeignKey("public.profiles.id"))
    status: Mapped[AlertStatus] = mapped_column(
        _pg_enum(AlertStatus, "alert_status"), server_default=FetchedValue()
    )
    sources: Mapped[list[SafetySource]] = mapped_column(
        ARRAY(_pg_enum(SafetySource, "safety_source"))
    )
    categories: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default=FetchedValue())
    event_count: Mapped[int] = mapped_column(server_default=FetchedValue())
    last_event_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=FetchedValue()
    )
    acknowledged_by: Mapped[UUID | None] = mapped_column(ForeignKey("public.profiles.id"))
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resolved_by: Mapped[UUID | None] = mapped_column(ForeignKey("public.profiles.id"))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resolution_note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=FetchedValue()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=FetchedValue(), server_onupdate=FetchedValue()
    )


class AuditLog(Base):
    __tablename__ = "audit_log"
    __table_args__ = {"schema": "public"}

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    actor_id: Mapped[UUID | None] = mapped_column(ForeignKey("public.profiles.id"))
    action: Mapped[str] = mapped_column(Text)
    target_type: Mapped[str] = mapped_column(Text)
    target_id: Mapped[str] = mapped_column(Text)
    detail: Mapped[dict] = mapped_column(JSONB, server_default=FetchedValue())
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=FetchedValue()
    )


class StaffRequestStatus(enum.StrEnum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"


class StaffRequest(Base):
    """A coordinator (counsellor) access request from the web portal sign-up."""

    __tablename__ = "staff_requests"
    __table_args__ = {"schema": "public"}

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("public.profiles.id"))
    full_name: Mapped[str] = mapped_column(Text)
    designation: Mapped[str] = mapped_column(Text)
    department: Mapped[str | None] = mapped_column(Text)
    status: Mapped[StaffRequestStatus] = mapped_column(
        _pg_enum(StaffRequestStatus, "staff_request_status"), server_default=FetchedValue()
    )
    decided_by: Mapped[UUID | None] = mapped_column(ForeignKey("public.profiles.id"))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=FetchedValue()
    )


class KbCategory(enum.StrEnum):
    rules = "rules"
    academics = "academics"
    exams = "exams"
    library = "library"
    hostel = "hostel"
    facilities = "facilities"
    scholarships = "scholarships"
    wellbeing = "wellbeing"
    other = "other"


class KbDocument(Base):
    """A college document in the RAG knowledge base (chunks live in kb_chunks,
    written with raw SQL because of the vector column)."""

    __tablename__ = "kb_documents"
    __table_args__ = {"schema": "public"}

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    title: Mapped[str] = mapped_column(Text)
    category: Mapped[KbCategory] = mapped_column(_pg_enum(KbCategory, "kb_category"))
    source_url: Mapped[str | None] = mapped_column(Text)
    char_count: Mapped[int] = mapped_column(server_default=FetchedValue())
    chunk_count: Mapped[int] = mapped_column(server_default=FetchedValue())
    ocr_pages: Mapped[int] = mapped_column(server_default=FetchedValue())
    verified: Mapped[bool] = mapped_column(Boolean, server_default=FetchedValue())
    verified_by: Mapped[UUID | None] = mapped_column(ForeignKey("public.profiles.id"))
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    uploaded_by: Mapped[UUID | None] = mapped_column(ForeignKey("public.profiles.id"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=FetchedValue()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=FetchedValue(), server_onupdate=FetchedValue()
    )


class ChatRole(enum.StrEnum):
    user = "user"
    assistant = "assistant"


class Conversation(Base):
    __tablename__ = "conversations"
    __table_args__ = {"schema": "public"}

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("public.profiles.id"))
    title: Mapped[str] = mapped_column(Text, server_default=FetchedValue())
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=FetchedValue()
    )
    last_message_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=FetchedValue()
    )


class ChatMessage(Base):
    __tablename__ = "chat_messages"
    __table_args__ = {"schema": "public"}

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    conversation_id: Mapped[int] = mapped_column(ForeignKey("public.conversations.id"))
    role: Mapped[ChatRole] = mapped_column(_pg_enum(ChatRole, "chat_role"))
    content: Mapped[str] = mapped_column(Text)
    sources: Mapped[list] = mapped_column(JSONB, server_default=FetchedValue())
    flagged: Mapped[bool] = mapped_column(Boolean, server_default=FetchedValue())
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=FetchedValue()
    )


class SignupRequest(Base):
    """Pending approval of a new student account (no row = approved)."""

    __tablename__ = "signup_requests"
    __table_args__ = {"schema": "public"}

    user_id: Mapped[UUID] = mapped_column(ForeignKey("public.profiles.id"), primary_key=True)
    status: Mapped[StaffRequestStatus] = mapped_column(
        _pg_enum(StaffRequestStatus, "staff_request_status"), server_default=FetchedValue()
    )
    decided_by: Mapped[UUID | None] = mapped_column(ForeignKey("public.profiles.id"))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=FetchedValue()
    )


# ------------------------------------------------------------------ academics


class ExamKind(enum.StrEnum):
    series_test = "series_test"
    internal = "internal"
    assignment = "assignment"
    lab = "lab"
    end_semester = "end_semester"
    other = "other"


class NoticeKind(enum.StrEnum):
    general = "general"
    exam = "exam"
    event = "event"
    urgent = "urgent"


class Course(Base):
    __tablename__ = "courses"
    __table_args__ = {"schema": "public"}

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    code: Mapped[str] = mapped_column(Text)
    name: Mapped[str] = mapped_column(Text)
    department: Mapped[str] = mapped_column(Text)
    year: Mapped[int] = mapped_column(SmallInteger)
    created_by: Mapped[UUID | None] = mapped_column(ForeignKey("public.profiles.id"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=FetchedValue()
    )


class Exam(Base):
    __tablename__ = "exams"
    __table_args__ = {"schema": "public"}

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("public.courses.id"))
    title: Mapped[str] = mapped_column(Text)
    kind: Mapped[ExamKind] = mapped_column(_pg_enum(ExamKind, "exam_kind"))
    max_marks: Mapped[float] = mapped_column(Numeric(6, 2, asdecimal=False))
    exam_date: Mapped[date] = mapped_column(Date)
    start_time: Mapped[time | None] = mapped_column(Time)
    end_time: Mapped[time | None] = mapped_column(Time)
    venue: Mapped[str | None] = mapped_column(Text)
    published: Mapped[bool] = mapped_column(Boolean, server_default=FetchedValue())
    results_published: Mapped[bool] = mapped_column(Boolean, server_default=FetchedValue())
    created_by: Mapped[UUID | None] = mapped_column(ForeignKey("public.profiles.id"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=FetchedValue()
    )


class Notice(Base):
    __tablename__ = "notices"
    __table_args__ = {"schema": "public"}

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    title: Mapped[str] = mapped_column(Text)
    body: Mapped[str] = mapped_column(Text)
    kind: Mapped[NoticeKind] = mapped_column(_pg_enum(NoticeKind, "notice_kind"))
    department: Mapped[str | None] = mapped_column(Text)
    year: Mapped[int | None] = mapped_column(SmallInteger)
    exam_id: Mapped[int | None] = mapped_column(ForeignKey("public.exams.id"))
    created_by: Mapped[UUID | None] = mapped_column(ForeignKey("public.profiles.id"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=FetchedValue()
    )


class DmThread(Base):
    """A student's conversation with the coordinator team."""

    __tablename__ = "dm_threads"
    __table_args__ = {"schema": "public"}

    student_id: Mapped[UUID] = mapped_column(ForeignKey("public.profiles.id"), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=FetchedValue()
    )
    last_message_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=FetchedValue()
    )
    student_last_read_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=FetchedValue()
    )
    staff_last_read_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=FetchedValue()
    )


class DmMessage(Base):
    __tablename__ = "dm_messages"
    __table_args__ = {"schema": "public"}

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    student_id: Mapped[UUID] = mapped_column(ForeignKey("public.dm_threads.student_id"))
    sender_id: Mapped[UUID | None] = mapped_column(ForeignKey("public.profiles.id"))
    from_staff: Mapped[bool] = mapped_column(Boolean)
    body: Mapped[str] = mapped_column(Text)
    flagged: Mapped[bool] = mapped_column(Boolean, server_default=FetchedValue())
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=FetchedValue()
    )
