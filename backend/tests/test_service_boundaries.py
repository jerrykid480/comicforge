"""Regression checks for the backend service/API dependency boundary."""

from pathlib import Path


BACKEND_ROOT = Path(__file__).resolve().parents[1]
SERVICE_MODULES = (
    "services/application_errors.py",
    "services/app_contract.py",
    "services/job_contract.py",
    "services/file_fingerprint.py",
    "services/auto_run_processor.py",
    "services/cache_store.py",
    "services/cache.py",
    "services/comic_inspection.py",
    "services/identification_engine.py",
    "services/mapped_paths.py",
    "services/metadata_save.py",
    "services/move.py",
    "services/rename.py",
)


def test_service_modules_do_not_import_fastapi_or_api_modules():
    for relative_path in SERVICE_MODULES:
        source = (BACKEND_ROOT / "archive_manager" / relative_path).read_text(encoding="utf-8")
        assert "from fastapi" not in source, relative_path
        assert "import fastapi" not in source, relative_path
        assert "archive_manager.api" not in source, relative_path


def test_auto_run_processor_does_not_import_api_modules():
    source = (BACKEND_ROOT / "archive_manager/services/auto_run_processor.py").read_text(encoding="utf-8")
    assert "archive_manager.api" not in source
