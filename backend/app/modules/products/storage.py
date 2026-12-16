"""Object storage abstraction preparing for future S3-compatible media uploads."""

from typing import Protocol


class MediaStoragePort(Protocol):
    """Port interface for resolving or validating product media URLs."""

    def resolve_public_url(self, key_or_url: str) -> str:
        """Return a publicly reachable URL for a stored media asset."""
        ...


class ExternalURLMediaStorage:
    """Phase 3.1 pass-through adapter for externally hosted image URLs."""

    def resolve_public_url(self, key_or_url: str) -> str:
        """Validate and return an HTTP/HTTPS image URL."""
        cleaned = key_or_url.strip()
        if not cleaned.startswith(("http://", "https://")):
            raise ValueError("Image URL must start with 'http://' or 'https://'.")
        return cleaned
