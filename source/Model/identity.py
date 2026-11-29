"""Shared privacy-preserving owner-token helpers."""

import hashlib


def hash_owner_token(raw_token: str) -> str:
    """Hash a browser owner token before storing it or comparing ownership."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


__all__ = ["hash_owner_token"]
