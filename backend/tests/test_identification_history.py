from pathlib import Path

from comicsmith.services.identification_history import (
    find_series, get_issue, record_confirmation,
)


def test_confirmed_series_and_issue_ids_persist_without_cache_expiry(tmp_path, monkeypatch):
    monkeypatch.setenv("COMICSMITH_CONFIG_DIR", str(tmp_path))
    assert record_confirmation(
        volume_id=4050, issue_id=4000, series_name="Absolute Batman",
        publisher="DC Comics", issue_number="1", issue_year="2026",
        file_path="Absolute Batman/Absolute Batman 001.cbz",
    )
    matches = find_series("Absolute Batman", "DC Comics")
    assert len(matches) == 1
    assert matches[0]["volume_id"] == 4050
    assert matches[0]["confirmed_issue_count"] == 1
    issue = get_issue(4000)
    assert issue["volume_id"] == 4050
    assert issue["issue_year"] == "2026"
    assert issue["series_name"] == "Absolute Batman"


def test_different_volume_ids_remain_separate_series_runs(tmp_path, monkeypatch):
    monkeypatch.setenv("COMICSMITH_CONFIG_DIR", str(tmp_path))
    record_confirmation(volume_id=100, issue_id=1001, series_name="Batman",
                        publisher="DC Comics", series_start_year="2016",
                        issue_number="1", issue_year="2016")
    record_confirmation(volume_id=200, issue_id=2001, series_name="Batman",
                        publisher="DC Comics", series_start_year="2025",
                        issue_number="1", issue_year="2025")
    matches = find_series("Batman", "DC Comics")
    assert {item["volume_id"] for item in matches} == {100, 200}
    assert {item["series_start_year"] for item in matches} == {"2016", "2025"}


def test_invalid_or_incomplete_identification_is_not_persisted(tmp_path, monkeypatch):
    monkeypatch.setenv("COMICSMITH_CONFIG_DIR", str(tmp_path))
    assert not record_confirmation(volume_id=0, issue_id=10, series_name="Batman")
    assert not record_confirmation(volume_id=100, issue_id=None, series_name="Batman")
    assert find_series("Batman") == []
