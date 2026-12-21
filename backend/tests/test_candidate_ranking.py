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


def test_normalizes_leading_the_and_title_punctuation():
    from comicsmith.services.candidate_ranking import normalize_title

    assert normalize_title("The Amazing Spider-Man!") == "amazing spider man"
    assert normalize_title("Amazing Spider Man") == "amazing spider man"
    assert normalize_title("The Flash: Rebirth") == "flash rebirth"
