from pathlib import Path
import sqlite3

from comicsmith.services.cache_store import CacheStore
from comicsmith.services.identification_history import (
    find_series, record_confirmation, update_series_start_year,
)


def test_confirmed_series_identity_persists_in_existing_cache_database(tmp_path, monkeypatch):
    monkeypatch.setenv("COMICSMITH_CONFIG_DIR", str(tmp_path))
    store = CacheStore()
    assert record_confirmation(
        volume_id=4050, series_name="Absolute Batman",
        publisher="DC Comics", series_start_year="2024",
    )

    matches = find_series("Absolute Batman", "DC Comics")
    assert len(matches) == 1
    assert matches[0]["volume_id"] == 4050
    assert matches[0]["series_name"] == "Absolute Batman"

    # Clearing temporary cache entries must not remove permanent series history.
    store.put_json("series_search", "temporary", {"result": "cached"})
    assert store.clear() == 1
    assert find_series("Absolute Batman", "DC Comics")[0]["volume_id"] == 4050

    database_path = Path(store.db_path)
    assert database_path == tmp_path / "cache" / "comicsmith_cache.sqlite3"
    with sqlite3.connect(database_path) as connection:
        tables = {row[0] for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        )}
    assert "comicvine_series" in tables
    assert "comicvine_issues" not in tables


def test_different_volume_ids_remain_separate_series_runs(tmp_path, monkeypatch):
    monkeypatch.setenv("COMICSMITH_CONFIG_DIR", str(tmp_path))
    record_confirmation(volume_id=100, series_name="Batman",
                        publisher="DC Comics", series_start_year="2016")
    record_confirmation(volume_id=200, series_name="Batman",
                        publisher="DC Comics", series_start_year="2025")
    matches = find_series("Batman", "DC Comics")
    assert {item["volume_id"] for item in matches} == {100, 200}
    assert {item["series_start_year"] for item in matches} == {"2016", "2025"}


def test_invalid_or_incomplete_identification_is_not_persisted(tmp_path, monkeypatch):
    monkeypatch.setenv("COMICSMITH_CONFIG_DIR", str(tmp_path))
    assert not record_confirmation(volume_id=0, series_name="Batman")
    assert not record_confirmation(volume_id=100, series_name="")
    assert find_series("Batman") == []


def test_series_start_year_can_be_refreshed(tmp_path, monkeypatch):
    monkeypatch.setenv("COMICSMITH_CONFIG_DIR", str(tmp_path))
    record_confirmation(volume_id=100, series_name="Batman")
    update_series_start_year(100, "2025")
    assert find_series("Batman")[0]["series_start_year"] == "2025"
