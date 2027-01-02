from archive_manager.services import identification_engine
from archive_manager.services.comicvine_rate_limiter import PersistentComicVineRateLimiter


def test_rolling_usage_is_grouped_by_resource_and_credential(tmp_path):
    class Clock:
        value = 1_000_000.0

        def __call__(self):
            return self.value

        def sleep(self, seconds):
            self.value += seconds

    clock = Clock()
    limiter = PersistentComicVineRateLimiter(
        tmp_path / "settings.sqlite3", clock=clock, sleeper=clock.sleep
    )
    limiter.acquire("search", "key-one")
    limiter.acquire("search", "key-one")
    limiter.acquire("volume/4050-123", "key-one")
    limiter.acquire("issues/", "key-one")
    limiter.acquire("issue/4000-123", "key-one")

    assert limiter.usage("key-one") == {
        "search": 2,
        "volume": 1,
        "issues": 1,
        "issue": 1,
    }
    assert limiter.usage("key-two") == {}

    clock.value += limiter.HOURLY_WINDOW + 1
    assert limiter.usage("key-one") == {}


def test_comicvine_status_exposes_request_budget_without_credentials(monkeypatch):
    monkeypatch.setenv("COMIC_VINE_API_KEY", "never-return-this-key")
    monkeypatch.setattr(identification_engine, "comicvine_usage", lambda: {"requests": 4})
    monkeypatch.setattr(
        identification_engine, "comicvine_request_usage",
        lambda: {"search": 7, "issues": 3},
    )
    monkeypatch.setattr(
        identification_engine, "comicvine_rate_limit_status",
        lambda: {"resource": "issues", "wait_seconds": 12},
    )

    result = identification_engine.comicvine_status()

    assert result["request_budget"] == {
        "hourly_limit": 200,
        "window_seconds": 3600,
        "by_resource": {"search": 7, "issues": 3},
    }
    assert "never-return-this-key" not in str(result)
