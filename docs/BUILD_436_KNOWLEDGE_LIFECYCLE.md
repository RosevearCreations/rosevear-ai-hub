# Build 436 — Knowledge library ingestion, OCR and lifecycle

Existing content-addressed PDF/TXT/Markdown/DOCX intake, collection, review,
index and retrieval remain authoritative. Owner/admin can classify a source,
link a distinct earlier source in its current collection by ID and content hash,
and review a missing or moved predecessor. Optimistic lifecycle revision and
audit ledger preserve decisions. Links do not remove or automatically exclude
older versions; choose the exact document in existing search.

Image-only PDFs of 1–50 pages, with no existing nonblank text or chunks, can
receive one owner-reviewed page transcript tied to the original SHA-256.
No original file changes, no automatic indexing or replacement of existing
text, and no raw OCR text in audit arguments. Explicit Index uses existing local
Ollama embeddings and page-scoped chunks for OCR, with original page offsets.
OCR text may contain errors; verify safety-critical instructions against the
original manual. Source-to-page-image correspondence is owner-reviewed, not
machine-verified. Mixed text/image PDFs require a separate reviewed workflow.

On the trusted Windows computer, install Tesseract separately if needed.
Render the exact PDF locally into PNGs (page-001.png, page-002.png, etc.) in a
private folder. Run from the reviewed repository in its Python environment:

    python scripts/knowledge-ocr436.py <original.pdf> <private-page-directory>

The helper uses the fixed installed Tesseract path, English OCR, at most 50
pages, bounded image dimensions and sizes, 30 seconds per page; no shell,
network upload, install or provider invocation. Compare every page transcript
with the original and correct it locally. Paste reviewed JSON into the new
document lifecycle panel, confirm and import, then index. Do not paste private
manual text into chat or GitHub. Actual OCR executable and real scans are not
certified by CI; no automatic PDF rendering or recognition on the server.
