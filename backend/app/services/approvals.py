"""Student sign-up approval (demo flow without email verification)."""

from typing import Literal
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import SignupRequest

Approval = Literal["approved", "pending", "rejected"]


async def approval_status(db: AsyncSession, user_id: UUID) -> Approval:
    """No request row means the account predates approvals: approved."""
    req = await db.get(SignupRequest, user_id)
    return "approved" if req is None else req.status.value
