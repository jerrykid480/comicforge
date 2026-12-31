from archive_manager.services.metadata_contract import metadata_field_contract


def test_official_series_is_available_in_bulk_edit_without_changing_standard_groups():
    contract = metadata_field_contract()

    series_identity = next(
        group for group in contract["bulk_groups"]
        if group["title"] == "Series identity"
    )
    assert [field["field"] for field in series_identity["fields"]] == ["official_series"]
    official_series = series_identity["fields"][0]
    assert official_series["label"] == "Official series name"
    assert official_series["xml_tag"] == "OfficialSeries"
    assert official_series["bulk_editable"] is True
    assert all(field["bulk_editable"] is False for field in contract["fields"] if field["field"] in {"gtin", "story_arc_number"})

    issue_identity = next(
        group for group in contract["bulk_groups"]
        if group["title"] == "Issue identity"
    )
    assert [field["field"] for field in issue_identity["fields"]] == ["official_issue"]
    official_issue = issue_identity["fields"][0]
    assert official_issue["label"] == "Official issue number"
    assert official_issue["xml_tag"] == "OfficialIssue"
    assert official_issue["bulk_editable"] is True

    assert all(
        field["field"] not in {"official_series", "official_issue"}
        for group in contract["groups"]
        for field in group["fields"]
    )
