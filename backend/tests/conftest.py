from __future__ import annotations

import pytest

from archive_manager.services import storage_paths
from archive_manager.services.application_database import initialize_application_database


@pytest.fixture(autouse=True)
def isolate_default_application_storage(tmp_path, monkeypatch, request):
    """Keep tests out of the real /config mount and outside mapped comic libraries."""
    if request.path.name == "test_storage_paths.py":
        yield
        return

    # Keep test state beside, not inside, tmp_path. Some tests use tmp_path as
    # the mapped comics directory and must not see application data as a comic.
    test_data_root = tmp_path.parent / f".{tmp_path.name}-application-data"
    monkeypatch.setattr(storage_paths, "default_data_root", lambda: test_data_root)
    initialize_application_database(test_data_root)
    yield
