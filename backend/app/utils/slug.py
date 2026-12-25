"""Slug generation utility."""

import re
import unicodedata


def slugify(text: str) -> str:
    """Generate a URL-friendly slug from arbitrary string."""
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    text = re.sub(r"[^\w\s-]", "", text.lower()).strip()
    slug = re.sub(r"[-\s]+", "-", text)
    return slug or "item"
