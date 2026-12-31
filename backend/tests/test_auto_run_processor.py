from pathlib import Path
from contextlib import contextmanager

from archive_manager.services import auto_run_processor as processor
from archive_manager.services.file_fingerprint import file_fingerprint
from archive_manager.services.identification_workflow import build_identified_metadata


def test_backend_auto_run_reuses_matching_rules_and_save_service(tmp_path: Path, monkeypatch):
    comic = tmp_path / "Batman 001 (2024).cbz"
    comic.write_bytes(b"archive")
    fingerprint = file_fingerprint(comic)
    baseline = {
        "series": "Batman",
        "official_series": "The Batman",
        "issue_number": "1",
        "official_issue": "2",
        "year": "2024",
        "publisher": "DC Comics",
        "title": "Night of the Owls",
        "pages": [
            {"image": 0, "type": "FrontCover", "double_page": True, "image_size": 100, "image_width": 900, "image_height": 1400},
            {"image": 1, "type": "Story", "double_page": False, "image_size": 200, "image_width": 1800, "image_height": 1200},
        ],
        "notes": (
            "Scraped metadata from ComicVine [CVDB199].\n"
            "Tagged with ComicForge 2.0.0 using info from Comic Vine on 2026-12-25 12:00:00. "
            "[Volume ID 100] [Issue ID 199] [ComicInfo Schema v2.0]\n"
            "Tagged with ComicForge 2.0.0 using info from Comic Vine on 2026-12-25 12:01:00. "
            "[Volume ID 100] [Issue ID 198] [ComicInfo Schema v2.0]"
        ),
    }
    volume = {
        "id": 100,
        "name": "Batman: The Dark Knight Returns",
        "start_year": 2024,
        "count_of_issues": 50,
        "publisher": {"name": "DC Comics"},
    }
    issue = {
        "id": 200,
        "issue_number": "2",
        "name": "First Issue",
        "cover_date": "2024-01-01",
        "deck": "A first issue.",
        "volume": {"id": 100},
    }
    saved = {}

    lock_state = {"held": False}

    @contextmanager
    def tracking_archive_lock():
        lock_state["held"] = True
        try:
            yield
        finally:
            lock_state["held"] = False

    def fingerprint_while_locked(path):
        assert lock_state["held"], "archive fingerprint checks must be protected from manual writes"
        return file_fingerprint(path)

    monkeypatch.setattr(processor, "archive_write_lock", tracking_archive_lock)
    monkeypatch.setattr(processor, "safe_mapped_path", lambda _path: comic)
    monkeypatch.setattr(processor, "file_fingerprint", fingerprint_while_locked)
    monkeypatch.setattr(
        processor, "inspect_mapped_comics",
        lambda *_args: (_ for _ in ()).throw(AssertionError("Auto Run must not inspect the archive")),
        raising=False,
    )
    search_requests = []
    issue_requests = []
    monkeypatch.setattr(
        processor.settings_store, "read",
        lambda: ({"comicvine_search_include_title": True, "comicvine_match_to_official_series": True}, True),
    )

    def fake_search_volumes(request):
        search_requests.append(request)
        return {
            "candidates": [{
                "volume": volume,
                "score": 80,
                "evidence": [{"code": "series_title", "status": "exact"}],
            }],
            "saved_id_verification": {"verified": False},
        }

    monkeypatch.setattr(processor, "search_volumes", fake_search_volumes)
    def fake_search_volume_issues(request):
        issue_requests.append(request)
        return {
            "candidates": [{
                "issue": issue,
                "cover_verification": {"status": "unavailable"},
                "evidence": [],
            }],
            "pagination_complete": True,
        }
    monkeypatch.setattr(processor, "search_volume_issues", fake_search_volume_issues)
    monkeypatch.setattr(processor, "get_issue_metadata", lambda _request: {
        "metadata": {"title": "First Issue", "summary": "A first issue."},
    })

    def fake_save(path, updates, series_year):
        saved.update(path=path, updates=updates, series_year=series_year)
        return {"inspection": {"metadata": updates}, "path": path}

    monkeypatch.setattr(processor, "save_comic_metadata", fake_save)

    activity_messages = []
    result = processor.process_auto_run_item(
        {"options": {"dry_run": False, "include_title_in_query": False}},
        {
            "path": comic.name,
            "file_fingerprint": fingerprint,
            "snapshot": {"startingMetadata": baseline, "inspectionContext": {"metadataSource": "ComicInfo.xml", "filenameDerivedFields": ["series", "issue_number"]}},
        },
        progress_callback=activity_messages.append,
    )

    assert activity_messages
    assert activity_messages[0] == "Searching ComicVine for series: The Batman"
    assert len(search_requests) == 1
    assert search_requests[0].query == "The Batman"
    assert search_requests[0].title == "Night of the Owls"
    assert search_requests[0].provider_query == "The Batman 2024"
    assert search_requests[0].issue_number == "2"
    assert issue_requests[0].issue_number == "2"
    assert activity_messages[-1] == "Metadata saved and archive verification completed."
    assert result["status"] == "saved"
    assert saved["path"] == comic.name
    assert saved["updates"]["title"] == "First Issue"
    # Auto Run builds complete writer input, so preserving Series means retaining
    # its existing value rather than omitting the field from the final save payload.
    assert saved["updates"]["series"] == "Batman"
    assert saved["updates"]["official_series"] == "Batman: The Dark Knight Returns"
    assert saved["updates"]["issue_number"] == "1"
    assert saved["updates"]["official_issue"] == "2"
    assert "writer" in saved["updates"] and saved["updates"]["writer"] is None
    assert "page_count" in saved["updates"] and saved["updates"]["page_count"] is None
    assert saved["updates"]["pages"] == baseline["pages"]
    assert saved["updates"]["pages"][0]["double_page"] is True
    assert saved["updates"]["pages"][1]["double_page"] is False
    assert saved["updates"]["notes"].startswith("Tagged with ")
    assert saved["updates"]["notes"].count("Tagged with ComicForge") == 1
    assert "Scraped metadata" not in saved["updates"]["notes"]
    assert "[Volume ID 100] [Issue ID 200]" in saved["updates"]["notes"]
    assert result["result"]["inspection"]["metadata"] == saved["updates"]


def test_backend_auto_run_dry_run_does_not_write(tmp_path: Path, monkeypatch):
    comic = tmp_path / "Batman 001 (2024).cbz"
    comic.write_bytes(b"archive")
    baseline = {
        "series": "Batman", "issue_number": "1", "year": "2024",
        "notes": "Scraped metadata from ComicVine [CVDB199]",
    }
    volume = {"id": 100, "name": "Batman", "start_year": 2024}
    issue = {
        "id": 200, "issue_number": "1", "name": "First Issue",
        "cover_date": "2024-01-01", "volume": {"id": 100},
    }

    monkeypatch.setattr(processor, "safe_mapped_path", lambda _path: comic)
    monkeypatch.setattr(
        processor, "inspect_mapped_comics",
        lambda *_args: (_ for _ in ()).throw(AssertionError("Dry Run must not inspect the archive")),
        raising=False,
    )
    monkeypatch.setattr(processor, "search_volumes", lambda _request: {
        "candidates": [{
            "volume": volume, "score": 80,
            "evidence": [{"code": "series_title", "status": "exact"}],
        }],
        "saved_id_verification": {"verified": False},
    })
    monkeypatch.setattr(processor, "search_volume_issues", lambda _request: {
        "candidates": [{
            "issue": issue, "cover_verification": {"status": "unavailable"},
            "evidence": [],
        }],
    })
    monkeypatch.setattr(processor, "get_issue_metadata", lambda _request: {"metadata": {}})
    monkeypatch.setattr(
        processor, "save_comic_metadata",
        lambda *_args: (_ for _ in ()).throw(AssertionError("Dry Run must not write")),
    )

    result = processor.process_auto_run_item(
        {"options": {"dry_run": True}},
        {
            "path": comic.name,
            "file_fingerprint": file_fingerprint(comic),
            "snapshot": {"startingMetadata": baseline, "inspectionContext": {"metadataSource": "ComicInfo.xml", "filenameDerivedFields": []}},
        },
    )
    assert result["status"] == "unchanged"
    assert result["result"]["outcome"] == "changes"
    assert result["result"]["proposed_updates"]
    assert result["result"]["proposed_updates"]["notes"].count("Tagged with ComicForge") == 1
    assert "Scraped metadata" not in result["result"]["proposed_updates"]["notes"]
    assert baseline["notes"] == "Scraped metadata from ComicVine [CVDB199]"



def test_queued_fingerprint_is_checked_after_archive_write_lock_is_acquired(tmp_path: Path, monkeypatch):
    comic = tmp_path / "Batman 001 (2024).cbz"
    comic.write_bytes(b"queued archive")
    queued_fingerprint = file_fingerprint(comic)
    inspection_called = False

    @contextmanager
    def save_during_lock_acquisition():
        # Simulate a manual save that wins the race before Auto Run acquires
        # the shared lock.
        comic.write_bytes(b"manually updated archive")
        yield

    def unexpected_inspection(_request):
        nonlocal inspection_called
        inspection_called = True
        raise AssertionError("Changed archive must be rejected before inspection")

    monkeypatch.setattr(processor, "archive_write_lock", save_during_lock_acquisition)
    monkeypatch.setattr(processor, "safe_mapped_path", lambda _path: comic)
    monkeypatch.setattr(processor, "inspect_mapped_comics", unexpected_inspection, raising=False)

    result = processor.process_auto_run_item(
        {"options": {"dry_run": False}},
        {
            "path": comic.name,
            "file_fingerprint": queued_fingerprint,
            "snapshot": {"startingMetadata": {"series": "Batman"}, "inspectionContext": {"metadataSource": "ComicInfo.xml", "filenameDerivedFields": []}},
        },
    )

    assert result["status"] == "failed"
    assert "changed after Auto Run was queued" in result["error"]
    assert inspection_called is False


def test_queued_fingerprint_rejects_same_size_replacement_with_preserved_mtime(tmp_path: Path, monkeypatch):
    import os

    comic = tmp_path / "Batman 001 (2024).cbz"
    comic.write_bytes(b"original archive")
    original_stat = comic.stat()
    queued_fingerprint = file_fingerprint(comic)

    replacement = tmp_path / "replacement.cbz"
    replacement.write_bytes(b"replaced archive")
    assert replacement.stat().st_size == original_stat.st_size
    os.utime(replacement, ns=(original_stat.st_atime_ns, original_stat.st_mtime_ns))
    os.replace(replacement, comic)
    assert comic.stat().st_mtime_ns == original_stat.st_mtime_ns

    inspection_called = False

    def unexpected_inspection(_request):
        nonlocal inspection_called
        inspection_called = True
        raise AssertionError("A replaced archive must be rejected before inspection")

    monkeypatch.setattr(processor, "safe_mapped_path", lambda _path: comic)
    monkeypatch.setattr(processor, "inspect_mapped_comics", unexpected_inspection, raising=False)

    result = processor.process_auto_run_item(
        {"options": {"dry_run": False}},
        {
            "path": comic.name,
            "file_fingerprint": queued_fingerprint,
            "snapshot": {"startingMetadata": {"series": "Batman"}, "inspectionContext": {"metadataSource": "ComicInfo.xml", "filenameDerivedFields": []}},
        },
    )

    assert result["status"] == "failed"
    assert "changed after Auto Run was queued" in result["error"]
    assert inspection_called is False



def test_backend_auto_run_unmatched_item_does_not_write_or_replace_notes(tmp_path: Path, monkeypatch):
    comic = tmp_path / "Batman 001 (2024).cbz"
    comic.write_bytes(b"archive")
    baseline = {
        "series": "Batman", "issue_number": "1",
        "notes": "Keep this existing note when no match is found.",
    }
    monkeypatch.setattr(processor, "safe_mapped_path", lambda _path: comic)
    monkeypatch.setattr(
        processor, "inspect_mapped_comics",
        lambda *_args: (_ for _ in ()).throw(AssertionError("Unmatched items must not inspect the archive")),
        raising=False,
    )
    monkeypatch.setattr(processor, "search_volumes", lambda _request: {"candidates": []})
    monkeypatch.setattr(
        processor, "save_comic_metadata",
        lambda *_args: (_ for _ in ()).throw(AssertionError("Unmatched items must not write")),
    )

    result = processor.process_auto_run_item(
        {"options": {"dry_run": False}},
        {"path": comic.name, "file_fingerprint": file_fingerprint(comic),
         "snapshot": {"startingMetadata": baseline, "inspectionContext": {"metadataSource": "ComicInfo.xml", "filenameDerivedFields": []}}},
    )

    assert result["status"] == "unmatched"
    assert baseline["notes"] == "Keep this existing note when no match is found."


def test_shared_match_destination_applies_to_official_series_and_issue():
    existing = {
        "series": "Batman",
        "issue_number": "1-2",
        "official_series": "The Batman",
        "official_issue": "2",
    }
    volume = {"id": 100, "name": "Batman: The Dark Knight Returns"}
    issue = {"id": 200, "issue_number": "2", "name": "Collected Edition"}

    official = build_identified_metadata(
        existing, volume, issue, match_to_official_series=True,
    )
    assert "series" not in official
    assert official["official_series"] == "Batman: The Dark Knight Returns"
    assert "issue_number" not in official
    assert official["official_issue"] == "2"

    standard = build_identified_metadata(
        existing, volume, issue, match_to_official_series=False,
    )
    assert standard["series"] == "Batman: The Dark Knight Returns"
    assert standard["issue_number"] == "2"
    assert "official_issue" not in standard
