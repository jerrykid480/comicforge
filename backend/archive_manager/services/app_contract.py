"""Backend-owned runtime limits and defaults shared with the frontend."""

from archive_manager.services.job_contract import (
    JOB_ACTIVE_STATUSES,
    JOB_ERROR_STATUSES,
    JOB_ITEM_STATUSES,
    JOB_STATUSES,
    JOB_TERMINAL_STATUSES,
)

MAX_BULK_COMIC_ITEMS = 500
DEFAULT_RENAME_FORMAT = "{series} #{issue} ({year})"
DEFAULT_ISSUE_PADDING = 3
DEFAULT_VOLUME_PADDING = 2
RENAME_FORMAT_MAX_LENGTH = 240
RENAME_PADDING_VALUES = (0, 2, 3, 4, 5)


def validate_rename_padding(value: int) -> int:
    if isinstance(value, bool) or value not in RENAME_PADDING_VALUES:
        raise ValueError("Number padding must be None or between 2 and 5 digits.")
    return value


def application_contract() -> dict:
    """Return the small, stable set of backend-owned frontend constraints."""
    return {
        "version": 1,
        "limits": {"max_bulk_comic_items": MAX_BULK_COMIC_ITEMS},
        "rename": {
            "default_format": DEFAULT_RENAME_FORMAT,
            "default_issue_padding": DEFAULT_ISSUE_PADDING,
            "default_volume_padding": DEFAULT_VOLUME_PADDING,
            "padding_values": list(RENAME_PADDING_VALUES),
            "format_max_length": RENAME_FORMAT_MAX_LENGTH,
        },
        "auto_run": {
            "job_statuses": list(JOB_STATUSES),
            "active_job_statuses": list(JOB_ACTIVE_STATUSES),
            "terminal_job_statuses": list(JOB_TERMINAL_STATUSES),
            "error_job_statuses": list(JOB_ERROR_STATUSES),
            "item_statuses": list(JOB_ITEM_STATUSES),
        },
    }
