"""Parse supported local document formats into normalized plain text."""

from __future__ import annotations

import hashlib
from pathlib import Path

from app.models import PageSpan, ParsedDocument

TEXT_EXTENSIONS = {".txt", ".md", ".markdown", ".rst"}
SUPPORTED_EXTENSIONS = TEXT_EXTENSIONS | {".pdf"}


def parse_document(file_path: str | Path) -> ParsedDocument:
    """Parse a PDF, TXT, or Markdown file.

    PDF page boundaries are retained as character spans. Text and Markdown
    files are decoded as UTF-8 (with an optional BOM).
    """
    path = Path(file_path).expanduser()
    if not path.exists():
        raise FileNotFoundError(f"Document does not exist: {path}")
    if not path.is_file():
        raise ValueError(f"Expected a file, received: {path}")

    suffix = path.suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        supported = ", ".join(sorted(SUPPORTED_EXTENSIONS))
        raise ValueError(f"Unsupported file type '{suffix}'. Supported: {supported}")

    if suffix == ".pdf":
        text, page_spans = _parse_pdf(path)
    else:
        try:
            text = path.read_text(encoding="utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ValueError(f"File is not valid UTF-8 text: {path.name}") from exc
        page_spans = ()

    normalized_text = _normalize_newlines(text).strip()
    if not normalized_text:
        raise ValueError(f"No extractable text found in: {path.name}")

    digest = hashlib.sha256(normalized_text.encode("utf-8")).hexdigest()
    return ParsedDocument(
        title=path.stem,
        source_path=str(path.resolve()),
        file_type=suffix.lstrip("."),
        text=normalized_text,
        content_hash=digest,
        page_spans=page_spans,
    )


def _normalize_newlines(value: str) -> str:
    return value.replace("\r\n", "\n").replace("\r", "\n")


def _parse_pdf(path: Path) -> tuple[str, tuple[PageSpan, ...]]:
    try:
        from pypdf import PdfReader
    except ImportError as exc:  # pragma: no cover - dependency is declared
        raise RuntimeError("PDF parsing requires pypdf. Install project dependencies.") from exc

    reader = PdfReader(str(path))
    page_texts: list[str] = []
    page_spans: list[PageSpan] = []
    offset = 0

    for page_number, page in enumerate(reader.pages, start=1):
        # Normalize before measuring so page offsets already refer to the final
        # document text; "\r\n" -> "\n" later would otherwise shift every span.
        page_text = _normalize_newlines(page.extract_text() or "").strip()
        if not page_text:
            continue
        if page_texts:
            offset += 2  # account for the two newlines between extracted pages
        start = offset
        page_texts.append(page_text)
        offset += len(page_text)
        page_spans.append(PageSpan(page_number, start, offset))

    return "\n\n".join(page_texts), tuple(page_spans)
