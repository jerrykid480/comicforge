from archive_manager.services.metadata_comparison import (
    build_metadata_updates,
    compare_metadata,
)


def test_generated_notes_version_change_is_a_metadata_change():
    previous = (
        "Tagged with ComicForge 1.2.1 using info from Comic Vine on "
        "2026-12-22 23:51:53. [Volume ID 179053] [Issue ID 1204479] "
        "[ComicInfo Schema v2.0]"
    )
    current = previous.replace("1.2.1", "2.0.1")
    result = compare_metadata({"notes": previous}, {"notes": current})
    assert result["has_changes"] is True
    assert result["changed_fields"] == ["notes"]


def test_generated_notes_timestamp_only_change_is_ignored():
    previous = (
        "Tagged with ComicForge 1.2.1 using info from Comic Vine on "
        "2026-12-22 23:51:53. [Volume ID 179053] [Issue ID 1204479] "
        "[ComicInfo Schema v2.0]"
    )
    current = previous.replace("2026-12-22 23:51:53", "2026-12-23 20:16:36")
    result = compare_metadata({"notes": previous}, {"notes": current})
    assert result["has_changes"] is False
    assert result["changed_fields"] == []


def test_generated_notes_identity_and_schema_changes_are_real_changes():
    baseline = {"notes": "Tagged with ComicForge 2.0.1 using info from Comic Vine on 2026-12-23 20:16:36. [Volume ID 179053] [Issue ID 1204479] [ComicInfo Schema v2.0]"}
    changed = baseline["notes"].replace("[Volume ID 179053]", "[Volume ID 179054]")
    assert compare_metadata(baseline, {"notes": changed})["changed_fields"] == ["notes"]
    changed_schema = baseline["notes"].replace("Schema v2.0", "Schema v2.1")
    assert compare_metadata(baseline, {"notes": changed_schema})["changed_fields"] == ["notes"]


def test_metadata_update_builder_preserves_populated_values_and_omits_blanks():
    baseline = {"series": "Batman", "title": "Existing title", "publisher": "DC"}
    updates, series_year = build_metadata_updates(baseline, {"series": "", "title": " New title ", "publisher": None}, " 2024 ")
    assert updates["series"] == "Batman"
    assert updates["title"] == "New title"
    assert updates["publisher"] == "DC"
    assert series_year == "2024"


def test_filename_derived_values_are_saved_even_when_values_match():
    baseline = {"series": "Batman"}
    result = compare_metadata(baseline, {"series": "Batman"}, {"series"})
    assert result["has_changes"] is False
    assert result["needs_filename_fields_saved"] is True
    assert result["filename_fields_to_write"] == ["series"]
