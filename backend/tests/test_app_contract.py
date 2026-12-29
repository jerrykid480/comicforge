from fastapi.testclient import TestClient
import sqlite3
from pydantic import ValidationError
import pytest

from archive_manager.api.files import RenameExampleRequest, RenameFilesRequest
from archive_manager.api.settings import AppSettingsRequest
from archive_manager.main import app
from archive_manager.services.app_contract import (
    DEFAULT_ISSUE_PADDING,
    DEFAULT_RENAME_FORMAT,
    DEFAULT_VOLUME_PADDING,
    MAX_BULK_COMIC_ITEMS,
    RENAME_PADDING_VALUES,
)
from archive_manager.services.job_store import JobStore
from archive_manager.services.rename import _build_rename_preview, _rename_target, rename_comics
from archive_manager.services.job_contract import (
    JOB_ACTIVE_STATUSES,
    JOB_ERROR_STATUSES,
    JOB_ITEM_STATUSES,
    JOB_STATUSES,
    JOB_TERMINAL_STATUSES,
)

client = TestClient(app)


def test_application_contract_exposes_backend_owned_values():
    response = client.get("/api/app-contract")
    assert response.status_code == 200
    contract = response.json()

    assert contract["version"] == 1
    assert contract["limits"]["max_bulk_comic_items"] == MAX_BULK_COMIC_ITEMS == 500
    assert contract["rename"] == {
        "default_format": DEFAULT_RENAME_FORMAT,
        "default_issue_padding": DEFAULT_ISSUE_PADDING,
        "default_volume_padding": DEFAULT_VOLUME_PADDING,
        "padding_values": list(RENAME_PADDING_VALUES),
        "format_max_length": 240,
    }
    assert contract["auto_run"]["job_statuses"] == list(JOB_STATUSES)
    assert contract["auto_run"]["active_job_statuses"] == list(JOB_ACTIVE_STATUSES)
    assert contract["auto_run"]["terminal_job_statuses"] == list(JOB_TERMINAL_STATUSES)
    assert contract["auto_run"]["error_job_statuses"] == list(JOB_ERROR_STATUSES)
    assert contract["auto_run"]["item_statuses"] == list(JOB_ITEM_STATUSES)


@pytest.mark.parametrize("padding", RENAME_PADDING_VALUES)
def test_rename_padding_contract_is_consistent_for_settings_and_requests(padding):
    assert AppSettingsRequest(issue_padding=padding).issue_padding == padding
    assert RenameFilesRequest(paths=["comic.cbz"], format="{series}", issue_padding=padding).issue_padding == padding
    assert RenameExampleRequest(format="{series}", issue_padding=padding).issue_padding == padding


def test_rename_padding_one_is_rejected_at_every_api_boundary():
    with pytest.raises(ValidationError):
        AppSettingsRequest(issue_padding=1)
    with pytest.raises(ValidationError):
        RenameFilesRequest(paths=["comic.cbz"], format="{series}", issue_padding=1)
    with pytest.raises(ValidationError):
        RenameExampleRequest(format="{series}", issue_padding=1)


def test_rename_request_defaults_match_persisted_settings_defaults():
    request = RenameFilesRequest(paths=["comic.cbz"], format="{series}")
    example = RenameExampleRequest(format="{series}")
    assert (request.issue_padding, request.volume_padding) == (3, 2)
    assert (example.issue_padding, example.volume_padding) == (3, 2)



def test_rename_service_defaults_match_the_application_contract():
    assert _rename_target.__defaults__ == (DEFAULT_ISSUE_PADDING, DEFAULT_VOLUME_PADDING)
    assert _build_rename_preview.__defaults__ == (
        DEFAULT_ISSUE_PADDING,
        DEFAULT_VOLUME_PADDING,
        None,
    )
    assert rename_comics.__defaults__ == (
        DEFAULT_ISSUE_PADDING,
        DEFAULT_VOLUME_PADDING,
        None,
    )


def test_job_database_status_constraints_use_the_contract(tmp_path):
    store = JobStore(tmp_path)
    with sqlite3.connect(store.db_path) as connection:
        job_sql = connection.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name='jobs'"
        ).fetchone()[0]
        item_sql = connection.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name='job_items'"
        ).fetchone()[0]

    assert all(f"'{status}'" in job_sql for status in JOB_STATUSES)
    assert all(f"'{status}'" in item_sql for status in JOB_ITEM_STATUSES)
