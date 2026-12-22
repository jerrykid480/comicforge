"""Changeable user-facing product identity, configured in the repository root."""

import json
from pathlib import Path


_BRANDING_PATH = Path(__file__).resolve().parents[2] / "branding.json"


def _load_branding() -> dict[str, str]:
    try:
        branding = json.loads(_BRANDING_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Unable to load valid branding configuration: {_BRANDING_PATH}") from exc

    if not isinstance(branding, dict):
        raise RuntimeError("Branding configuration must be a JSON object.")

    required_keys = {"product_name", "product_short_name"}
    if set(branding) != required_keys:
        raise RuntimeError(
            "Branding configuration must contain exactly: "
            + ", ".join(sorted(required_keys))
        )

    for key in required_keys:
        value = branding[key]
        if not isinstance(value, str) or not value.strip():
            raise RuntimeError(f"Branding value {key!r} must be a non-empty string.")

    return {key: branding[key].strip() for key in required_keys}


_BRANDING = _load_branding()
PRODUCT_NAME = _BRANDING["product_name"]
PRODUCT_SHORT_NAME = _BRANDING["product_short_name"]
