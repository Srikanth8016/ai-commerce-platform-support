"""URL slug normalization helper shared across catalog modules."""

import re
import unicodedata

_NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")


def slugify(value: str, *, max_length: int = 140) -> str:
    """Convert an arbitrary label into a URL-safe lowercase hyphenated slug."""
    normalized = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    cleaned = _NON_ALNUM_RE.sub("-", normalized.lower()).strip("-")
    if not cleaned:
        raise ValueError("Slug cannot be empty after normalization.")
    return cleaned[:max_length].strip("-")
