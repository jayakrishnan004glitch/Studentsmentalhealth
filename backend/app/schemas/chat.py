from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.db.models import ChatRole, KbCategory

MessageText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)
]


class ChatStatus(BaseModel):
    # Chat sends messages to an AI provider: needs the ai_processing consent.
    ai_consent: bool
    # "extractive": no AI provider configured; answers quote college documents.
    provider: Literal["claude", "extractive"]
    policy_version: str


class ConversationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    created_at: datetime
    last_message_at: datetime


class SourceOut(BaseModel):
    number: int  # the [n] used in the reply text
    document_id: int
    title: str
    category: KbCategory
    source_url: str | None


class ChatMessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    role: ChatRole
    content: str
    sources: list[SourceOut]
    flagged: bool
    created_at: datetime


class MessageIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    content: MessageText


# ------------------------------------------------------------------ knowledge base


class KbDocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    category: KbCategory
    source_url: str | None
    char_count: int
    chunk_count: int
    # >0: text was read from scanned pages by OCR; proofread before verifying
    ocr_pages: int
    verified: bool
    verified_at: datetime | None
    created_at: datetime


Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class KbDocumentUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    verified: bool | None = None
    title: Title | None = None
    category: KbCategory | None = None


class KbDocumentText(BaseModel):
    id: int
    title: str
    ocr_pages: int
    text: str  # the stored passages in order (overlaps included)


class KbHitOut(BaseModel):
    document_id: int
    title: str
    category: KbCategory
    content: str
    similarity: float = Field(description="Cosine similarity, 0..1")
