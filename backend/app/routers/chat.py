from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Request, Response, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select

from app.core.deps import AppSettings, ConsentedStudent, DbSession
from app.db.models import ChatMessage, Conversation
from app.schemas.chat import ChatMessageOut, ChatStatus, ConversationOut, MessageIn
from app.services import chat as chat_service

router = APIRouter(prefix="/chat", tags=["chat"])

CONSENT_REQUIRED = "Turn on AI chat in your privacy settings first"


@router.get("/status", response_model=ChatStatus)
async def chat_status(
    request: Request, db: DbSession, user: ConsentedStudent, settings: AppSettings
) -> ChatStatus:
    return ChatStatus(
        ai_consent=await chat_service.has_ai_consent(
            db, user.profile.id, settings.current_policy_version
        ),
        provider=request.app.state.llm.name,
        policy_version=settings.current_policy_version,
    )


@router.get("/conversations", response_model=list[ConversationOut])
async def list_conversations(
    db: DbSession, user: ConsentedStudent, limit: Annotated[int, Query(ge=1, le=100)] = 30
) -> list[Conversation]:
    return list(
        (
            await db.scalars(
                select(Conversation)
                .where(Conversation.user_id == user.profile.id)
                .order_by(Conversation.last_message_at.desc(), Conversation.id.desc())
                .limit(limit)
            )
        ).all()
    )


@router.post("/conversations", response_model=ConversationOut, status_code=status.HTTP_201_CREATED)
async def create_conversation(db: DbSession, user: ConsentedStudent) -> Conversation:
    conv = Conversation(user_id=user.profile.id)
    db.add(conv)
    await db.commit()
    await db.refresh(conv)
    return conv


async def _own(db: DbSession, user: ConsentedStudent, conversation_id: int) -> Conversation:
    conv = await db.get(Conversation, conversation_id)
    if conv is None or conv.user_id != user.profile.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Conversation not found")
    return conv


@router.delete("/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_conversation(
    conversation_id: int, db: DbSession, user: ConsentedStudent
) -> Response:
    """Deletes the chat and its messages (safety events and alerts are kept)."""
    await db.delete(await _own(db, user, conversation_id))
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/conversations/{conversation_id}/messages", response_model=list[ChatMessageOut])
async def list_messages(
    conversation_id: int, db: DbSession, user: ConsentedStudent
) -> list[ChatMessage]:
    await _own(db, user, conversation_id)
    return list(
        (
            await db.scalars(
                select(ChatMessage)
                .where(ChatMessage.conversation_id == conversation_id)
                .order_by(ChatMessage.id)
                .limit(500)
            )
        ).all()
    )


@router.post("/conversations/{conversation_id}/messages")
async def send_message(
    conversation_id: int,
    body: MessageIn,
    request: Request,
    db: DbSession,
    user: ConsentedStudent,
    settings: AppSettings,
) -> StreamingResponse:
    """Streams the reply as server-sent events: `meta`, then `delta`s, then `done`."""
    await _own(db, user, conversation_id)
    if not await chat_service.has_ai_consent(db, user.profile.id, settings.current_policy_version):
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail=CONSENT_REQUIRED)
    if await chat_service.messages_in_last_hour(db, user.profile.id) >= (
        settings.chat_messages_per_hour
    ):
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            detail="You've sent a lot of messages. Please take a short break and try again soon.",
        )
    state = request.app.state
    return StreamingResponse(
        chat_service.stream_turn(
            state.sessionmaker,
            state.llm,
            state.embedder,
            user_id=user.profile.id,
            conversation_id=conversation_id,
            text=body.content,
        ),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
