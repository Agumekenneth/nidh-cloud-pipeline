"""Offline CockroachDB monitoring retry tests (no database access)."""
from __future__ import annotations

from unittest.mock import MagicMock

import psycopg

from monitoring import snapshot


def test_stats_connection_autocommit_and_separate_queries(monkeypatch):
    class Cursor:
        calls = 0
        def execute(self, query):
            self.calls += 1
            assert query.lstrip().startswith("SELECT count(*)")
        def fetchone(self):
            return (17,)
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False

    class Connection:
        cursor_instance = Cursor()
        def cursor(self):
            return self.cursor_instance
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False

    connection = Connection()
    def connect(url, **kwargs):
        assert kwargs["autocommit"] is True
        assert kwargs["connect_timeout"] == 8
        return connection
    monkeypatch.setattr(snapshot.psycopg, "connect", connect)
    result = snapshot.db_snapshot()
    assert len(result) == 7
    assert all(v == 17 for v in result.values())
    assert connection.cursor_instance.calls == 7


def test_serialization_retry_on_one_statement(monkeypatch):
    class Cursor:
        attempts = 0
        def execute(self, query):
            if "vaccinations" in query and "submission_receipts" not in query:
                self.attempts += 1
                if self.attempts == 1:
                    raise psycopg.errors.SerializationFailure("retry")
        def fetchone(self):
            return (3,)
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False

    class Connection:
        cursor_instance = Cursor()
        def cursor(self):
            return self.cursor_instance
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False

    monkeypatch.setattr(snapshot.psycopg, "connect", lambda *a, **kw: Connection())
    monkeypatch.setattr(snapshot.time, "sleep", lambda _: None)
    result = snapshot.db_snapshot()
    assert len(result) == 7
    assert result["vaccinations"] == 3
