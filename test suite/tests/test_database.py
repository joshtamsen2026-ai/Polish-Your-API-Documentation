# tests/test_database.py
# Module 5, L11 — Test for the real get_db dependency
#
# The `client` fixture replaces get_db, so the API tests never run the original.
# conftest.py sets DATABASE_URL to in-memory SQLite, so this does not create tasks.db.

from sqlalchemy import text

from app.database import get_db


def test_get_db_opens_and_closes_session():
    # Arrange
    dependency = get_db()

    # Act: FastAPI takes the session with next() and closes the generator afterward
    db = next(dependency)
    result = db.execute(text("SELECT 1")).scalar_one()
    open_during_request = db.in_transaction()
    dependency.close()

    # Assert
    assert result == 1
    assert open_during_request is True
    assert db.in_transaction() is False  # closing the session ended its transaction
