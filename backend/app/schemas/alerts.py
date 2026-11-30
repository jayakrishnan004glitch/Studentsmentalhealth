from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from ai.scoring import Instrument
from app.db.models import AlertStatus, SafetySource, UserRole
from app.schemas.journal import DaySummary
from app.schemas.support import SupportOut

# ------------------------------------------------------------------ counsellor view


class AlertSummary(BaseModel):
    id: int
    status: AlertStatus
    # Counsellors see the pseudonym, not the student's name.
    pseudonym: str
    department: str | None
    year: int | None
    sources: list[SafetySource]
    categories: list[str]
    event_count: int
    created_at: datetime
    last_event_at: datetime
    acknowledged_at: datetime | None
    acknowledged_by_name: str | None
    resolved_at: datetime | None


class AlertEvent(BaseModel):
    source: SafetySource
    categories: list[str]
    created_at: datetime


class LatestScreening(BaseModel):
    instrument: Instrument
    short_name: str
    severity_label: str
    level: int
    max_level: int
    item9_flag: bool
    created_at: datetime


class StudentContact(BaseModel):
    """Only present when the student granted the counsellor_contact consent."""

    display_name: str | None
    email: str | None


class AlertDetail(AlertSummary):
    resolution_note: str | None
    resolved_by_name: str | None
    contact: StudentContact | None
    # Last 14 local days (IST). Averages only; journal text is never shown.
    mood_days: list[DaySummary]
    screenings: list[LatestScreening]
    events: list[AlertEvent]


Note = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]


class AlertUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal[AlertStatus.acknowledged, AlertStatus.resolved]
    note: Note | None = None


# ------------------------------------------------------------------ student SOS


class SosOut(BaseModel):
    support: SupportOut


# ------------------------------------------------------------------ admin users


class AdminUserOut(BaseModel):
    id: UUID
    email: str | None
    role: UserRole
    display_name: str | None
    pseudonym: str
    created_at: datetime


class RoleUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: UserRole


class AdminSubjectOut(BaseModel):
    id: int
    scheme: str
    code: str
    name: str
    link_count: int = Field(description="All links, including inactive ones")
