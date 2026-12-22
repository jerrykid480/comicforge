from archive_manager.services.series_grouping import group_inspected_comics


def item(path, *, filename_metadata=None, comicinfo=None):
    metadata = comicinfo if comicinfo is not None else filename_metadata
    return {
        "path": path,
        "ok": True,
        "inspection": {
            "filename": path.rsplit("/", 1)[-1],
            "metadata": metadata,
            "metadata_source": "ComicInfo.xml" if comicinfo is not None else "Filename",
        },
    }


def test_groups_same_series_across_issue_numbers_and_folder_layouts():
    result = group_inspected_comics([
        item("Batman/Batman 001 (2024).cbz", filename_metadata={"series": "Batman", "issue_number": "001"}),
        item("Batman/Batman 002 (2024).cbz", filename_metadata={"series": "Batman", "issue_number": "002"}),
        item("Batman/Batman 003 (2024).cbr", filename_metadata={"series": "Batman", "issue_number": "003"}),
    ])

    assert len(result["groups"]) == 1
    group = result["groups"][0]
    assert group["series"] == "Batman"
    assert group["file_count"] == 3
    assert group["evidence_counts"]["filename"] == 3
    assert group["years"] == ["2024"]
    assert result["grouped_file_count"] == 3


def test_filename_series_wins_over_conflicting_comicinfo_and_is_reported():
    result = group_inspected_comics([
        item("Batman 001 (2024).cbz", comicinfo={"series": "Superman", "issue_number": "1"}),
        item("Batman 002 (2024).cbz", comicinfo={"series": "Batman", "issue_number": "2"}),
    ])

    group = result["groups"][0]
    first = group["files"][0]
    assert group["series"] == "Batman"
    assert group["has_conflicting_metadata"] is True
    assert {"source": "comicinfo", "value": "Superman"} in first["conflicts"]


def test_uses_comicinfo_when_filename_has_no_series_parse():
    result = group_inspected_comics([
        item("scan_a.cbz", comicinfo={"series": "The Flash", "issue_number": "1"}),
        item("scan_b.cbz", comicinfo={"series": "The Flash", "issue_number": "2"}),
    ])

    assert [group["series"] for group in result["groups"]] == ["The Flash"]
    assert result["groups"][0]["evidence_counts"]["comicinfo"] == 2


def test_does_not_create_single_file_groups_or_group_unrelated_series():
    result = group_inspected_comics([
        item("Batman 001.cbz", filename_metadata={"series": "Batman"}),
        item("Superman 001.cbz", filename_metadata={"series": "Superman"}),
        {"path": "broken.cbz", "ok": False, "error": "bad archive"},
    ])

    assert result["groups"] == []
    assert len(result["ungrouped"]) == 2
    assert result["unclassified_file_count"] == 0


def test_folder_name_can_group_files_when_metadata_and_filename_are_absent():
    result = group_inspected_comics([
        {"path": "Wonder Woman/scan-a.cbz", "ok": True, "inspection": {"metadata": None, "metadata_source": None}},
        {"path": "Wonder Woman/scan-b.cbz", "ok": True, "inspection": {"metadata": None, "metadata_source": None}},
    ])

    assert result["groups"][0]["series"] == "Wonder Woman"
    assert result["groups"][0]["evidence_counts"]["folder"] == 2
