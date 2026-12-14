import psycopg
import pytest

from src.utils.postgresql import PostgresClient


def test_database_is_up():
    # Needs Docker running
    assert PostgresClient().fetch_one("SELECT 1") == (1,)


def test_wrong_password_fails():
    client = PostgresClient()
    client.password = "wrong_password"
    with pytest.raises(psycopg.OperationalError, match="password authentication"):
        client.connect()


def test_wrong_port_fails():
    client = PostgresClient()
    client.port = "1"  # Nothing listens here
    with pytest.raises(psycopg.OperationalError):
        client.connect()
