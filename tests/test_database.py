from contextlib import suppress

from shortpy.database import _connect_args, get_db


def test_sqlite_connect_args_allow_cross_thread_access() -> None:
    assert _connect_args("sqlite:///./shortpy.db") == {"check_same_thread": False}
    assert _connect_args("sqlite:///:memory:") == {"check_same_thread": False}


def test_non_sqlite_connect_args_are_empty() -> None:
    assert _connect_args("postgresql+psycopg://user:pass@localhost/shortpy") == {}


def test_get_db_closes_session(monkeypatch) -> None:
    events: list[str] = []

    class FakeSession:
        def close(self) -> None:
            events.append("closed")

    monkeypatch.setattr("shortpy.database.SessionLocal", FakeSession)

    session_generator = get_db()
    assert isinstance(next(session_generator), FakeSession)

    with suppress(StopIteration):
        next(session_generator)

    assert events == ["closed"]
