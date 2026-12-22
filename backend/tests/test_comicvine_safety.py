import json
import threading
import time

import pytest

from archive_manager.services.comicvine import ComicVineClient, ComicVineError, comicvine_usage


class Response:
    def __init__(self, payload):
        self.raw = payload if isinstance(payload, bytes) else json.dumps(payload).encode()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, size=-1):
        return self.raw[:size]


class Cache:
    def __init__(self):
        self.values = {}

    def get_json(self, category, key):
        return self.values.get((category, key))

    def put_json(self, category, key, value):
        self.values[(category, key)] = value


def test_concurrent_identical_requests_are_coalesced():
    calls = []
    barrier = threading.Barrier(5)

    def opener(request, timeout):
        calls.append(request)
        time.sleep(0.05)
        return Response({"status_code": 1, "results": [{"id": 7}]})

    client = ComicVineClient("secret", min_interval=0, opener=opener)
    results = []

    def run():
        barrier.wait()
        results.append(client.search_volumes("Batman"))

    threads = [threading.Thread(target=run) for _ in range(5)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=3)

    assert len(calls) == 1
    assert len(results) == 5
    assert all(item["results"][0]["id"] == 7 for item in results)


def test_cache_hit_avoids_second_provider_request():
    calls = []
    cache = Cache()

    def opener(request, timeout):
        calls.append(request)
        return Response({"status_code": 1, "results": [{"id": 9}]})

    client = ComicVineClient("secret", cache=cache, min_interval=0, opener=opener)
    client.search_volumes("Wonder Woman")
    client.search_volumes("Wonder Woman")

    assert len(calls) == 1


def test_oversized_response_is_rejected():
    client = ComicVineClient(
        "secret",
        min_interval=0,
        opener=lambda request, timeout: Response(b"x" * (8 * 1024 * 1024 + 1)),
    )
    with pytest.raises(ComicVineError, match="8 MiB"):
        client.search_volumes("Batman")


def test_different_credentials_do_not_share_inflight_requests():
    calls = []
    barrier = threading.Barrier(2)

    def opener(request, timeout):
        calls.append(request.full_url)
        time.sleep(0.05)
        return Response({"status_code": 1, "results": [{"id": len(calls)}]})

    clients = [
        ComicVineClient("credential-one", min_interval=0, opener=opener),
        ComicVineClient("credential-two", min_interval=0, opener=opener),
    ]
    results = []

    def run(client):
        barrier.wait()
        results.append(client.search_volumes("Superman"))

    threads = [threading.Thread(target=run, args=(client,)) for client in clients]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=3)

    assert len(calls) == 2
    assert len(results) == 2


def test_saved_issue_resolution_keeps_embedded_volume_if_enrichment_fails(monkeypatch):
    client = ComicVineClient("secret", min_interval=0)
    monkeypatch.setattr(client, "get_issue", lambda issue_id: {
        "results": {"id": issue_id, "volume": {"id": 42, "name": "Example"}}
    })

    def fail_volume(volume_id):
        raise ComicVineError("temporary provider failure")

    monkeypatch.setattr(client, "get_volume", fail_volume)
    resolved = client.resolve_saved_issue(123)

    assert resolved["issue"]["id"] == 123
    assert resolved["volume"]["id"] == 42
