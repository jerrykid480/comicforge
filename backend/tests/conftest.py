from __future__ import annotations

import pytest

from archive_manager.services import storage_paths


@pytest.fixture(autouse=True)
def isolate_default_application_storage(tmp_path, monkeypatch, request):
    """Keep tests out of the real /config mount and isolate persistent state per test."""
    if request.path.name == "test_storage_paths.py":
        yield
        return

    test_data_root = tmp_path / "application-data"
    monkeypatch.setattr(
        storage_paths,
        "default_data_root",
        lambda: test_data_root,
    )
    yield
