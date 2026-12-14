from src.utils.postgresql import PostgresClient


def test_database_is_up():
    # Needs Docker running
    assert PostgresClient().fetch_one("SELECT 1") == (1,)
