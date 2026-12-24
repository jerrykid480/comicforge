from pathlib import Path

from archive_manager.services.storage_paths import APPLICATION_ID, StoragePaths


def test_storage_identity_and_locations_are_product_neutral(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("ARCHIVE_MANAGER_DATA_DIR", str(tmp_path / "configured"))
    paths = StoragePaths()

    assert APPLICATION_ID == "archive-manager"
    assert paths.root == tmp_path / "configured"
    assert paths.settings_file == tmp_path / "configured" / "settings.json"
    assert paths.cache_database == tmp_path / "configured" / "cache" / "application.sqlite3"


def test_default_storage_root_is_inside_mapped_data_directory(monkeypatch):
    monkeypatch.delenv("ARCHIVE_MANAGER_DATA_DIR", raising=False)

    paths = StoragePaths()

    assert paths.root == Path("/app/data/archive-manager")
    assert paths.settings_file == Path("/app/data/archive-manager/settings.json")
    assert paths.cache_database == Path("/app/data/archive-manager/cache/application.sqlite3")
    assert paths.jobs_database == Path("/app/data/archive-manager/jobs/jobs.sqlite3")


def test_explicit_storage_root_is_used_without_product_name(tmp_path: Path):
    paths = StoragePaths(tmp_path / "data")
    paths.ensure_directories()

    assert paths.settings_file.parent == tmp_path / "data"
    assert paths.cache_database.parent.is_dir()
    assert "ComicForge" not in str(paths.root)
    assert "ComicSmith" not in str(paths.root)
