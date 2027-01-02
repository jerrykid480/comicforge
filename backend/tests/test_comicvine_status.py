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


def test_limiter_can_report_only_auto_run_waits(tmp_path):
    from threading import get_ident

    class Clock:
        def __call__(self):
            return 1_000_000.0

    limiter = PersistentComicVineRateLimiter(tmp_path / "settings.sqlite3", clock=Clock())
    now = limiter.clock()
    with limiter._status_lock:
        limiter._waiting = {
            get_ident(): {
                "resource": "search",
                "wait_until": now + 30,
                "burst_limit": limiter.BURST_LIMIT,
                "hourly_limit": limiter.HOURLY_LIMIT,
                "auto_run_wait": False,
            },
            get_ident() + 1: {
                "resource": "issues",
                "wait_until": now + 12,
                "burst_limit": limiter.BURST_LIMIT,
                "hourly_limit": limiter.HOURLY_LIMIT,
                "auto_run_wait": True,
            },
        }

    assert limiter.status()["resource"] == "search"
    auto_run_wait = limiter.status(auto_run_only=True)
    assert auto_run_wait is not None
    assert auto_run_wait["resource"] == "issues"
    assert auto_run_wait["wait_seconds"] == 12
    assert "auto_run_wait" not in auto_run_wait


def test_comicvine_status_exposes_request_budget_without_credentials(monkeypatch):
    monkeypatch.setenv("COMIC_VINE_API_KEY", "never-return-this-key")
    monkeypatch.setattr(identification_engine, "comicvine_usage", lambda: {"requests": 4})
    monkeypatch.setattr(
        identification_engine, "comicvine_request_budget",
        lambda: {
            "hourly_limit": 200,
            "window_seconds": 3600,
            "by_resource": {"search": 7, "issues": 3},
        },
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
