"""College knowledge base: text extraction, ingestion (chunk + embed) and
hybrid retrieval through public.match_kb_chunks()."""

import io
from dataclasses import dataclass
from uuid import UUID

from pypdf import PdfReader
from pypdf.errors import PdfReadError
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from ai import ocr
from ai.chunking import chunk_text, clean_text
from ai.embeddings import Embedder, to_pgvector
from ai.llm import RetrievedDoc
from ai.prompts import ContextDoc
from app.db.models import KbCategory, KbDocument

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_TEXT_CHARS = 400_000  # ~ a 150-page handbook
MAX_CHUNKS = 600
TOP_K = 5
MAX_OCR_PAGES = 60  # OCR takes ~1-2 s per page on a CPU
# A page with fewer readable characters than this is treated as a scan.
MIN_PAGE_CHARS = 25


class KbInputError(ValueError):
    """Bad upload: unreadable file, no text, or too large."""


@dataclass(frozen=True)
class Extracted:
    text: str
    ocr_pages: int = 0  # pages read with OCR (need proofreading)


def _pdf(data: bytes) -> Extracted:
    try:
        reader = PdfReader(io.BytesIO(data))
        pages = [page.extract_text() or "" for page in reader.pages]
    except (PdfReadError, ValueError, KeyError) as exc:
        raise KbInputError("Could not read this PDF") from exc
    scanned = [i for i, p in enumerate(pages) if len("".join(p.split())) < MIN_PAGE_CHARS]
    if len(scanned) > MAX_OCR_PAGES:
        raise KbInputError(
            f"This PDF has {len(scanned)} scanned pages; the limit is {MAX_OCR_PAGES}. "
            "Split it into smaller files."
        )
    if scanned:
        try:
            read = ocr.ocr_pdf_pages(data, scanned)
        except Exception as exc:  # pdfium/OCR failures on odd files
            raise KbInputError("Could not read the scanned pages of this PDF") from exc
        for i, page_text in read.items():
            pages[i] = page_text
    text_ = "\n\n".join(p for p in pages if p.strip())
    if not text_.strip():
        raise KbInputError(
            "No text could be read from this PDF, even with OCR. "
            "Check the scan is clear, or paste the text instead."
        )
    ocr_pages = sum(1 for i in scanned if pages[i].strip())
    return Extracted(text_, ocr_pages)


def extract_text(filename: str, data: bytes) -> Extracted:
    """CPU-bound for scanned PDFs (OCR): call from a worker thread."""
    if len(data) > MAX_UPLOAD_BYTES:
        raise KbInputError("File is larger than 10 MB")
    name = filename.lower()
    if name.endswith(".pdf"):
        return _pdf(data)
    if name.endswith((".txt", ".md")):
        try:
            return Extracted(data.decode("utf-8-sig"))
        except UnicodeDecodeError as exc:
            raise KbInputError("Text files must be UTF-8") from exc
    raise KbInputError("Upload a .pdf, .txt or .md file")


_INSERT_CHUNK = text(
    """
    insert into public.kb_chunks (document_id, ord, content, embedding)
    values (:document_id, :ord, :content, cast(:embedding as extensions.vector))
    """
)


async def ingest(
    db: AsyncSession,
    embedder: Embedder,
    *,
    title: str,
    category: KbCategory,
    source_url: str | None,
    raw_text: str,
    uploaded_by: UUID,
    ocr_pages: int = 0,
) -> KbDocument:
    """Chunks + embeds the text and stores it unverified. Caller commits."""
    cleaned = clean_text(raw_text)
    if not cleaned:
        raise KbInputError("The document has no text")
    if len(cleaned) > MAX_TEXT_CHARS:
        raise KbInputError("The document is too long; split it into parts (max ~150 pages)")
    chunks = chunk_text(cleaned)
    if len(chunks) > MAX_CHUNKS:
        raise KbInputError("The document is too long; split it into parts")

    # Embedding is CPU-bound: keep it off the event loop.
    vectors = await run_in_threadpool(embedder.embed_documents, chunks)

    doc = KbDocument(
        title=title,
        category=category,
        source_url=source_url,
        char_count=len(cleaned),
        chunk_count=len(chunks),
        ocr_pages=ocr_pages,
        uploaded_by=uploaded_by,
    )
    db.add(doc)
    await db.flush()
    await db.execute(
        _INSERT_CHUNK,
        [
            {"document_id": doc.id, "ord": i, "content": c, "embedding": to_pgvector(v)}
            for i, (c, v) in enumerate(zip(chunks, vectors, strict=True))
        ],
    )
    return doc


_MATCH = text(
    """
    select chunk_id, document_id, title, category, source_url, content, similarity
    from public.match_kb_chunks(cast(:embedding as extensions.vector), :query, :k)
    """
)


@dataclass(frozen=True)
class Hit:
    document_id: int
    title: str
    category: str
    source_url: str | None
    content: str
    similarity: float


async def search(db: AsyncSession, embedder: Embedder, query: str, k: int = TOP_K) -> list[Hit]:
    vector = await run_in_threadpool(embedder.embed_query, query)
    rows = await db.execute(_MATCH, {"embedding": to_pgvector(vector), "query": query, "k": k})
    return [
        Hit(
            document_id=r.document_id,
            title=r.title,
            category=r.category,
            source_url=r.source_url,
            content=r.content,
            similarity=float(r.similarity),
        )
        for r in rows
    ]


def to_context(hits: list[Hit]) -> list[RetrievedDoc]:
    """Numbers the hits [1]..[n] for citation, in rank order."""
    return [
        RetrievedDoc(
            doc=ContextDoc(number=i, title=h.title, category=h.category, content=h.content),
            similarity=h.similarity,
        )
        for i, h in enumerate(hits, start=1)
    ]
