"""Canonical persistent-storage locations and stable application identity.

The storage identity is deliberately independent of the product and repository names.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

APPLICATION_ID = "archive-manager"
DEFAULT_DATA_DIRECTORY = APPLICATION_ID


def default_data_root() -> Path:
    configured = os.environ.get("ARCHIVE_MANAGER_DATA_DIR")
    if configured:
        return Path(configured).expanduser()
    container_config = Path("/config")
    if container_config.is_dir() and os.access(container_config, os.W_OK):
        return container_config / DEFAULT_DATA_DIRECTORY
    return Path.home() / ".local" / "share" / DEFAULT_DATA_DIRECTORY


@dataclass(frozen=True)
class StoragePaths:
    """All persistent locations used by the application."""

    root: Path

    def __init__(self, root: Path | str | None = None):
        object.__setattr__(self, "root", Path(root).expanduser() if root is not None else default_data_root())

    @property
    def settings_file(self) -> Path:
        return self.root / "settings.json"

    @property
    def cache_directory(self) -> Path:
        return self.root / "cache"

    @property
    def cache_database(self) -> Path:
        return self.cache_directory / "application.sqlite3"

    @property
    def jobs_directory(self) -> Path:
        return self.root / "jobs"

    @property
    def jobs_database(self) -> Path:
        return self.jobs_directory / "jobs.sqlite3"

    def ensure_directories(self) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        self.cache_directory.mkdir(parents=True, exist_ok=True)
        self.jobs_directory.mkdir(parents=True, exist_ok=True)
