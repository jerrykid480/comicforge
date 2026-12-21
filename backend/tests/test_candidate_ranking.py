from comicsmith.services.candidate_ranking import infer_publication_format, rank_volume_candidates


def test_ranks_title_publisher_year_and_previous_id():
    candidates = [
        {"id": 10, "name": "Batman", "publisher": {"name": "DC Comics"}, "start_year": "2025"},
        {"id": 11, "name": "Batman", "publisher": {"name": "DC Comics"}, "start_year": "2016"},
        {"id": 12, "name": "Batman: Daylight", "publisher": {"name": "Image"}, "start_year": "2025"},
    ]
    ranked = rank_volume_candidates(candidates, series="Batman", publisher="DC Comics",
                                    year="2025", previous_volume_id=10)
    assert ranked[0].volume["id"] == 10
    assert ranked[0].score > ranked[1].score
    assert any(item.code == "previous_volume_id" and item.status == "match" for item in ranked[0].evidence)


def test_format_inference_uses_text_and_missing_is_unknown():
    assert infer_publication_format({"name": "Batman: The Court of Owls Omnibus"})[0] == "omnibus"
    assert infer_publication_format({"name": "Batman Vol. 2"})[0] is None


def test_collected_edition_title_ranks_above_parent_series_for_combined_query():
    candidates = [
        {"id": 10, "name": "Batman", "publisher": {"name": "DC Comics"}, "start_year": "2016"},
        {"id": 11, "name": "Batman: Daylight", "publisher": {"name": "DC Comics"}, "start_year": "2025"},
    ]
    ranked = rank_volume_candidates(candidates, series="Batman Daylight", publisher="DC Comics")
    assert ranked[0].volume["id"] == 11
    parent = next(item for item in ranked if item.volume["id"] == 10)
    assert any(item.code == "series_title" and item.status == "partial" for item in parent.evidence)


def test_combined_query_keeps_parent_series_as_lower_ranked_candidate():
    candidates = [
        {"id": 10, "name": "Batman", "publisher": {"name": "DC Comics"}},
        {"id": 11, "name": "Superman", "publisher": {"name": "DC Comics"}},
    ]
    ranked = rank_volume_candidates(candidates, series="Batman Daylight")
    assert [item.volume["id"] for item in ranked] == [10, 11]
    assert ranked[0].evidence[0].status == "partial"
