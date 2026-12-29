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
    assert contract["fields"][-3]["bulk_editable"] is False
    assert all(field["bulk_editable"] is False for field in contract["fields"] if field["field"] in {"gtin", "story_arc_number"})

    assert all(
        field["field"] != "official_series"
        for group in contract["groups"]
        for field in group["fields"]
    )
