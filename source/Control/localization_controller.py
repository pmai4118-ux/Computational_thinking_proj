"""Controller boundary for read-only display localization adapters."""

from __future__ import annotations

from source.service.content_localization_service import (
    bank as localized_bank,
    catalog as content_catalog,
    present,
    translate,
)

__all__ = [
    "content_catalog",
    "localized_bank",
    "present",
    "translate",
]
