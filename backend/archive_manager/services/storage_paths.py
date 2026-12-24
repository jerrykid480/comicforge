"""Canonical persistent-storage locations derived from product branding."""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from archive_manager.product_identity import PRODUCT_NAME


def _product_data_directory(product_name: str) -> str:
    """Convert the configured product name into a safe, stable directory name."""
    directory = re.sub(r"[^a-z0-9]+", "-", product_name.casefold()).strip("-")
    if not directory:
        raise RuntimeError("The product name must contain at least one letter or number.")
    return directory


APPLICATION_ID = _product_data_directory(PRODUCT_NAME)
DEFAULT_DATA_DIRECTORY = APPLICATION_ID


def default_data_root() -> Path:
    """Return the one canonical persistent location used by the application."""
    return Path("/config") / DEFAULT_DATA_DIRECTORY


@dataclass(frozen=True)
class StoragePaths:
    """All persistent locations used by the application."""
    root: Path

    def __init__(self, root: Path | str | None = None):
        object.__setattr__(
            self,
            "root",
            Path(root).expanduser() if root is not None else default_data_root(),
        )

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
