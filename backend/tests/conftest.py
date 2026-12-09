import os
import tempfile
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

if "DATABASE_URL" not in os.environ:
    test_directory = Path(tempfile.mkdtemp(prefix="ygg-tests-"))
    os.environ["DATABASE_URL"] = f"sqlite:///{test_directory / 'test.db'}"
os.environ["ADMIN_USERNAME"] = "admin"
os.environ["ADMIN_PASSWORD"] = "test-admin-password"

from app.core.config import settings  # noqa: E402
from app.core.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models.core import ImportBatch  # noqa: E402


@pytest.fixture()
def engine():
    connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
    database = create_engine(settings.database_url, connect_args=connect_args)
    Base.metadata.drop_all(database)
    Base.metadata.create_all(database)
    yield database
    Base.metadata.drop_all(database)
    database.dispose()


@pytest.fixture()
def db_session(engine):
    with Session(engine, expire_on_commit=False) as session:
        yield session


@pytest.fixture()
def client(engine, tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "upload_dir", tmp_path / "uploads")
    monkeypatch.setattr(settings, "admin_username", "admin")
    monkeypatch.setattr(settings, "admin_password", "test-admin-password")

    def override_db():
        with Session(engine, expire_on_commit=False) as session:
            yield session

    app.dependency_overrides[get_db] = override_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def auth_headers():
    return {"Authorization": "Basic YWRtaW46dGVzdC1hZG1pbi1wYXNzd29yZA=="}


@pytest.fixture()
def batch_factory(db_session):
    def create(path: Path, sha256: str | None = None) -> ImportBatch:
        batch = ImportBatch(
            id=uuid4(),
            original_filename=path.name,
            storage_path=str(path),
            sha256=sha256 or uuid4().hex * 2,
            file_size_bytes=path.stat().st_size,
            uploaded_by="test",
            status="RECEIVED",
        )
        db_session.add(batch)
        db_session.commit()
        return batch

    return create
