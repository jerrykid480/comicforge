"""Authoritative metadata update construction and change comparison."""
from __future__ import annotations

import re
from typing import Any

from archive_manager.product_identity import PRODUCT_NAME
from archive_manager.services.comicinfo_xml import FIELD_TAGS


def normalize_product_notes(notes: Any, product_name: str = PRODUCT_NAME) -> str:
    """Ignore only this application's generated timestamp in Notes."""
    escaped = re.escape(product_name)
    pattern = re.compile(
        rf"(\\b(?:Tagged\\s+(?:with|by|metadata)|Scraped\\s+(?:with|by|metadata))"
        rf"\\s+(?:with\\s+|by\\s+)?{escaped})(\\s+\\S+)?"
        rf"(\\s+using\\s+info\\s+from\\s+Comic\\s*Vine\\s+on\\s+)"
        r"\\d{4}-\\d{2}-\\d{2}\\s+\\d{2}:\\d{2}:\\d{2}",
        re.I,
    )
    return pattern.sub(r"\\1\\2\\3<timestamp>", str(notes or ""))


def build_metadata_updates(
    baseline: dict[str, Any], proposed: dict[str, Any], series_year: Any,
) -> tuple[dict[str, Any], str | None]:
    """Build complete writer input, retaining populated values absent from proposal."""
    updates: dict[str, Any] = {}
    for field in (*FIELD_TAGS, "pages"):
        current = baseline.get(field)
        proposed_value = proposed.get(field)
        value = proposed_value if proposed_value is not None and str(proposed_value).strip() else current
        if isinstance(value, str):
            if value.strip():
                updates[field] = value.strip()
        elif value is not None:
            updates[field] = value
    year = str(series_year or "").strip() or None
    return updates, year


def compare_metadata(
    baseline: dict[str, Any],
    updates: dict[str, Any],
    filename_derived_fields: set[str] | None = None,
) -> dict[str, Any]:
    """Compare final writer values against baseline using Auto Run's save semantics."""
    changed_fields = []
    for field, value in updates.items():
        current = (
            normalize_product_notes(baseline.get(field))
            if field == "notes" else str(baseline.get(field) or "").strip()
        )
        proposed = (
            normalize_product_notes(value)
            if field == "notes" else str(value or "").strip()
        )
        if current != proposed:
            changed_fields.append(field)
    filename_fields_to_write = sorted(set(filename_derived_fields or set()).intersection(updates))
    return {
        "changed_fields": changed_fields,
        "has_changes": bool(changed_fields),
        "filename_fields_to_write": filename_fields_to_write,
        "needs_filename_fields_saved": bool(filename_fields_to_write),
    }
