from archive_manager.services.identification_workflow import (
    build_identified_metadata, cross_volume_search_candidates,
    resolve_cross_volume_identification,
)
from archive_manager.services.identification_matching import (
    filename_publication_year,
    normalize_issue_number,
    select_issue_candidate,
    select_series_candidate,
    select_series_from_cross_volume_issues,
)


def series_candidate(volume_id, score, title_status="exact", extra_evidence=()):
    return {
        "volume": {"id": volume_id},
        "score": score,
        "evidence": [
            {"code": "series_title", "status": title_status},
            *extra_evidence,
        ],
    }


def issue_candidate(issue_id, number, *, volume_id=100, cover_status=None,
                    cover_date="2025-01-01", evidence=()):
    result = {
        "issue": {
            "id": issue_id,
            "issue_number": str(number),
            "cover_date": cover_date,
            "volume": {"id": volume_id},
        },
        "evidence": list(evidence),
    }
    if cover_status:
        result["cover_verification"] = {"status": cover_status}
    return result


def test_series_selection_accepts_exact_and_close_titles():
    assert select_series_candidate([series_candidate(1, 50)], {})["candidate"]["volume"]["id"] == 1
    assert select_series_candidate([series_candidate(2, 50, "close")], {})["candidate"]["volume"]["id"] == 2


def test_composite_title_requires_explicit_permission():
    candidate = series_candidate(3, 70, "composite")
    assert select_series_candidate([candidate], {})["candidate"] is None
    assert select_series_candidate([candidate], {}, allow_composite=True)["candidate"]["volume"]["id"] == 3


def test_series_selection_rejects_publisher_and_year_conflicts():
    for code in ("publisher", "start_year"):
        candidate = series_candidate(4, 90, extra_evidence=[{"code": code, "status": "conflict"}])
        assert select_series_candidate([candidate], {})["candidate"] is None


def test_series_selection_preserves_score_threshold_and_gap():
    assert select_series_candidate([series_candidate(5, 49)], {})["candidate"] is None
    assert select_series_candidate(
        [series_candidate(6, 70), series_candidate(7, 55)], {}
    )["candidate"]["volume"]["id"] == 6
    assert select_series_candidate(
        [series_candidate(8, 70), series_candidate(9, 56)], {}
    )["candidate"] is None


def test_deep_search_is_restricted_to_filename_candidate_ids():
    candidates = [series_candidate(12, 95), series_candidate(13, 80)]
    result = select_series_candidate(candidates, {
        "deep_search_triggered": True,
        "filename_candidate_ids": [13],
    })
    assert result["candidate"]["volume"]["id"] == 13


def test_verified_saved_volume_is_preferred_on_saved_id_fast_path():
    result = select_series_candidate(
        [series_candidate(14, 10), series_candidate(15, 99)],
        {
            "search_skipped_for_verified_saved_id": True,
            "saved_id_verification": {"verified": True},
            "saved_issue_resolution": {"volume": {"id": 14}},
        },
    )
    assert result["candidate"]["volume"]["id"] == 14
    assert result["reason"] == "verified saved ComicVine ID"


def test_issue_selection_prefers_unique_saved_id_and_rejects_duplicates():
    saved = issue_candidate(20, "1")
    assert select_issue_candidate([saved, issue_candidate(21, "1")], "1", 20, False)["issue"]["id"] == 20
    assert select_issue_candidate([saved, issue_candidate(20, "2")], "1", 20, False) is None


def test_issue_selection_normalizes_zero_padded_numbers():
    assert select_issue_candidate([issue_candidate(22, "1")], "001", None, False)["issue"]["id"] == 22


def test_issue_selection_uses_unique_cover_match_and_rejects_ties():
    match = issue_candidate(23, "1", cover_status="match")
    other = issue_candidate(24, "1", cover_status="inconclusive")
    assert select_issue_candidate([match, other], "1", None, False)["issue"]["id"] == 23
    assert select_issue_candidate(
        [match, issue_candidate(25, "1", cover_status="match")], "1", None, False
    ) is None


def test_issue_selection_rejects_a_cover_mismatch():
    assert select_issue_candidate(
        [issue_candidate(26, "1", cover_status="mismatch")], "1", None, False
    ) is None


def test_collected_range_evidence_takes_priority():
    range_candidate = issue_candidate(
        27, "10", evidence=[{"code": "contained_issue_range", "status": "exact"}]
    )
    exact = issue_candidate(28, "1", cover_status="match")
    assert select_issue_candidate([exact, range_candidate], "1", None, True)["issue"]["id"] == 27


def test_collected_count_evidence_can_corroborate_cover_match():
    count_candidate = issue_candidate(
        29, "10", cover_status="match",
        evidence=[{"code": "contained_issue_count", "status": "match"}],
    )
    assert select_issue_candidate([count_candidate], "1", None, True)["issue"]["id"] == 29


def test_issue_number_normalization_preserves_decimal_and_suffix():
    assert normalize_issue_number("001") == "1"
    assert normalize_issue_number("001.50A") == "1.50a"
    assert normalize_issue_number("Special") == "special"


def test_filename_publication_year_distinguishes_series_and_cover_year():
    assert filename_publication_year("Batman 2026 Annual #001 (2027).cbz") == "2027"
    assert filename_publication_year("Amazing Spider-Man 001 (2022).cbz") == "2022"
    assert filename_publication_year("Batman-001.cbz") is None


def test_cross_volume_selection_prefers_unique_cover_match():
    volumes = [
        {"volume": {"id": 100, "name": "Batman"}},
        {"volume": {"id": 200, "name": "Batman (2025)"}},
    ]
    issues = [
        issue_candidate(30, "1", volume_id="4050-100", cover_status="match"),
        issue_candidate(31, "1", volume_id="4050-200", cover_status="inconclusive"),
    ]
    result = select_series_from_cross_volume_issues(volumes, issues, "1", "2025")
    assert result["volume"]["id"] == 100


def test_cross_volume_selection_preserves_ambiguity():
    volumes = [
        {"volume": {"id": 100, "name": "Batman"}},
        {"volume": {"id": 200, "name": "Batman (2025)"}},
    ]
    issues = [
        issue_candidate(32, "1", volume_id="4050-100", cover_status="inconclusive"),
        issue_candidate(33, "1", volume_id="4050-200", cover_status="inconclusive"),
    ]
    assert select_series_from_cross_volume_issues(volumes, issues, "1", "2025") is None



def test_approved_json_fixtures_cover_backend_identification_decisions():
    import json
    from pathlib import Path

    fixture_path = (
        Path(__file__).resolve().parents[2]
        / "tests"
        / "fixtures"
        / "identification_matching.json"
    )
    fixtures = json.loads(fixture_path.read_text(encoding="utf-8"))

    for fixture in fixtures["series"]:
        result = select_series_candidate(
            fixture["candidates"],
            fixture["payload"],
            fixture.get("allowComposite", False),
        )
        candidate = result["candidate"]
        actual_id = candidate.get("volume", {}).get("id") if candidate else None
        assert actual_id == fixture["expectedVolumeId"], fixture["name"]
        assert result["reason"] == fixture["expectedReason"], fixture["name"]

    for fixture in fixtures["issues"]:
        result = select_issue_candidate(
            fixture["candidates"],
            fixture["requestedNumber"],
            fixture.get("preferredSavedIssueId"),
            fixture["collectedRangeHint"],
        )
        actual_id = result.get("issue", {}).get("id") if result else None
        assert actual_id == fixture["expectedIssueId"], fixture["name"]

    for fixture in fixtures["normalizedIssueNumbers"]:
        assert normalize_issue_number(fixture["input"]) == fixture["expected"]

    for fixture in fixtures["publicationYears"]:
        assert filename_publication_year(fixture["input"]) == fixture["expected"]

    for fixture in fixtures["crossVolume"]:
        result = select_series_from_cross_volume_issues(
            fixture["possibleVolumes"],
            fixture["issueCandidates"],
            fixture["requestedIssueNumber"],
            fixture.get("issueYear"),
        )
        actual_id = result.get("volume", {}).get("id") if result else None
        assert actual_id == fixture["expectedVolumeId"], fixture["name"]


def test_shared_metadata_builder_replaces_all_existing_notes_with_one_provenance_record():
    existing = {
        "series": "Spidey",
        "official_series": "The Amazing Spider-Man",
        "notes": (
            "User's old note.\n"
            "Scraped metadata from ComicVine [CVDB633338]\n"
            "Tagged with ComicForge 2.0.0 using info from Comic Vine on 2026-12-25 12:00:00. "
            "[Volume ID 100] [Issue ID 199] [ComicInfo Schema v2.0]\n"
            "Tagged with ComicForge 2.0.0 using info from Comic Vine on 2026-12-25 12:01:00. "
            "[Volume ID 100] [Issue ID 198] [ComicInfo Schema v2.0]"
        ),
    }
    volume = {
        "id": 100, "name": "The Amazing Spider-Man (2022)", "count_of_issues": 50,
        "publisher": {"name": "DC Comics"},
    }
    issue = {
        "id": 200, "issue_number": "1", "name": "First Issue",
        "cover_date": "2024-01-01", "deck": "A first issue.",
    }

    proposed = build_identified_metadata(
        existing, volume, issue,
        {"series": "Provider's alternate series value", "writer": "Writer One"},
    )

    assert proposed["series"] == "The Amazing Spider-Man (2022)"
    assert "official_series" not in proposed

    official_proposal = build_identified_metadata(
        existing, volume, issue,
        {"series": "Provider's alternate series value", "writer": "Writer One"},
        match_to_official_series=True,
    )
    assert "series" not in official_proposal
    assert official_proposal["official_series"] == "The Amazing Spider-Man (2022)"
    assert official_proposal["writer"] == "Writer One"
    assert proposed["writer"] == "Writer One"
    assert proposed["count"] == "50"
    assert proposed["notes"].count("Tagged with ComicForge") == 1
    assert "Scraped metadata" not in proposed["notes"]
    assert "User's old note" not in proposed["notes"]
    assert "[Volume ID 100] [Issue ID 200]" in proposed["notes"]
    assert len(proposed["notes"].splitlines()) == 1



def test_cross_volume_candidate_qualification_is_shared_and_bounded():
    candidates = [
        {
            "volume": {"id": index},
            "evidence": [{"code": "series_title", "status": "exact"}],
        }
        for index in range(19)
    ]
    candidates.append({
        "volume": {"id": 19},
        "evidence": [{"code": "series_title", "status": "close"}],
    })
    candidates.extend([
        {
            "volume": {"id": index},
            "evidence": [{"code": "series_title", "status": "exact"}],
        }
        for index in range(20, 25)
    ])
    candidates.extend([
        {
            "volume": {"id": 31},
            "evidence": [
                {"code": "series_title", "status": "exact"},
                {"code": "publisher", "status": "conflict"},
            ],
        },
        {
            "volume": {"id": 32},
            "evidence": [{"code": "series_title", "status": "composite"}],
        },
    ])

    selected = cross_volume_search_candidates(candidates)

    assert len(selected) == 20
    assert [item["volume"]["id"] for item in selected] == list(range(20))



def test_cross_volume_orchestration_qualifies_candidates_and_uses_shared_batch_search():
    candidates = [
        series_candidate(100, 90, "exact"),
        series_candidate(200, 80, "close"),
        series_candidate(300, 95, "weak"),
        series_candidate(400, 99, "exact", extra_evidence=(
            {"code": "publisher", "status": "conflict"},
        )),
    ]
    searched = {}

    def search_issues(**values):
        searched.update(values)
        return {
            "candidates": [
                issue_candidate(40, "1", volume_id="4050-100", cover_status="match"),
                issue_candidate(41, "1", volume_id="4050-200", cover_status="inconclusive"),
            ],
            "cross_volume_selection": {
                "volume": {"id": 100, "name": "Batman"},
                "issue": {"id": 40, "issue_number": "1"},
                "candidates": [],
                "coverMatch": True,
            },
        }

    result = resolve_cross_volume_identification(
        candidates, "1", "2025", None, "Batman 001.cbz", search_issues,
    )
    assert [item["volume"]["id"] for item in result["possible_volumes"]] == [100, 200]
    assert searched["volume_ids"] == [100, 200]
    assert searched["issue_number"] == "1"
    assert searched["year"] == "2025"
    assert result["selection"]["volume"]["id"] == 100


def test_cross_volume_orchestration_does_not_search_without_year():
    calls = []
    result = resolve_cross_volume_identification(
        [series_candidate(100, 90)], "1", None, None, None,
        lambda **values: calls.append(values),
    )
    assert calls == []
    assert result["issue_payload"] is None
    assert result["selection"] is None


def test_provider_and_identification_share_issue_number_normalization():
    from archive_manager.services.identification_engine import _normalize_issue_number

    for value in ("001", "001.50A", "Special", None, "000"):
        assert _normalize_issue_number(value) == normalize_issue_number(value)



def test_cover_mismatch_without_filename_candidates_keeps_authoritative_series_results():
    candidate = series_candidate(40, 90)
    result = select_series_candidate(
        [candidate],
        {
            "deep_search_triggered": True,
            "filename_candidate_ids": [],
        },
    )

    assert result["candidate"]["volume"]["id"] == 40


def test_filename_deep_search_restricts_selection_to_filename_candidates():
    official_candidate = series_candidate(41, 95)
    filename_candidate = series_candidate(42, 90)
    result = select_series_candidate(
        [official_candidate, filename_candidate],
        {
            "deep_search_triggered": True,
            "filename_candidate_ids": [42],
        },
    )

    assert result["candidate"]["volume"]["id"] == 42
