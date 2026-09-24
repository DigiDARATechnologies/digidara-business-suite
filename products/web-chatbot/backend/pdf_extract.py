import io

from pypdf import PdfReader
from pypdf.errors import PyPdfError

# A page-count cap, not a byte-size cap: pypdf's text-extraction cost scales
# with page count roughly independent of file size (a small file can still
# have thousands of pages). Enforced before extracting any page's text, so a
# malicious/oversized PDF doesn't burn CPU on a page count we're going to
# reject anyway.
MAX_PDF_PAGES = 300


class PdfExtractionError(ValueError):
    """A PDF that can't be safely processed -- too many pages, or genuinely
    corrupted/encrypted/malformed. The router turns this into a clean 400
    instead of a raw pypdf traceback (500)."""


def extract_pdf_text(file_bytes: bytes) -> str:
    try:
        reader = PdfReader(io.BytesIO(file_bytes))
        page_count = len(reader.pages)
        if page_count > MAX_PDF_PAGES:
            raise PdfExtractionError(f"PDF has {page_count} pages; the limit is {MAX_PDF_PAGES}.")
        pages = [page.extract_text() or "" for page in reader.pages]
    except PyPdfError as exc:
        raise PdfExtractionError("Could not read this PDF. It may be corrupted or password-protected.") from exc
    return "\n\n".join(pages).strip()
