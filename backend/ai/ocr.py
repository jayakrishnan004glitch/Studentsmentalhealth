"""Reads scanned PDF pages with OCR, locally (documents never leave the server).

RapidOCR (PP-OCR models on ONNX Runtime, bundled in the package) + pypdfium2
to render pages. English text; Malayalam script is not supported by these
models. OCR output must be proofread by staff before a document is verified.
"""

import logging
import statistics
import threading

import pypdfium2 as pdfium

logging.getLogger("RapidOCR").setLevel(logging.WARNING)

RENDER_SCALE = 2.0  # ~144 dpi: good accuracy/speed balance for printed text
MIN_SCORE = 0.5  # drop very low-confidence fragments (stains, stamps)

_engine = None
_lock = threading.Lock()


def _ocr_engine():
    global _engine
    with _lock:
        if _engine is None:
            from rapidocr import RapidOCR  # heavy import, load lazily

            _engine = RapidOCR()
        return _engine


def lines_to_text(lines: list[tuple[float, float, str]]) -> str:
    """(top, height, text) per detected line, top to bottom -> text with blank
    lines where the vertical gap suggests a new paragraph."""
    if not lines:
        return ""
    lines = sorted(lines, key=lambda line: line[0])
    typical = statistics.median(h for _, h, _ in lines) or 1.0
    out = [lines[0][2]]
    for (prev_top, prev_h, _), (top, _, text) in zip(lines, lines[1:], strict=False):
        gap = top - (prev_top + prev_h)
        out.append(("\n\n" if gap > 0.9 * typical else "\n") + text)
    return "".join(out)


def ocr_page(page: "pdfium.PdfPage") -> str:
    image = page.render(scale=RENDER_SCALE).to_pil()
    result = _ocr_engine()(image)
    if result.txts is None or result.boxes is None:
        return ""
    lines = []
    for box, text, score in zip(result.boxes, result.txts, result.scores, strict=False):
        if score < MIN_SCORE or not text.strip():
            continue
        ys = [p[1] for p in box]
        lines.append((min(ys), max(ys) - min(ys), text.strip()))
    return lines_to_text(lines)


def ocr_pdf_pages(data: bytes, page_numbers: list[int]) -> dict[int, str]:
    """OCR the given 0-based pages. CPU-bound: call from a worker thread."""
    pdf = pdfium.PdfDocument(data)
    try:
        return {i: ocr_page(pdf[i]) for i in page_numbers}
    finally:
        pdf.close()
