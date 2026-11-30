from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, StringConstraints

from app.db.models import StaffRequestStatus

Text80 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]


class StaffRequestCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: Text80
    designation: Text80  # e.g. "Student counsellor", "Wellness coordinator"
    department: Text80 | None = None


class StaffRequestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    designation: str
    department: str | None
    status: StaffRequestStatus
    created_at: datetime
    decided_at: datetime | None


class AdminStaffRequestOut(StaffRequestOut):
    user_id: UUID
    email: str | None


class StaffRequestDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Literal[StaffRequestStatus.approved, StaffRequestStatus.rejected]
