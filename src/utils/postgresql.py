import os
from pathlib import Path
from urllib.parse import quote_plus

import polars as pl
import psycopg
from dotenv import load_dotenv

load_dotenv(Path(__file__).parents[2] / ".env")

INFRA_SQL = Path(__file__).parents[2] / "sql" / "infra_build.sql"


class PostgresClient:
    def __init__(self) -> None:
        """Read the database settings from .env."""
        self.user = os.environ["POSTGRES_USER"]
        self.password = os.environ["POSTGRES_PASSWORD"]
        self.database = os.environ["POSTGRES_DB"]
        self.port = os.environ["POSTGRES_PORT"]

    @property  # Read as attribute
    def uri(self) -> str:
        """Return the connection address for Polars."""
        password = quote_plus(self.password)
        return (
            f"postgresql://{self.user}:{password}@localhost:{self.port}/{self.database}"
        )

    def connect(self) -> psycopg.Connection:
        """Open a new database connection."""
        return psycopg.connect(
            host="localhost",
            port=self.port,
            user=self.user,
            password=self.password,
            dbname=self.database,
            connect_timeout=5,  # Fail fast
        )

    def run_file(self, path: Path) -> None:
        """Run all the SQL in one file."""
        sql = path.read_text(encoding="utf-8")
        with self.connect() as conn:
            conn.execute(sql)

    def init_schemas(self) -> None:
        """Create schemas and log tables."""
        self.run_file(INFRA_SQL)

    def execute(self, query: str, params: tuple | None = None) -> None:
        """Run a query that returns nothing."""
        with self.connect() as conn:
            conn.execute(query, params)

    def fetch_one(self, query: str, params: tuple | None = None) -> tuple | None:
        """Run a query and return the first row."""
        with self.connect() as conn:
            return conn.execute(query, params).fetchone()

    def get_columns(self, schema: str, table: str) -> list[str]:
        """Return column names. Empty list if the table is missing."""
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_schema = %s AND table_name = %s",
                (schema, table),
            ).fetchall()
        return [row[0] for row in rows]

    def save_table(
        self, df: pl.DataFrame, schema: str, table: str, primary_key: list[str]
    ) -> None:
        """Replace a table and set its primary key."""
        self.execute(f"DROP TABLE IF EXISTS {schema}.{table} CASCADE")
        df.write_database(f"{schema}.{table}", connection=self.uri, engine="adbc")
        # Fails if key repeats
        self.execute(
            f"ALTER TABLE {schema}.{table} ADD PRIMARY KEY ({', '.join(primary_key)})"
        )


if __name__ == "__main__":
    client = PostgresClient()
    with client.connect() as conn:
        print(conn.execute("SELECT version()").fetchone()[0])
