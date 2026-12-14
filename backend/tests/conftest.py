import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from tallyclerk.config import settings
from tallyclerk.customer.data import customer
from tallyclerk.db import engine
from tallyclerk.runs import clerk

# CI sets this to run the same tests on the database the public demo uses.
POSTGRES = os.environ.get("TEST_DATABASE_URL")


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    url = POSTGRES or f"sqlite:///{tmp_path}/test.sqlite"
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("RUNS_PER_HOUR", "1000")
    settings.cache_clear()
    engine.cache_clear()
    setup = create_engine(url)
    for metadata in (clerk, customer):
        metadata.drop_all(setup)
        metadata.create_all(setup)
    setup.dispose()

    from tallyclerk.api import app

    with TestClient(app, follow_redirects=True) as test_client:
        yield test_client
    settings.cache_clear()
    engine.cache_clear()
