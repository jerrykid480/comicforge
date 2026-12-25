from pathlib import Path

from fastapi.testclient import TestClient

from archive_manager.api.settings import settings_store
from archive_manager.main import app
from archive_manager.services.app_settings import AppSettingsStore, DEFAULT_SETTINGS

client = TestClient(app)


def test_settings_store_defaults_then_persists_across_instances(tmp_path: Path):
    first = AppSettingsStore(tmp_path)
    defaults, configured = first.read()
    assert defaults == DEFAULT_SETTINGS
    assert defaults["identify_result_layout"] == "grid"
    assert defaults["auto_repair"] is False
    assert configured is False

    first.write({"rename_format": "{series} - {issue}", "issue_padding": 4, "volume_padding": 0})
    second = AppSettingsStore(tmp_path)
    saved, configured = second.read()
    assert configured is True
    assert saved["rename_format"] == "{series} - {issue}"
    assert saved["issue_padding"] == 4
    assert saved["volume_padding"] == 0
    first.write({"identify_result_layout": "list", "auto_repair": True})
    saved_again, _ = AppSettingsStore(tmp_path).read()
    assert saved_again["identify_result_layout"] == "list"
    assert saved_again["auto_repair"] is True


def test_settings_api_reads_and_updates_persistent_preferences(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(settings_store, "config_dir", tmp_path)
    monkeypatch.setattr(settings_store, "path", tmp_path / "settings.json")

    initial = client.get("/api/settings")
    assert initial.status_code == 200
    assert initial.json()["configured"] is False
    assert initial.json()["settings"]["auto_repair"] is False

    saved = client.put("/api/settings", json={
        "rename_format": "{series} #{issue}",
        "issue_padding": 3,
        "volume_padding": 2,
        "auto_repair": True,
    })
    assert saved.status_code == 200
    assert saved.json()["configured"] is True
    assert saved.json()["settings"]["auto_repair"] is True
    assert client.get("/api/settings").json()["settings"]["rename_format"] == "{series} #{issue}"
    updated_preferences = client.put("/api/settings", json={
        "identify_result_layout": "list",
        "auto_repair": False,
    })
    assert updated_preferences.status_code == 200
    persisted = client.get("/api/settings").json()["settings"]
    assert persisted["identify_result_layout"] == "list"
    assert persisted["auto_repair"] is False


def test_settings_api_rejects_unsupported_padding():
    response = client.put("/api/settings", json={
        "rename_format": "{series} #{issue}",
        "issue_padding": 1,
        "volume_padding": 2,
    })
    assert response.status_code == 422
