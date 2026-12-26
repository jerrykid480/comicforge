from pathlib import Path

from archive_manager.services.storage_paths import (
    APPLICATION_ID,
    StoragePaths,
    default_data_root,
)


def test_default_storage_location_is_the_config_mount():
    assert APPLICATION_ID == "comicforge"
    assert default_data_root() == Path("/config")
    assert StoragePaths().root == Path("/config")
    assert StoragePaths().settings_database == Path("/config/settings.sqlite3")
    assert StoragePaths().cache_directory == Path("/config/cache")
    assert StoragePaths().jobs_directory == Path("/config/jobs")


def test_explicit_storage_root_is_used(tmp_path: Path):
    paths = StoragePaths(tmp_path / "data")
    paths.ensure_directories()

    assert paths.root == tmp_path / "data"
    assert paths.settings_database == tmp_path / "data" / "settings.sqlite3"
    assert paths.cache_database == tmp_path / "data" / "cache" / "application.sqlite3"
    assert paths.jobs_database == tmp_path / "data" / "jobs" / "jobs.sqlite3"
    assert paths.cache_database.parent.is_dir()
    assert paths.jobs_database.parent.is_dir()
