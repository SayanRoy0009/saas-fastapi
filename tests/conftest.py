import sys
from pathlib import Path
from datetime import datetime
import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from main import app  # noqa: E402


class FakeCursor:
    """Lightweight in-memory cursor mock for unit/smoke testing without MySQL."""

    def __init__(self):
        self.lastrowid = 1
        self._next_rows = []
        self._next_one = {"total": 0, "total_count": 0, "total_customers": 1, "active_subs": 1, "incomplete_subs": 0, "total_plans": 4, "paid_revenue": 49.99, "paid_count": 1, "pending_count": 0, "overdue_count": 0}
        self.executed = []

    def execute(self, query, params=None):
        self.executed.append((query, params))

    def executemany(self, query, seq_params):
        self.executed.append((query, seq_params))

    def fetchone(self):
        last_sql = self.executed[-1][0] if self.executed else ""
        if "FROM plans" in last_sql and "COUNT(*)" not in last_sql:
            return {
                "id": 1,
                "name": "Pro",
                "price": 24.99,
                "description": "Best for growing teams",
                "max_projects": 100,
                "max_team_size": 50,
                "target_user": "mid",
                "created_at": datetime(2026, 1, 1),
            }
        return dict(self._next_one)

    def fetchall(self):
        return list(self._next_rows)

    def close(self):
        pass


class FakeConnection:
    def __init__(self, cursor=None):
        self._cursor = cursor or FakeCursor()
        self.committed = False

    def cursor(self, dictionary=False):
        return self._cursor

    def commit(self):
        self.committed = True

    def close(self):
        pass


@pytest.fixture
def fake_db(monkeypatch):
    cursor = FakeCursor()
    conn = FakeConnection(cursor)

    def _factory():
        return conn

    import api
    import database
    from routers import activity, auth, customers, dashboard, invoices, plans, settings, subscriptions

    for mod in (api, database, activity, auth, customers, dashboard, invoices, plans, settings, subscriptions):
        if hasattr(mod, "get_db"):
            monkeypatch.setattr(mod, "get_db", _factory)

    return conn, cursor


@pytest.fixture
def client():
    return TestClient(app)
