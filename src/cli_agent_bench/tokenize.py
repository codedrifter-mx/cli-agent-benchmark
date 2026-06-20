"""Token counting with optional tiktoken support."""

from __future__ import annotations

from functools import lru_cache
from typing import Optional

_TIKTOKEN_AVAILABLE: Optional[bool] = None


def has_tiktoken() -> bool:
    """Return True if tiktoken can be imported. The cl100k_base encoder is
    fetched lazily on first use via _get_encoding(); if that fails the caller
    will see an exception.
    """
    global _TIKTOKEN_AVAILABLE
    if _TIKTOKEN_AVAILABLE is None:
        try:
            import tiktoken  # noqa: F401
            _TIKTOKEN_AVAILABLE = True
        except Exception:
            _TIKTOKEN_AVAILABLE = False
    return _TIKTOKEN_AVAILABLE


@lru_cache(maxsize=1)
def _get_encoding():
    import tiktoken
    return tiktoken.get_encoding("cl100k_base")


def count_tokens(text: str, prefer_tiktoken: bool = True) -> int:
    """Return an approximate token count for `text`.

    Uses tiktoken's cl100k_base encoder when available and `prefer_tiktoken`
    is True; otherwise falls back to whitespace-separated word count.
    """
    if not text:
        return 0
    if prefer_tiktoken and has_tiktoken():
        return len(_get_encoding().encode(text))
    return len(text.split())
