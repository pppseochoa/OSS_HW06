import json
import sqlite3
from contextlib import closing, contextmanager
from dataclasses import asdict
from pathlib import Path


class RecommendationHistory:
    """Persist each recommendation request and its metrics in a single SQLite row."""

    def __init__(self, path: Path):
        self.path = path

    @contextmanager
    def _connect(self, *, timeout=5):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path, timeout=timeout)) as connection, connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS recommendation_history (
                    id INTEGER PRIMARY KEY,
                    result_json TEXT NOT NULL,
                    total_calls INTEGER NOT NULL,
                    failed_calls INTEGER NOT NULL,
                    discarded_items INTEGER NOT NULL,
                    fallback_count INTEGER NOT NULL
                )
                """
            )
            yield connection

    def save(self, result, metrics):
        with self._connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO recommendation_history
                    (result_json, total_calls, failed_calls, discarded_items, fallback_count)
                VALUES (:result_json, :total_calls, :failed_calls, :discarded_items, :fallback_count)
                """,
                {"result_json": json.dumps(result, ensure_ascii=False), **asdict(metrics)},
            )
            return cursor.lastrowid

    def recent(self, limit):
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT id, result_json FROM recommendation_history ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [{"request_id": request_id, **json.loads(result)} for request_id, result in rows]

    def stats(self):
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT COALESCE(SUM(total_calls), 0) AS total_calls,
                       COALESCE(SUM(failed_calls), 0) AS failed_calls,
                       COALESCE(SUM(discarded_items), 0) AS discarded_items,
                       COALESCE(SUM(fallback_count), 0) AS fallback_count
                FROM recommendation_history
                """
            )
            return dict(zip((column[0] for column in row.description), row.fetchone()))

    def check(self):
        with self._connect() as connection:
            connection.execute("SELECT id FROM recommendation_history LIMIT 1").fetchone()

    def check_writable(self):
        with self._connect(timeout=0.2) as connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.rollback()
