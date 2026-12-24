from pathlib import Path

from archive_manager.services.storage_paths import (
    APPLICATION_ID,
    DEFAULT_DATA_DIRECTORY,
    StoragePaths,
    default_data_root,
)


def test_default_storage_location_comes_from_product_branding():
    assert APPLICATION_ID == "comicforge"
    assert DEFAULT_DATA_DIRECTORY == "comicforge"
    assert default_data_root() == Path("/config/comicforge")
    assert StoragePaths().root == Path("/config/comicforge")


def test_explicit_storage_root_is_used(tmp_path: Path):
    paths = StoragePaths(tmp_path / "data")
    paths.ensure_directories()

    assert paths.root == tmp_path / "data"
    assert paths.settings_file == tmp_path / "data" / "settings.json"
    assert paths.cache_database == tmp_path / "data" / "cache" / "application.sqlite3"
    assert paths.jobs_database == tmp_path / "data" / "jobs" / "jobs.sqlite3"
    assert paths.cache_database.parent.is_dir()
    assert paths.jobs_database.parent.is_dir()
