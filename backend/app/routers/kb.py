"""Knowledge base management for counsellors/coordinators and admins.

Uploaded documents are stored unverified; the chatbot only uses a document
after a counsellor or admin marks it verified.
"""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    Response,
    UploadFile,
    status,
)
from pydantic import TypeAdapter, ValidationError
from sqlalchemy import select
from sqlalchemy import text as sql
from starlette.concurrency import run_in_threadpool

from app.core.deps import CurrentUser, DbSession, require_roles
from app.db.models import KbCategory, KbDocument, UserRole
from app.schemas.chat import KbDocumentOut, KbDocumentText, KbDocumentUpdate, KbHitOut
from app.schemas.study import HttpsUrl
from app.services import audit
from app.services import kb as kb_service

router = APIRouter(prefix="/kb", tags=["knowledge base"])

Staff = Annotated[CurrentUser, Depends(require_roles(UserRole.counsellor, UserRole.admin))]
_https = TypeAdapter(HttpsUrl)


@router.get("/documents", response_model=list[KbDocumentOut])
async def list_documents(db: DbSession, staff: Staff) -> list[KbDocument]:
    return list(
        (
            await db.scalars(
                select(KbDocument).order_by(KbDocument.verified, KbDocument.created_at.desc())
            )
        ).all()
    )


@router.post("/documents", response_model=KbDocumentOut, status_code=status.HTTP_201_CREATED)
async def upload_document(
    request: Request,
    db: DbSession,
    staff: Staff,
    title: Annotated[str, Form(min_length=1, max_length=200)],
    category: Annotated[KbCategory, Form()],
    source_url: Annotated[str | None, Form(max_length=2048)] = None,
    text: Annotated[str | None, Form(max_length=400_000)] = None,
    file: Annotated[UploadFile | None, File()] = None,
) -> KbDocument:
    """Send either pasted `text` or a `file` (.pdf, .txt, .md), not both."""
    has_file = file is not None and bool(file.filename)
    if bool(text and text.strip()) == has_file:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Provide either text or a file"
        )
    url = None
    if source_url and source_url.strip():
        try:
            url = _https.validate_python(source_url)
        except ValidationError as exc:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Source URL must start with https://"
            ) from exc
    try:
        if has_file:
            assert file is not None
            data = await file.read(kb_service.MAX_UPLOAD_BYTES + 1)
            # OCR of scanned pages is CPU-bound: keep it off the event loop.
            extracted = await run_in_threadpool(kb_service.extract_text, file.filename or "", data)
        else:
            extracted = kb_service.Extracted(text or "")
        doc = await kb_service.ingest(
            db,
            request.app.state.embedder,
            title=title.strip(),
            category=category,
            source_url=url,
            raw_text=extracted.text,
            uploaded_by=staff.profile.id,
            ocr_pages=extracted.ocr_pages,
        )
    except kb_service.KbInputError as exc:
        await db.rollback()
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from None
    audit.record(
        db,
        staff.profile.id,
        "kb.uploaded",
        "kb_document",
        doc.id,
        {"chunks": doc.chunk_count, "ocr_pages": doc.ocr_pages},
    )
    await db.commit()
    await db.refresh(doc)
    return doc


async def _get(db: DbSession, document_id: int) -> KbDocument:
    doc = await db.get(KbDocument, document_id)
    if doc is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Document not found")
    return doc


@router.get("/documents/{document_id}/text", response_model=KbDocumentText)
async def document_text(document_id: int, db: DbSession, staff: Staff) -> KbDocumentText:
    """The text as stored, so staff can proofread (especially OCR) before verifying."""
    doc = await _get(db, document_id)
    passages = (
        await db.execute(
            sql("select content from public.kb_chunks where document_id = :d order by ord"),
            {"d": document_id},
        )
    ).scalars()
    return KbDocumentText(
        id=doc.id, title=doc.title, ocr_pages=doc.ocr_pages, text="\n\n---\n\n".join(passages)
    )


@router.patch("/documents/{document_id}", response_model=KbDocumentOut)
async def update_document(
    document_id: int, body: KbDocumentUpdate, db: DbSession, staff: Staff
) -> KbDocument:
    doc = await _get(db, document_id)
    changes = body.model_dump(exclude_unset=True, exclude_none=True)
    if "verified" in changes and changes["verified"] != doc.verified:
        doc.verified = changes["verified"]
        doc.verified_by = staff.profile.id if doc.verified else None
        doc.verified_at = datetime.now(UTC) if doc.verified else None
        audit.record(
            db,
            staff.profile.id,
            "kb.verified" if doc.verified else "kb.unverified",
            "kb_document",
            doc.id,
        )
    for field in ("title", "category"):
        if field in changes:
            setattr(doc, field, changes[field])
    await db.commit()
    await db.refresh(doc)
    return doc


@router.delete("/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(document_id: int, db: DbSession, staff: Staff) -> Response:
    doc = await _get(db, document_id)
    audit.record(db, staff.profile.id, "kb.deleted", "kb_document", doc.id, {"title": doc.title})
    await db.delete(doc)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/search", response_model=list[KbHitOut])
async def try_search(
    request: Request,
    db: DbSession,
    staff: Staff,
    q: Annotated[str, Query(min_length=2, max_length=300)],
) -> list[KbHitOut]:
    """What the chatbot would retrieve for a question (verified documents only)."""
    hits = await kb_service.search(db, request.app.state.embedder, q)
    return [
        KbHitOut(
            document_id=h.document_id,
            title=h.title,
            category=h.category,
            content=h.content,
            similarity=round(h.similarity, 3),
        )
        for h in hits
    ]
