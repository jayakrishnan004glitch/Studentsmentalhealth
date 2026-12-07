"""Splits college documents into overlapping, paragraph-aware chunks for RAG.

~1200 characters is roughly 250-300 English tokens: small enough that a
retrieved chunk is about one rule or one topic, large enough to keep a rule's
conditions together. Overlap keeps a sentence that straddles a boundary
findable from both sides.
"""

import re
import unicodedata

TARGET_CHARS = 1200
OVERLAP_CHARS = 200
MAX_CHUNK_CHARS = 2000  # hard cap per chunk (DB allows 4000)


def clean_text(text: str) -> str:
    """Normalises extracted text: unicode, whitespace, PDF hyphenation."""
    text = unicodedata.normalize("NFKC", text).replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("\x00", "")
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)  # "regu-\nlation" -> "regulation"
    text = re.sub(r"[ \t\f\v]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _paragraphs(text: str) -> list[str]:
    paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    out: list[str] = []
    for p in paras:
        if len(p) <= MAX_CHUNK_CHARS:
            out.append(p)
            continue
        # Very long paragraph: split on sentence ends, then hard-wrap.
        sentences = re.split(r"(?<=[.!?;:])\s+", p)
        buf = ""
        for s in sentences:
            while len(s) > MAX_CHUNK_CHARS:
                out.append(s[:MAX_CHUNK_CHARS])
                s = s[MAX_CHUNK_CHARS:]
            if buf and len(buf) + 1 + len(s) > TARGET_CHARS:
                out.append(buf)
                buf = s
            else:
                buf = f"{buf} {s}".strip()
        if buf:
            out.append(buf)
    return out


def _tail(text: str, n: int) -> str:
    """Last ~n characters, starting at a word boundary."""
    if len(text) <= n:
        return text
    cut = text[-n:]
    space = cut.find(" ")
    return cut[space + 1 :] if 0 <= space < n // 2 else cut


def chunk_text(text: str) -> list[str]:
    text = clean_text(text)
    if not text:
        return []
    chunks: list[str] = []
    buf = ""
    for para in _paragraphs(text):
        if buf and len(buf) + 2 + len(para) > TARGET_CHARS:
            chunks.append(buf)
            overlap = _tail(buf, OVERLAP_CHARS)
            buf = (
                f"{overlap}\n\n{para}" if len(overlap) + 2 + len(para) <= MAX_CHUNK_CHARS else para
            )
        else:
            buf = f"{buf}\n\n{para}" if buf else para
    if buf:
        chunks.append(buf)
    return chunks
