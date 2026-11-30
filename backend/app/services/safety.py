"""Records safety-rule hits and SOS presses, and turns them into counsellor alerts.

Every event attaches to the student's single unresolved alert (or opens a new
one), so counsellors see one row per student with an event count rather than
a flood. A new event on an acknowledged alert re-opens it: something happened
after the counsellor last looked.
"""

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import SafetyEvent, SafetySource

SOS_CATEGORY = "student_request"

_UPSERT_ALERT = text(
    """
    insert into public.alerts as a (student_id, sources, categories)
    values (:student_id, array[cast(:source as public.safety_source)], cast(:categories as text[]))
    on conflict (student_id) where status <> 'resolved' do update set
      status = 'open',
      sources = (
        select array_agg(distinct s order by s) from unnest(a.sources || excluded.sources) s
      ),
      categories = (
        select coalesce(array_agg(distinct c order by c), '{}')
        from unnest(a.categories || excluded.categories) c
      ),
      event_count = a.event_count + 1,
      last_event_at = now()
    returning id
    """
)


async def record_event(
    db: AsyncSession,
    user_id: UUID,
    source: SafetySource,
    source_id: int | None,
    categories: list[str] | tuple[str, ...],
) -> SafetyEvent:
    """Stores the event and raises/updates the alert. The caller commits, so the
    entry, the event and the alert land in one transaction."""
    alert_id = (
        await db.execute(
            _UPSERT_ALERT,
            {"student_id": user_id, "source": source.value, "categories": list(categories)},
        )
    ).scalar_one()
    event = SafetyEvent(
        user_id=user_id,
        source=source,
        source_id=source_id,
        categories=list(categories),
        alert_id=alert_id,
    )
    db.add(event)
    await db.flush()
    return event
