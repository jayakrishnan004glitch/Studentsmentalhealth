"""One chat turn: safety rules -> (crisis template | RAG retrieval -> LLM stream).

Order matters:
1. The student's message is stored and committed first.
2. ai.safety runs before anything else. A match sends the fixed URGENT reply,
   raises the counsellor alert and never calls the LLM.
3. Otherwise college documents are retrieved and the provider streams a
   reply from a PII-scrubbed copy of the conversation.
"""

import json
import re
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from ai.embeddings import Embedder
from ai.llm import UNAVAILABLE, LLMProvider, Turn
from ai.responses import URGENT
from ai.safety import check_text
from ai.scrub import scrub
from app.db.models import ChatMessage, ChatRole, ConsentKind, Conversation, SafetySource
from app.schemas.chat import ChatMessageOut, SourceOut
from app.schemas.support import SupportOut
from app.services import consents as consent_service
from app.services import kb as kb_service
from app.services import safety as safety_service

HISTORY_LIMIT = 12
TITLE_CHARS = 60
_CITATION = re.compile(r"\[(\d{1,2})\]")


async def has_ai_consent(db: AsyncSession, user_id: UUID, policy_version: str) -> bool:
    states = await consent_service.current_consents(db, user_id)
    return any(
        s.kind == ConsentKind.ai_processing and s.granted and s.policy_version == policy_version
        for s in states
    )


async def messages_in_last_hour(db: AsyncSession, user_id: UUID) -> int:
    since = datetime.now(UTC) - timedelta(hours=1)
    return (
        await db.execute(
            select(func.count())
            .select_from(ChatMessage)
            .join(Conversation, Conversation.id == ChatMessage.conversation_id)
            .where(
                Conversation.user_id == user_id,
                ChatMessage.role == ChatRole.user,
                ChatMessage.created_at >= since,
            )
        )
    ).scalar_one()


def make_title(text: str) -> str:
    one_line = " ".join(text.split())
    if len(one_line) <= TITLE_CHARS:
        return one_line
    return one_line[:TITLE_CHARS].rsplit(" ", 1)[0] + "…"


def cited_numbers(reply: str) -> set[int]:
    return {int(n) for n in _CITATION.findall(reply)}


def _sse(event: str, data: object) -> str:
    return f"event: {event}\ndata: {json.dumps(data, default=str)}\n\n"


async def _history(db: AsyncSession, conversation_id: int, before_id: int) -> list[Turn]:
    rows = (
        await db.scalars(
            select(ChatMessage)
            .where(ChatMessage.conversation_id == conversation_id, ChatMessage.id < before_id)
            .order_by(ChatMessage.id.desc())
            .limit(HISTORY_LIMIT)
        )
    ).all()
    turns: list[Turn] = []
    skip_reply = False
    for m in reversed(rows):
        # Crisis exchanges (flagged message + fixed reply) are not replayed.
        if m.role == ChatRole.user and m.flagged:
            skip_reply = True
            continue
        if m.role == ChatRole.assistant and skip_reply:
            skip_reply = False
            continue
        skip_reply = False
        turns.append(Turn(role=m.role.value, content=scrub(m.content)))
    return turns


def _out(m: ChatMessage) -> dict:
    return ChatMessageOut.model_validate(m).model_dump(mode="json")


async def stream_turn(
    sessionmaker: async_sessionmaker[AsyncSession],
    provider: LLMProvider,
    embedder: Embedder,
    *,
    user_id: UUID,
    conversation_id: int,
    text: str,
) -> AsyncIterator[str]:
    """Server-sent events: meta -> delta* -> done (or error)."""
    # Own session: the request-scoped one may close before the stream ends.
    async with sessionmaker() as db:
        conv = await db.get(Conversation, conversation_id)
        assert conv is not None and conv.user_id == user_id  # checked by the router
        user_msg = ChatMessage(conversation_id=conv.id, role=ChatRole.user, content=text)
        db.add(user_msg)
        await db.flush()

        safety = check_text(text)
        if safety.flagged:
            user_msg.flagged = True
            await safety_service.record_event(
                db, user_id, SafetySource.chat, user_msg.id, safety.categories
            )
        if conv.title == "New chat":
            conv.title = make_title(text)
        conv.last_message_at = datetime.now(UTC)
        await db.commit()
        await db.refresh(user_msg)
        yield _sse("meta", {"user_message": _out(user_msg), "title": conv.title})

        support = None
        sources: list[SourceOut] = []
        if safety.flagged:
            reply = f"{URGENT.title}. {URGENT.message}"
            support = SupportOut.of(URGENT).model_dump()
            yield _sse("delta", {"text": reply})
        else:
            history = await _history(db, conv.id, user_msg.id)
            # Short follow-ups ("and the fine?") retrieve better with context.
            last_user = next((t.content for t in reversed(history) if t.role == "user"), "")
            query = f"{last_user} {text}" if len(text) < 60 and last_user else text
            hits = await kb_service.search(db, embedder, query)
            docs = kb_service.to_context(hits)
            parts: list[str] = []
            try:
                async for fragment in provider.stream_reply(history, scrub(text), docs):
                    parts.append(fragment)
                    yield _sse("delta", {"text": fragment})
            except Exception:  # never leave the student with a broken stream
                parts.append(("\n\n" if parts else "") + UNAVAILABLE)
                yield _sse("delta", {"text": parts[-1]})
            reply = "".join(parts).strip() or UNAVAILABLE
            used = cited_numbers(reply)
            seen: set[int] = set()
            for i, h in enumerate(hits, start=1):
                if i in used and h.document_id not in seen:
                    seen.add(h.document_id)
                    sources.append(
                        SourceOut(
                            number=i,
                            document_id=h.document_id,
                            title=h.title,
                            category=h.category,
                            source_url=h.source_url,
                        )
                    )

        assistant = ChatMessage(
            conversation_id=conv.id,
            role=ChatRole.assistant,
            content=reply[:8000],
            sources=[s.model_dump(mode="json") for s in sources],
        )
        db.add(assistant)
        conv.last_message_at = datetime.now(UTC)
        await db.commit()
        await db.refresh(assistant)
        yield _sse("done", {"assistant_message": _out(assistant), "support": support})
