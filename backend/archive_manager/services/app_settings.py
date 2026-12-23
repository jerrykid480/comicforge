"""Persistent application preferences stored in canonical application storage."""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

from .storage_paths import StoragePaths

DEFAULT_SETTINGS: dict[str, Any] = {
    "rename_format": "{series} #{issue} ({year})",
    "issue_padding": 3,
    "volume_padding": 2,
    "identify_result_layout": "grid",
    "identify_major_publishers_only": False,
}


class AppSettingsStore:
    """Read and atomically update application preferences."""

    def __init__(self, config_dir: Path | str | None = None):
        self.storage = StoragePaths(config_dir)
        self.storage.ensure_directories()
        self.config_dir = self.storage.root
        self.path = self.storage.settings_file

    def read(self) -> tuple[dict[str, Any], bool]:
        if not self.path.exists():
            return dict(DEFAULT_SETTINGS), False
        try:
            stored = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise RuntimeError("Unable to read application settings file") from exc
        if not isinstance(stored, dict):
            raise RuntimeError("Application settings file must contain a JSON object")
        return {**DEFAULT_SETTINGS, **stored}, True

    def stored_keys(self) -> set[str]:
        if not self.path.exists():
            return set()
        try:
            stored = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise RuntimeError("Unable to read application settings file") from exc
        if not isinstance(stored, dict):
            raise RuntimeError("Application settings file must contain a JSON object")
        return set(stored)

    def write(self, settings: dict[str, Any]) -> dict[str, Any]:
        current, _ = self.read()
        updated = {**current, **settings}
        fd, temporary = tempfile.mkstemp(prefix=".settings-", suffix=".tmp", dir=self.config_dir)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(updated, stream, indent=2, ensure_ascii=False)
                stream.write("\n")
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.path)
        except OSError:
            try:
                os.unlink(temporary)
            except OSError:
                pass
            raise
        return updated
