import json
import sqlite3
from pathlib import Path

from fastapi.testclient import TestClient

from archive_manager.api.settings import settings_store
from archive_manager.main import app
from archive_manager.services.app_settings import AppSettingsStore, DEFAULT_SETTINGS
from archive_manager.services import storage_paths
from archive_manager.services.identification_history import find_series, record_confirmation
from archive_manager.services.move_history import get_move_destination, record_move_destinations

client = TestClient(app)


def test_settings_store_seeds_defaults_then_persists_across_instances(tmp_path: Path):
    first = AppSettingsStore(tmp_path)
    defaults, configured = first.read()
    assert defaults == DEFAULT_SETTINGS
    assert defaults["rename_format"] == "{series} #{issue} ({year})"
    assert defaults["issue_padding"] == 3
    assert defaults["volume_padding"] == 2
    assert defaults["identify_result_layout"] == "grid"
    assert defaults["auto_repair"] is False
    assert defaults["comicvine_search_include_title"] is True
    assert defaults["comicvine_match_to_official_series"] is False
    assert "comicvine_search_include_year" not in defaults
    assert configured is False
    assert first.stored_keys() == set()
    assert first.db_path.name == "settings.sqlite3"
    assert first.db_path.is_file()

    first.write({"rename_format": "{series} - {issue}", "issue_padding": 4, "volume_padding": 0})
    second = AppSettingsStore(tmp_path)
    saved, configured = second.read()
    assert configured is True
    assert saved["rename_format"] == "{series} - {issue}"
    assert saved["issue_padding"] == 4
    assert saved["volume_padding"] == 0
    assert second.stored_keys() == {"rename_format", "issue_padding", "volume_padding"}

    first.write({"identify_result_layout": "list", "auto_repair": True})
    saved_again, _ = AppSettingsStore(tmp_path).read()
    assert saved_again["identify_result_layout"] == "list"
    assert saved_again["auto_repair"] is True


def test_existing_settings_database_gets_new_search_defaults_without_losing_saved_values(tmp_path: Path):
    database = tmp_path / "settings.sqlite3"
    with sqlite3.connect(database) as connection:
        connection.execute("""
            CREATE TABLE app_settings (
                key TEXT PRIMARY KEY,
                value_json TEXT NOT NULL,
                is_configured INTEGER NOT NULL DEFAULT 0
                    CHECK (is_configured IN (0, 1))
            )
        """)
        connection.executemany(
            "INSERT INTO app_settings(key, value_json, is_configured) VALUES(?,?,1)",
            [
                ("rename_format", json.dumps("{series} - {issue}")),
                ("issue_padding", json.dumps(4)),
                ("comicvine_search_include_year", json.dumps(False)),
            ],
        )

    store = AppSettingsStore(tmp_path)
    settings, configured = store.read()

    assert configured is True
    assert settings["rename_format"] == "{series} - {issue}"
    assert settings["issue_padding"] == 4
    assert settings["comicvine_search_include_title"] is True
    assert settings["comicvine_match_to_official_series"] is False
    assert "comicvine_search_include_year" not in settings
    assert store.stored_keys() == {"rename_format", "issue_padding"}
    with sqlite3.connect(database) as connection:
        assert connection.execute("SELECT 1 FROM app_settings WHERE key='comicvine_search_include_year'").fetchone() is None


def test_settings_store_ignores_legacy_json_without_modifying_it(tmp_path: Path):
    legacy = tmp_path / "settings.json"
    legacy.write_text(
        '{"rename_format":"legacy value","issue_padding":5,"auto_repair":true}',
        encoding="utf-8",
    )

    store = AppSettingsStore(tmp_path)
    settings, configured = store.read()

    assert settings == DEFAULT_SETTINGS
    assert configured is False
    assert store.stored_keys() == set()
    assert legacy.is_file()
    assert legacy.read_text(encoding="utf-8").startswith("{\"rename_format\":\"legacy value\"")


def test_settings_api_reads_and_updates_sqlite_preferences(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(settings_store, "config_dir", tmp_path)
    monkeypatch.setattr(settings_store, "db_path", tmp_path / "settings.sqlite3")
    settings_store._initialize()

    initial = client.get("/api/settings")
    assert initial.status_code == 200
    assert initial.json()["configured"] is False
    assert initial.json()["settings"] == DEFAULT_SETTINGS

    saved = client.put("/api/settings", json={
        "rename_format": "{series} #{issue}",
        "issue_padding": 3,
        "volume_padding": 2,
        "auto_repair": True,
        "comicvine_search_include_title": False,
        "comicvine_match_to_official_series": True,
    })
    assert saved.status_code == 200
    assert saved.json()["configured"] is True
    assert saved.json()["settings"]["auto_repair"] is True
    assert saved.json()["settings"]["comicvine_search_include_title"] is False
    assert saved.json()["settings"]["comicvine_match_to_official_series"] is True
    assert "comicvine_search_include_year" not in saved.json()["settings"]
    assert client.get("/api/settings").json()["settings"]["rename_format"] == "{series} #{issue}"

    updated_preferences = client.put("/api/settings", json={
        "identify_result_layout": "list",
        "auto_repair": False,
    })
    assert updated_preferences.status_code == 200
    persisted = client.get("/api/settings").json()["settings"]
    assert persisted["identify_result_layout"] == "list"
    assert persisted["auto_repair"] is False
    assert persisted["comicvine_search_include_title"] is False
    assert persisted["comicvine_match_to_official_series"] is True
    assert "comicvine_search_include_year" not in persisted
    assert (tmp_path / "settings.sqlite3").is_file()


def test_settings_api_rejects_unsupported_padding():
    response = client.put("/api/settings", json={
        "rename_format": "{series} #{issue}",
        "issue_padding": 1,
        "volume_padding": 2,
    })
    assert response.status_code == 422



def test_application_database_bootstraps_all_application_owned_tables_idempotently(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(storage_paths, "default_data_root", lambda: tmp_path)
    first = AppSettingsStore(tmp_path)
    first.write({"rename_format": "{series} #{issue}"})
    record_confirmation(volume_id=9901, series_name="Persistent Series")
    record_move_destinations([("Persistent Series", "/comics/Persistent")])

    expected_tables = {
        "app_settings",
        "comicvine_series",
        "series_move_destinations",
    }
    with sqlite3.connect(first.db_path) as connection:
        tables = {
            row[0] for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }

    assert expected_tables <= tables

    with sqlite3.connect(first.db_path) as connection:
        indexes = {
            row[0] for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='index'"
            )
        }
    assert {"idx_cv_series_name", "idx_cv_series_last_used"} <= indexes

    second = AppSettingsStore(tmp_path)
    settings, configured = second.read()
    assert configured is True
    assert settings["rename_format"] == "{series} #{issue}"
    assert [row["volume_id"] for row in find_series("Persistent Series")] == [9901]
    assert get_move_destination("Persistent Series") == {
        "series_name": "Persistent Series",
        "destination": "/comics/Persistent",
    }

    with sqlite3.connect(second.db_path) as connection:
        integrity = connection.execute("PRAGMA integrity_check").fetchone()[0]
    assert integrity == "ok"
