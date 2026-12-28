from collections.abc import Iterator

import pytest
from sqlalchemy import Connection
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.db.session import get_engine


@pytest.fixture
def db() -> Iterator[Session]:
    """A session on the local Postgres whose changes are always rolled back.

    These tests check constraints that only the real database enforces, so they need
    `make up` and `make migrate` first.
    """
    try:
        connection: Connection = get_engine().connect()
    except OperationalError:
        pytest.fail("Postgres is not reachable: run `make up` and `make migrate` first.")
    transaction = connection.begin()
    # Commits inside a test become savepoints, so the outer rollback still undoes them.
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()
