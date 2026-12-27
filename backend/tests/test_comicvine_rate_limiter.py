from concurrent.futures import ThreadPoolExecutor
from threading import Lock

from archive_manager.services.comicvine_rate_limiter import PersistentComicVineRateLimiter


class FakeClock:
    def __init__(self):
        self.value = 1_000_000.0
        self.lock = Lock()

    def __call__(self):
        with self.lock:
            return self.value

    def sleep(self, seconds):
        with self.lock:
            self.value += seconds


def make_limiter(tmp_path, clock=None):
    clock = clock or FakeClock()
    return PersistentComicVineRateLimiter(
        tmp_path / "settings.sqlite3", clock=clock, sleeper=clock.sleep
    ), clock


def test_ten_requests_are_allowed_then_eleventh_waits_for_burst_window(tmp_path):
    limiter, clock = make_limiter(tmp_path)

    for _ in range(10):
        limiter.acquire("search", "private-key")

    assert clock.value == 1_000_000.0
    limiter.acquire("search", "private-key")
    assert clock.value == 1_000_010.0


def test_hourly_budget_is_persistent_across_limiter_instances(tmp_path):
    limiter, clock = make_limiter(tmp_path)
    for _ in range(200):
        limiter.acquire("issues/", "private-key")

    restarted = PersistentComicVineRateLimiter(
        tmp_path / "settings.sqlite3", clock=clock, sleeper=clock.sleep
    )
    restarted.acquire("issues/", "private-key")
    assert clock.value == 1_003_600.0


def test_request_budgets_are_scoped_to_resource_and_credential(tmp_path):
    limiter, clock = make_limiter(tmp_path)
    for _ in range(10):
        limiter.acquire("search", "key-one")

    # A separate resource and a different API key have independent windows.
    limiter.acquire("issues/", "key-one")
    limiter.acquire("search", "key-two")
    assert clock.value == 1_000_000.0


def test_detail_endpoint_ids_share_one_resource_bucket(tmp_path):
    limiter, clock = make_limiter(tmp_path)
    for _ in range(10):
        limiter.acquire("volume/4050-123", "private-key")

    limiter.acquire("volume/4050-456", "private-key")
    assert clock.value == 1_000_010.0


def test_concurrent_reservations_never_exceed_burst_budget(tmp_path):
    limiter, clock = make_limiter(tmp_path)
    with ThreadPoolExecutor(max_workers=10) as pool:
        list(pool.map(lambda _: limiter.acquire("search", "private-key"), range(10)))

    assert clock.value == 1_000_000.0
    with limiter._connect() as connection:
        count = connection.execute(
            "SELECT COUNT(*) FROM comicvine_request_history "
            "WHERE resource='search' AND credential_hash=?",
            (limiter._credential_hash("private-key"),),
        ).fetchone()[0]
    assert count == 10
