"""Framework-independent application errors for service-layer failures."""

from __future__ import annotations

from typing import Any


class ApplicationError(Exception):
    """An expected application failure with an HTTP-compatible status and detail."""

    def __init__(self, status_code: int, detail: Any):
        self.status_code = status_code
        self.detail = detail
        super().__init__(str(detail))
