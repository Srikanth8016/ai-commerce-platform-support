"""Extensible text extraction and whitespace normalization for RAG documents."""

from __future__ import annotations

import importlib.util
import io
import re
from dataclasses import dataclass, field
from html.parser import HTMLParser

from app.core.exceptions import BadRequestError, ServiceUnavailableError


@dataclass(frozen=True, slots=True)
class ExtractedDocumentText:
    """Normalized extracted text and structural headings."""

    text: str
    headings: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


class _SafeHTMLTextExtractor(HTMLParser):
    """Strips script/style tags and extracts visible text + headings without execution."""

    def __init__(self) -> None:
        super().__init__()
        self._skip_depth = 0
        self._parts: list[str] = []
        self.headings: list[str] = []
        self._in_heading = False
        self._heading_buf: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        del attrs
        lower = tag.lower()
        if lower in ("script", "style", "noscript"):
            self._skip_depth += 1
        elif lower in ("h1", "h2", "h3", "h4"):
            self._in_heading = True
            self._heading_buf = []
            self._parts.append("\n\n")
        elif lower in ("p", "div", "li", "br", "tr"):
            self._parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        lower = tag.lower()
        if lower in ("script", "style", "noscript") and self._skip_depth > 0:
            self._skip_depth -= 1
        elif lower in ("h1", "h2", "h3", "h4") and self._in_heading:
            heading_text = " ".join("".join(self._heading_buf).split())
            if heading_text:
                self.headings.append(heading_text)
                self._parts.append(f"# {heading_text}\n")
            self._in_heading = False

    def handle_data(self, data: str) -> None:
        if self._skip_depth > 0:
            return
        if self._in_heading:
            self._heading_buf.append(data)
        else:
            self._parts.append(data)

    def get_text(self) -> str:
        return "".join(self._parts)


def normalize_text(raw: str) -> str:
    """Normalize line endings, collapse excessive blank lines, and strip whitespace."""
    cleaned = raw.replace("\r\n", "\n").replace("\r", "\n").replace("\x00", "")
    cleaned = re.sub(r"[ \t]+", " ", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def extract_document_text(
    *, content: bytes, extension: str
) -> ExtractedDocumentText:
    """Extract normalized text from TXT, MD, HTML, PDF, or DOCX bytes."""
    ext = extension.lower()
    if ext in (".txt", ".md"):
        try:
            decoded = content.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise BadRequestError("Text/Markdown file must be valid UTF-8.") from exc
        normalized = normalize_text(decoded)
        if not normalized:
            raise BadRequestError("Document contains no extractable text.")
        headings = [
            line.lstrip("#").strip()
            for line in normalized.splitlines()
            if line.strip().startswith("#")
        ]
        return ExtractedDocumentText(text=normalized, headings=headings)

    if ext == ".html":
        try:
            decoded = content.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise BadRequestError("HTML file must be valid UTF-8.") from exc
        parser = _SafeHTMLTextExtractor()
        parser.feed(decoded)
        parser.close()
        normalized = normalize_text(parser.get_text())
        if not normalized:
            raise BadRequestError("HTML document contains no extractable text.")
        return ExtractedDocumentText(text=normalized, headings=parser.headings)

    if ext == ".pdf":
        if importlib.util.find_spec("pypdf") is None:
            raise ServiceUnavailableError(
                "PDF extraction requires the optional 'pypdf' dependency."
            )
        from pypdf import PdfReader  # type: ignore[import-not-found]

        try:
            reader = PdfReader(io.BytesIO(content))
            pages = [page.extract_text() or "" for page in reader.pages]
        except Exception as exc:
            raise BadRequestError(f"Failed to parse PDF document: {exc}") from exc
        normalized = normalize_text("\n\n".join(pages))
        if not normalized:
            raise BadRequestError(
                "PDF contains no extractable text (OCR for scanned PDFs is not enabled)."
            )
        return ExtractedDocumentText(text=normalized)

    if ext == ".docx":
        if importlib.util.find_spec("docx") is None:
            raise ServiceUnavailableError(
                "DOCX extraction requires the optional 'python-docx' dependency."
            )
        from docx import Document  # type: ignore[import-not-found]

        try:
            doc = Document(io.BytesIO(content))
            paras = [p.text for p in doc.paragraphs if p.text and p.text.strip()]
        except Exception as exc:
            raise BadRequestError(f"Failed to parse DOCX document: {exc}") from exc
        normalized = normalize_text("\n\n".join(paras))
        if not normalized:
            raise BadRequestError("DOCX document contains no extractable text.")
        return ExtractedDocumentText(text=normalized)

    raise BadRequestError(f"Unsupported document extension '{ext}'.")
