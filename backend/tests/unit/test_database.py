
from unittest.mock import MagicMock, patch

import pytest
from sqlalchemy.orm import Session

from app.core.database import get_db


def test_get_db_returns_session():
    mock_session = MagicMock(spec=Session)

    with patch(
        "app.core.database.SessionLocal",
        return_value=mock_session,
    ) as session_factory:

        generator = get_db()

        try:
            session = next(generator)

            assert session is mock_session

            session_factory.assert_called_once_with()

            mock_session.close.assert_not_called()

        finally:
            generator.close()


def test_get_db_closes_session():
    mock_session = MagicMock(spec=Session)

    with patch(
        "app.core.database.SessionLocal",
        return_value=mock_session,
    ):
        generator = get_db()

        next(generator)

        with pytest.raises(StopIteration):
            next(generator)

        mock_session.close.assert_called_once_with()


def test_get_db_closes_session_on_exception():
    mock_session = MagicMock(spec=Session)

    with patch(
        "app.core.database.SessionLocal",
        return_value=mock_session,
    ):
        generator = get_db()

        next(generator)

        with pytest.raises(
            RuntimeError,
            match="Simulated request failure",
        ):
            generator.throw(
                RuntimeError(
                    "Simulated request failure"
                )
            )

        mock_session.close.assert_called_once_with()
    