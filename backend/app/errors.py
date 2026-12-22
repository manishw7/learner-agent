"""Shared application error types.

Domain services may define their own errors, but "this resource does not
exist" has one meaning across the API so clients can rely on HTTP 404.
"""
from __future__ import annotations


class NotFoundError(ValueError):
    """A requested resource does not exist (mapped to HTTP 404)."""
