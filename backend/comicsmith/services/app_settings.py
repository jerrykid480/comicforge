"""Persistent application preferences stored alongside the cache database."""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

DEFAULT_SETTINGS: dict[str, Any] = {
    "rename_format": "{series} #{issue} ({year})",
    "issue_padding": 3,
    "volume_padding": 2,
}


def _config_dir() -> Path:
    configured = os.environ.get("COMICSMITH_CONFIG_DIR")
    if configured:
        root = Path(configured)
    else:
        default_root = Path("/config")
        root = default_root if default_root.exists() and os.access(default_root, os.W_OK) else Path.home() / ".local/share/comicsmith"
    root.mkdir(parents=True, exist_ok=True)
    return root


class AppSettingsStore:
    """Read and atomically update ComicSmith preferences in persistent config storage."""

    def __init__(self, config_dir: Path | str | None = None):
        self.config_dir = Path(config_dir) if config_dir is not None else _config_dir()
        self.config_dir.mkdir(parents=True, exist_ok=True)
        self.path = self.config_dir / "settings.json"

    def read(self) -> tuple[dict[str, Any], bool]:
        if not self.path.exists():
            return dict(DEFAULT_SETTINGS), False
        try:
            stored = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise RuntimeError("Unable to read ComicSmith settings file") from exc
        if not isinstance(stored, dict):
            raise RuntimeError("ComicSmith settings file must contain a JSON object")
        return {**DEFAULT_SETTINGS, **stored}, True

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
