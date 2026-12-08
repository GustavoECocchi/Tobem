from collections.abc import Iterator
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel

import app.models  # noqa: F401  (registra as tabelas)
from app.core import clock
from app.core.db import get_session, make_engine
from app.main import create_app


@pytest.fixture()
def engine():
    eng = make_engine("sqlite://")
    SQLModel.metadata.create_all(eng)
    return eng


@pytest.fixture()
def session(engine) -> Iterator[Session]:
    with Session(engine) as s:
        yield s


@pytest.fixture(autouse=True)
def frozen_clock() -> Iterator[None]:
    # 2026-12-04 08:00 em São Paulo = 11:00Z
    clock.freeze(datetime(2026, 12, 4, 11, 0, tzinfo=timezone.utc))
    yield
    clock.unfreeze()


@pytest.fixture()
def client(engine) -> Iterator[TestClient]:
    application = create_app()

    def _session() -> Iterator[Session]:
        with Session(engine) as s:
            yield s

    application.dependency_overrides[get_session] = _session
    application.state.test_engine = engine  # o `World` cria a primeira agenda direto pelo serviço
    with TestClient(application) as c:
        yield c
