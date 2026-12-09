"""Pure logic for Step 5: chunking, PII scrubbing, extractive replies, helpers."""

import io

import pytest
from pypdf import PdfWriter

from ai.chunking import MAX_CHUNK_CHARS, TARGET_CHARS, chunk_text, clean_text
from ai.llm import NO_LLM_SUPPORT, NO_MATCH, RetrievedDoc, extractive_reply
from ai.ocr import lines_to_text
from ai.prompts import ContextDoc, format_documents
from ai.scrub import scrub
from app.services.chat import cited_numbers, make_title
from app.services.kb import Extracted, KbInputError, extract_text


def test_clean_text_fixes_pdf_artifacts() -> None:
    raw = "Library  regu-\nlations\r\n\r\n\r\n\r\nFine:\tRs 2 per day\x00"
    assert clean_text(raw) == "Library regulations\n\nFine: Rs 2 per day"


def test_chunks_respect_size_and_overlap() -> None:
    paras = [f"Rule {i}. " + "Students must follow this rule carefully. " * 8 for i in range(30)]
    chunks = chunk_text("\n\n".join(paras))
    assert len(chunks) > 5
    assert all(len(c) <= MAX_CHUNK_CHARS for c in chunks)
    assert all(len(c) <= TARGET_CHARS + 400 for c in chunks[:-1])
    # Overlap: the start of each chunk repeats text from the end of the previous one.
    for prev, nxt in zip(chunks, chunks[1:], strict=False):
        assert nxt.split("\n\n")[0] in prev
    # Nothing lost.
    joined = " ".join(chunks)
    assert all(f"Rule {i}." in joined for i in range(30))


def test_giant_paragraph_is_split() -> None:
    chunks = chunk_text("word " * 3000)
    assert len(chunks) > 1 and all(len(c) <= MAX_CHUNK_CHARS for c in chunks)
    assert chunk_text("   \n\n ") == []


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("mail me at asha.k@mgits.ac.in", "mail me at [email]"),
        ("my number is +91 98470 12345 ok", "my number is [phone] ok"),
        ("call 9847012345", "call [phone]"),
        ("reg no MGP21CS045 here", "reg no [register-no] here"),
        ("aadhaar 1234 5678 9012", "aadhaar [id-number]"),
        ("library fine is Rs 50 after 14 days", "library fine is Rs 50 after 14 days"),
        ("exam on 12/03/2026 at 9:30", "exam on 12/03/2026 at 9:30"),
    ],
)
def test_scrub(text: str, expected: str) -> None:
    assert scrub(text) == expected


def _doc(n: int, content: str, sim: float) -> RetrievedDoc:
    return RetrievedDoc(ContextDoc(n, f"Doc {n}", "library", content), sim)


def test_extractive_reply_quotes_best_relevant_doc() -> None:
    reply = extractive_reply([_doc(1, "Books are lent for 14 days.\nFine Rs 2/day.", 0.8)])
    assert reply.startswith("Here is what the college document says [1]")
    assert "Books are lent for 14 days.\nFine Rs 2/day." in reply
    assert ">" not in reply
    assert extractive_reply([_doc(1, "unrelated", 0.2)]) == NO_MATCH
    assert extractive_reply([]) == NO_LLM_SUPPORT


def test_documents_block_and_helpers() -> None:
    block = format_documents([ContextDoc(1, "Library rules", "library", "Fine Rs 2")])
    assert '<document number="1" title="Library rules" category="library">' in block
    assert "No college documents" in format_documents([])
    assert cited_numbers("See [1] and [3][1]; not [x] or [123]") == {1, 3}
    assert make_title("  What   are the library\ntimings?  ") == "What are the library timings?"
    long = make_title("word " * 40)
    assert len(long) <= 61 and long.endswith("…")


def test_extract_text_rejects_bad_uploads() -> None:
    assert extract_text("rules.md", b"# Rules\nBe kind") == Extracted("# Rules\nBe kind", 0)
    with pytest.raises(KbInputError, match=r"\.pdf, \.txt or \.md"):
        extract_text("rules.docx", b"x")
    with pytest.raises(KbInputError, match="UTF-8"):
        extract_text("a.txt", b"\xff\xfe\xfa")
    with pytest.raises(KbInputError, match="10 MB"):
        extract_text("a.txt", b"x" * (10 * 1024 * 1024 + 1))
    with pytest.raises(KbInputError, match="Could not read"):
        extract_text("a.pdf", b"not a pdf")
    blank = io.BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    writer.write(blank)
    with pytest.raises(KbInputError, match="even with OCR"):
        extract_text("scan.pdf", blank.getvalue())


def scanned_pdf(lines: str) -> bytes:
    """An image-only PDF (no text layer), like a phone scan of a notice."""
    from PIL import Image, ImageDraw, ImageFont

    img = Image.new("RGB", (1240, 640), "white")
    ImageDraw.Draw(img).multiline_text(
        (60, 60), lines, fill="black", font=ImageFont.load_default(34), spacing=14
    )
    out = io.BytesIO()
    img.save(out, "PDF", resolution=150)
    return out.getvalue()


HOSTEL_SCAN = (
    "Hostel Rules\n\nStudents must return to the hostel\nby 9:00 pm on all days.\n\n"
    "Mess timings: breakfast 7:30 to 9:00 am."
)


def test_scanned_pdf_is_read_with_ocr() -> None:
    got = extract_text("hostel.pdf", scanned_pdf(HOSTEL_SCAN))
    assert got.ocr_pages == 1
    flat = " ".join(got.text.split())
    for phrase in ("Hostel Rules", "return to the hostel", "9:00 pm", "Mess timings"):
        assert phrase in flat, got.text


def test_lines_to_text_keeps_paragraphs() -> None:
    # (top, height, text): a big gap starts a new paragraph, a small one doesn't.
    lines = [(100, 20, "Rule 2"), (10, 20, "Rule 1"), (34, 20, "continued"), (124, 20, "end")]
    assert lines_to_text(lines) == "Rule 1\ncontinued\n\nRule 2\nend"
    assert lines_to_text([]) == ""
