"""Secure file validation and local storage abstraction for RAG documents."""

from __future__ import annotations

import uuid
from pathlib import Path
from typing import Protocol

from app.core.exceptions import BadRequestError, NotFoundError

ALLOWED_MIME_BY_EXTENSION: dict[str, set[str]] = {
    ".txt": {"text/plain"},
    ".md": {"text/markdown", "text/plain"},
    ".html": {"text/html"},
    ".pdf": {"application/pdf"},
    ".docx": {
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    },
}

DEFAULT_MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024  # 10 MB


def validate_upload_file(
    *,
    filename: str,
    content_type: str | None,
    content: bytes,
    max_file_size_bytes: int = DEFAULT_MAX_FILE_SIZE_BYTES,
) -> tuple[str, str]:
    """Validate filename, extension, MIME type, size, and basic magic bytes."""
    if not filename or ".." in filename or "/" in filename or "\\" in filename:
        raise BadRequestError("Invalid filename: path traversal characters are not allowed.")

    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_MIME_BY_EXTENSION:
        raise BadRequestError(
            f"Unsupported document format '{ext}'. "
            f"Supported: {', '.join(sorted(ALLOWED_MIME_BY_EXTENSION))}."
        )

    if len(content) == 0:
        raise BadRequestError("Uploaded document is empty.")
    if len(content) > max_file_size_bytes:
        raise BadRequestError(
            f"File size ({len(content)} bytes) exceeds limit ({max_file_size_bytes} bytes)."
        )

    normalized_mime = (content_type or "").split(";")[0].strip().lower()
    allowed_mimes = ALLOWED_MIME_BY_EXTENSION[ext]
    if not normalized_mime or normalized_mime not in allowed_mimes:
        raise BadRequestError(
            f"MIME type '{normalized_mime or 'unknown'}' does not match extension '{ext}'."
        )

    if ext == ".pdf" and not content.lstrip().startswith(b"%PDF"):
        raise BadRequestError("Malformed PDF file: missing %PDF header.")
    if ext == ".docx" and not content.startswith(b"PK"):
        raise BadRequestError("Malformed DOCX file: missing ZIP/OOXML header.")

    return ext, normalized_mime


class DocumentStoragePort(Protocol):
    """Abstraction for storing and retrieving raw knowledge document bytes."""

    async def save_bytes(
        self, *, document_id: uuid.UUID, version: int, ext: str, content: bytes
    ) -> str: ...

    async def read_bytes(self, storage_ref: str) -> bytes: ...

    async def delete_object(self, storage_ref: str) -> None: ...


class LocalDocumentStorage:
    """Path-traversal-safe local filesystem storage for development."""

    def __init__(self, root_dir: Path) -> None:
        self._root = root_dir.resolve()
        self._root.mkdir(parents=True, exist_ok=True)

    def _safe_resolve(self, storage_ref: str) -> Path:
        if Path(storage_ref).is_absolute() or ".." in Path(storage_ref).parts:
            raise BadRequestError("Invalid storage reference.")
        candidate = (self._root / storage_ref).resolve()
        if not candidate.is_relative_to(self._root):
            raise BadRequestError("Storage path escapes configured root directory.")
        return candidate

    async def save_bytes(
        self, *, document_id: uuid.UUID, version: int, ext: str, content: bytes
    ) -> str:
        rel_key = f"{document_id}/v{version}_{uuid.uuid4().hex[:8]}{ext}"
        target = self._safe_resolve(rel_key)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
        return rel_key

    async def read_bytes(self, storage_ref: str) -> bytes:
        target = self._safe_resolve(storage_ref)
        if not target.is_file():
            raise NotFoundError("Stored document file not found.")
        return target.read_bytes()

    async def delete_object(self, storage_ref: str) -> None:
        target = self._safe_resolve(storage_ref)
        if target.is_file():
            target.unlink()
