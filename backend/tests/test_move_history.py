from __future__ import annotations

import sqlite3

from archive_manager.services import storage_paths
from archive_manager.services.app_settings import AppSettingsStore
from archive_manager.services.cache_store import CacheStore
from archive_manager.services.move_history import (
    get_move_destination,
    get_move_destinations,
    normalize_move_series,
    record_move_destinations,
)


def test_move_history_uses_application_database_and_survives_cache_clear(tmp_path, monkeypatch):
    monkeypatch.setattr(storage_paths, "default_data_root", lambda: tmp_path)
    AppSettingsStore(tmp_path)
    cache = CacheStore(tmp_path)

    assert record_move_destinations([("The Batman", "/comics/Batman")]) == ["the batman"]
    assert get_move_destination("  THE   BATMAN ") == {
        "series_name": "The Batman",
        "destination": "/comics/Batman",
    }

    cache_path = cache.db_path
    with sqlite3.connect(cache_path) as connection:
        tables = {
            row[0] for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
    assert "series_move_destinations" not in tables

    with sqlite3.connect(tmp_path / "settings.sqlite3") as connection:
        application_tables = {row[0] for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        )}
    assert "series_move_destinations" in application_tables

    cache.put_json("series_search", "temporary", {"result": "cached"})
    assert cache.clear() == 1
    assert get_move_destination("The Batman") == {
        "series_name": "The Batman",
        "destination": "/comics/Batman",
    }


def test_move_history_preserves_conservative_normalization():
    assert normalize_move_series(" Batman, The ") == "batman, the"
    assert normalize_move_series("The Batman") == "the batman"
    assert normalize_move_series("  NIGHTWING   (2016) ") == "nightwing (2016)"


def test_move_history_does_not_choose_between_multiple_batch_destinations(tmp_path, monkeypatch):
    monkeypatch.setattr(storage_paths, "default_data_root", lambda: tmp_path)
    AppSettingsStore(tmp_path)
    record_move_destinations([("Batman", "/comics/old")])

    updated = record_move_destinations([
        ("Batman", "/comics/one"),
        (" BATMAN ", "/comics/two"),
    ])

    assert updated == []
    assert get_move_destination("Batman") == {
        "series_name": "Batman",
        "destination": "/comics/old",
    }


def test_move_history_updates_single_destination_for_series(tmp_path, monkeypatch):
    monkeypatch.setattr(storage_paths, "default_data_root", lambda: tmp_path)
    AppSettingsStore(tmp_path)

    updated = record_move_destinations([
        ("Batman", "/comics/DC"),
        (" BATMAN ", "/comics/DC"),
    ])

    assert updated == ["batman"]
    assert get_move_destination("Batman") == {
        "series_name": "Batman",
        "destination": "/comics/DC",
    }


def test_move_history_bulk_lookup_uses_one_result_per_normalized_series(tmp_path, monkeypatch):
    monkeypatch.setattr(storage_paths, "default_data_root", lambda: tmp_path)
    AppSettingsStore(tmp_path)
    record_move_destinations([
        ("Batman", "/comics/DC"),
        ("Nightwing", "/comics/DC"),
    ])

    assert get_move_destinations(["Batman", " BATMAN ", "Nightwing"]) == {
        "batman": {"series_name": "Batman", "destination": "/comics/DC"},
        "nightwing": {"series_name": "Nightwing", "destination": "/comics/DC"},
    }
