from pathlib import Path

from alembic.config import Config
from sqlalchemy import create_engine, inspect

from alembic import command
from shortpy.config import get_settings


def test_alembic_upgrade_creates_expected_schema(tmp_path: Path, monkeypatch) -> None:
    database_path = tmp_path / "shortpy.db"
    monkeypatch.setenv("SHORTPY_DATABASE_URL", f"sqlite:///{database_path}")
    get_settings.cache_clear()

    alembic_config = Config("alembic.ini")
    command.upgrade(alembic_config, "head")

    engine = create_engine(f"sqlite:///{database_path}")
    inspector = inspect(engine)

    assert set(inspector.get_table_names()) == {"alembic_version", "clicks", "links"}
    assert {column["name"] for column in inspector.get_columns("links")} == {
        "id",
        "code",
        "target_url",
        "created_at",
        "clicks",
    }
    assert {column["name"] for column in inspector.get_columns("clicks")} == {
        "id",
        "link_id",
        "created_at",
        "ip_address",
        "user_agent",
        "referer",
    }

    get_settings.cache_clear()
