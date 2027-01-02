"""Persistent, endpoint-scoped ComicVine request budgeting."""
from __future__ import annotations

import hashlib
import threading
import time
from pathlib import Path
from typing import Callable

from .application_database import connect_application_database, initialize_application_database


class PersistentComicVineRateLimiter:
    """Reserve provider request slots atomically across threads and restarts.

    ComicTagger's custom-key policy is used as a compatibility target: ten
    requests per ten seconds and 200 requests per hour for each normalized
    resource endpoint. These are observed client limits, not a guarantee from
    ComicVine that every request velocity is accepted.
    """

    BURST_LIMIT = 10
    BURST_WINDOW = 10.0
    HOURLY_LIMIT = 200
    HOURLY_WINDOW = 3600.0

    def __init__(
        self,
        database_path: Path | str,
        *,
        clock: Callable[[], float] = time.time,
        sleeper: Callable[[float], None] = time.sleep,
    ) -> None:
        self.database_path = Path(database_path)
        self.clock = clock
        self.sleeper = sleeper
        self._status_lock = threading.Lock()
        self._waiting: dict[int, dict[str, object]] = {}
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        return connect_application_database(database_path=self.database_path)

    def _initialize(self) -> None:
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        initialize_application_database(database_path=self.database_path)

    @staticmethod
    def normalize_resource(endpoint: str) -> str:
        """Map item-detail URLs to their resource endpoint, excluding IDs."""
        parts = [part for part in endpoint.strip("/").split("/") if part]
        if not parts:
            raise ValueError("A ComicVine resource endpoint is required")
        # The first path component identifies the resource; item IDs are
        # deliberately excluded so all detail requests share one bucket.
        return parts[0].casefold()

    @staticmethod
    def _credential_hash(api_key: str) -> str:
        return hashlib.sha256(api_key.encode("utf-8")).hexdigest()

    def acquire(
        self, endpoint: str, api_key: str, *,
        on_wait: Callable[[dict[str, object]], None] | None = None,
    ) -> None:
        """Wait until both rolling windows permit a request, then reserve it."""
        resource = self.normalize_resource(endpoint)
        credential_hash = self._credential_hash(api_key)
        while True:
            now = self.clock()
            with self._connect() as connection:
                connection.execute("BEGIN IMMEDIATE")
                connection.execute(
                    "DELETE FROM comicvine_request_history WHERE requested_at <= ?",
                    (now - self.HOURLY_WINDOW,),
                )
                rows = connection.execute(
                    """
                    SELECT requested_at FROM comicvine_request_history
                    WHERE credential_hash=? AND resource=? AND requested_at > ?
                    ORDER BY requested_at
                    """,
                    (credential_hash, resource, now - self.HOURLY_WINDOW),
                ).fetchall()
                recent = [float(row[0]) for row in rows if float(row[0]) > now - self.BURST_WINDOW]
                wait_until = now
                if len(recent) >= self.BURST_LIMIT:
                    wait_until = max(wait_until, recent[-self.BURST_LIMIT] + self.BURST_WINDOW)
                if len(rows) >= self.HOURLY_LIMIT:
                    wait_until = max(wait_until, float(rows[0][0]) + self.HOURLY_WINDOW)
                wait_seconds = max(0.0, wait_until - now)
                if wait_seconds <= 0:
                    connection.execute(
                        """
                        INSERT INTO comicvine_request_history
                            (credential_hash, resource, requested_at)
                        VALUES (?, ?, ?)
                        """,
                        (credential_hash, resource, now),
                    )
                    connection.commit()
                    with self._status_lock:
                        self._waiting.pop(threading.get_ident(), None)
                    return
                connection.commit()
            with self._status_lock:
                self._waiting[threading.get_ident()] = {
                    "resource": resource,
                    "wait_until": wait_until,
                    "burst_limit": self.BURST_LIMIT,
                    "hourly_limit": self.HOURLY_LIMIT,
                    "auto_run_wait": on_wait is not None,
                }
            if on_wait is not None:
                on_wait({
                    "resource": resource,
                    "wait_seconds": wait_seconds,
                    "burst_limit": self.BURST_LIMIT,
                    "hourly_limit": self.HOURLY_LIMIT,
                })
            self.sleeper(wait_seconds)

    def usage(self, api_key: str) -> dict[str, int]:
        """Return rolling-hour request counts for this credential by resource."""
        if not api_key:
            return {}
        cutoff = self.clock() - self.HOURLY_WINDOW
        credential_hash = self._credential_hash(api_key)
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT resource, COUNT(*)
                FROM comicvine_request_history
                WHERE credential_hash=? AND requested_at > ?
                GROUP BY resource
                """,
                (credential_hash, cutoff),
            ).fetchall()
        return {str(resource): int(count) for resource, count in rows}

    def status(self, *, auto_run_only: bool = False) -> dict[str, object] | None:
        """Return an active wait, optionally limited to Auto Run work."""
        with self._status_lock:
            waiting_entries = list(self._waiting.values())
            if auto_run_only:
                waiting_entries = [item for item in waiting_entries if item.get("auto_run_wait")]
            if not waiting_entries:
                return None
            now = self.clock()
            waiting = max(
                waiting_entries,
                key=lambda item: float(item["wait_until"]) - now,
            )
            result = dict(waiting)
            result.pop("auto_run_wait", None)
            result["wait_seconds"] = max(0.0, float(result.pop("wait_until")) - now)
            return result


_default_limiter: PersistentComicVineRateLimiter | None = None
_default_lock = threading.Lock()


def get_comicvine_rate_limiter(database_path: Path | str) -> PersistentComicVineRateLimiter:
    """Return the process-wide limiter for the application's settings database."""
    global _default_limiter
    with _default_lock:
        if _default_limiter is None or _default_limiter.database_path != Path(database_path):
            _default_limiter = PersistentComicVineRateLimiter(database_path)
        return _default_limiter
