from pathlib import Path
import sqlite3

from archive_manager.services.cache_store import CacheStore
from archive_manager.services.app_settings import AppSettingsStore
from archive_manager.services import storage_paths
from archive_manager.services.identification_history import (
    find_series, mark_series_used, record_confirmation, update_series_start_year,
)


def test_confirmed_series_identity_persists_in_application_database(tmp_path, monkeypatch):
    monkeypatch.setattr(storage_paths, "default_data_root", lambda: tmp_path)
    AppSettingsStore(tmp_path)
    store = CacheStore()
    assert record_confirmation(
        volume_id=4050, series_name="Absolute Batman",
        publisher="DC Comics", series_start_year="2024",
    )

    matches = find_series("Absolute Batman", "DC Comics")
    assert len(matches) == 1
    assert matches[0]["volume_id"] == 4050
    assert matches[0]["series_name"] == "Absolute Batman"

    # Clearing temporary cache entries must not remove application-owned history.
    store.put_json("series_search", "temporary", {"result": "cached"})
    assert store.clear() == 1
    assert find_series("Absolute Batman", "DC Comics")[0]["volume_id"] == 4050

    database_path = tmp_path / "settings.sqlite3"
    assert database_path.is_file()
    assert Path(store.db_path) == tmp_path / "cache" / "application.sqlite3"
    with sqlite3.connect(database_path) as connection:
        tables = {row[0] for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        )}
    assert "comicvine_series" in tables
    assert "comicvine_issues" not in tables

    with sqlite3.connect(store.db_path) as connection:
        cache_tables = {row[0] for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        )}
    assert "comicvine_series" not in cache_tables


def test_different_volume_ids_remain_separate_series_runs(tmp_path, monkeypatch):
    monkeypatch.setattr(storage_paths, "default_data_root", lambda: tmp_path)
    AppSettingsStore(tmp_path)
    record_confirmation(volume_id=100, series_name="Batman",
                        publisher="DC Comics", series_start_year="2016")
    record_confirmation(volume_id=200, series_name="Batman",
                        publisher="DC Comics", series_start_year="2025")
    matches = find_series("Batman", "DC Comics")
    assert {item["volume_id"] for item in matches} == {100, 200}
    assert {item["series_start_year"] for item in matches} == {"2016", "2025"}


def test_invalid_or_incomplete_identification_is_not_persisted(tmp_path, monkeypatch):
    monkeypatch.setattr(storage_paths, "default_data_root", lambda: tmp_path)
    AppSettingsStore(tmp_path)
    assert not record_confirmation(volume_id=0, series_name="Batman")
    assert not record_confirmation(volume_id=100, series_name="")
    assert find_series("Batman") == []


def test_series_start_year_can_be_refreshed(tmp_path, monkeypatch):
    monkeypatch.setattr(storage_paths, "default_data_root", lambda: tmp_path)
    AppSettingsStore(tmp_path)
    record_confirmation(volume_id=100, series_name="Batman")
    update_series_start_year(100, "2025")
    assert find_series("Batman")[0]["series_start_year"] == "2025"



def test_series_history_expires_after_one_year_of_inactivity(tmp_path, monkeypatch):
    monkeypatch.setattr(storage_paths, "default_data_root", lambda: tmp_path)
    AppSettingsStore(tmp_path)
    record_confirmation(volume_id=300, series_name="Old Series")
    database_path = tmp_path / "cache" / "application.sqlite3"
    with sqlite3.connect(database_path) as connection:
        connection.execute(
            "UPDATE comicvine_series SET last_used_at=datetime('now', '-366 days') WHERE volume_id=300"
        )

    assert find_series("Old Series") == []
    with sqlite3.connect(database_path) as connection:
        assert connection.execute(
            "SELECT COUNT(*) FROM comicvine_series WHERE volume_id=300"
        ).fetchone()[0] == 0


def test_verified_use_refreshes_series_history_inactivity_timestamp(tmp_path, monkeypatch):
    monkeypatch.setattr(storage_paths, "default_data_root", lambda: tmp_path)
    AppSettingsStore(tmp_path)
    record_confirmation(volume_id=301, series_name="Active Series")
    database_path = tmp_path / "cache" / "application.sqlite3"
    with sqlite3.connect(database_path) as connection:
        connection.execute(
            "UPDATE comicvine_series SET last_used_at=datetime('now', '-300 days') WHERE volume_id=301"
        )

    mark_series_used(301)
    matches = find_series("Active Series")
    assert len(matches) == 1
    assert matches[0]["volume_id"] == 301
    with sqlite3.connect(database_path) as connection:
        last_used = connection.execute(
            "SELECT last_used_at FROM comicvine_series WHERE volume_id=301"
        ).fetchone()[0]
    with sqlite3.connect(database_path) as connection:
        assert connection.execute(
            "SELECT last_used_at >= datetime('now', '-1 day') FROM comicvine_series WHERE volume_id=301"
        ).fetchone()[0] == 1


def test_history_preserves_leading_article_and_normalizes_punctuation(tmp_path, monkeypatch):
    monkeypatch.setattr(storage_paths, "default_data_root", lambda: tmp_path)
    AppSettingsStore(tmp_path)
    record_confirmation(volume_id=701, series_name="The Amazing Spider-Man")
    matches = find_series("The Amazing Spider Man!")
    assert [item["volume_id"] for item in matches] == [701]
    assert find_series("Amazing Spider Man!") == []


def test_series_history_distinguishes_meaningful_leading_article_and_repositions_trailing_article(tmp_path, monkeypatch):
    monkeypatch.setattr(storage_paths, "default_data_root", lambda: tmp_path)
    AppSettingsStore(tmp_path)
    record_confirmation(volume_id=801, series_name="Batman")
    record_confirmation(volume_id=802, series_name="The Batman")
    record_confirmation(volume_id=803, series_name="Batman, The")

    assert [item["volume_id"] for item in find_series("Batman")] == [801]
    assert {item["volume_id"] for item in find_series("The Batman")} == {802, 803}
    assert {item["volume_id"] for item in find_series("Batman, The")} == {802, 803}


def test_series_history_matches_unicode_titles_without_tmnt_expansion(tmp_path, monkeypatch):
    monkeypatch.setattr(storage_paths, "default_data_root", lambda: tmp_path)
    AppSettingsStore(tmp_path)
    record_confirmation(volume_id=811, series_name="ドラゴンボール")
    record_confirmation(volume_id=812, series_name="Ñandú")
    record_confirmation(volume_id=813, series_name="Teenage Mutant Ninja Turtles")

    assert [item["volume_id"] for item in find_series("ドラゴンボール")] == [811]
    assert [item["volume_id"] for item in find_series("Nandu")] == [812]
    assert [item["volume_id"] for item in find_series("Teenage Mutant Ninja Turtles")] == [813]
    assert find_series("TMNT") == []


def test_series_history_matches_year_qualified_series_titles(tmp_path, monkeypatch):
    monkeypatch.setattr(storage_paths, "default_data_root", lambda: tmp_path)
    AppSettingsStore(tmp_path)
    record_confirmation(volume_id=821, series_name="Nightwing (2016)")
    assert [item["volume_id"] for item in find_series("Nightwing")] == [821]
