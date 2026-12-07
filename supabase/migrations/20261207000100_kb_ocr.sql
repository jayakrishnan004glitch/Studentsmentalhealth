-- Scanned PDFs are read with OCR. Staff must proofread OCR text before
-- verifying, so record how many pages of a document came from OCR.
alter table public.kb_documents
  add column ocr_pages integer not null default 0 check (ocr_pages >= 0);
