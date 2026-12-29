"""Canonical Auto Run job and item lifecycle values."""

JOB_STATUSES = (
    "queued",
    "running",
    "completed",
    "completed_with_errors",
    "failed",
    "cancel_requested",
    "cancelled",
)
JOB_ACTIVE_STATUSES = ("queued", "running", "cancel_requested")
JOB_TERMINAL_STATUSES = ("completed", "completed_with_errors", "failed", "cancelled")
JOB_ERROR_STATUSES = ("completed_with_errors", "failed", "cancelled")

JOB_ITEM_STATUSES = (
    "pending",
    "running",
    "saved",
    "unchanged",
    "unmatched",
    "failed",
    "skipped",
)
JOB_ITEM_RESULT_STATUSES = ("saved", "unchanged", "unmatched", "failed", "skipped")
JOB_ITEM_COMPLETED_STATUSES = ("saved", "unchanged", "unmatched", "skipped")


def sql_values(values: tuple[str, ...]) -> str:
    """Format trusted internal status constants for a SQLite CHECK constraint."""
    return ",".join("'" + value + "'" for value in values)
