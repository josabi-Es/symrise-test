import os
from pathlib import Path
from urllib.parse import quote_plus

import polars as pl
import psycopg
from dotenv import load_dotenv

load_dotenv(Path(__file__).parents[2] / ".env")

INFRA_SQL = Path(__file__).parents[2] / "sql" / "infra_build.sql"


class PostgresClient:
    def __init__(self):
        # Read settings from env
        self.user = os.environ["POSTGRES_USER"]
        self.password = os.environ["POSTGRES_PASSWORD"]
        self.database = os.environ["POSTGRES_DB"]
        self.port = os.environ["POSTGRES_PORT"]

    @property  # Read as attribute
    def uri(self) -> str:
        # Connection string for ADBC
        password = quote_plus(self.password)
        return (
            f"postgresql://{self.user}:{password}@localhost:{self.port}/{self.database}"
        )

    def connect(self):
        # Open a new connection
        return psycopg.connect(
            host="localhost",
            port=self.port,
            user=self.user,
            password=self.password,
            dbname=self.database,
            connect_timeout=5,  # Fail fast
        )

    def run_file(self, path: Path) -> None:
        # Run SQL file content
        sql = path.read_text(encoding="utf-8")
        with self.connect() as conn:
            conn.execute(sql)

    def init_schemas(self) -> None:
        # Create bronze, silver, gold
        self.run_file(INFRA_SQL)

    def execute(self, query: str, params: tuple | None = None) -> None:
        # Run query, no result
        with self.connect() as conn:
            conn.execute(query, params)

    def fetch_one(self, query: str, params: tuple | None = None):
        # Return first row
        with self.connect() as conn:
            return conn.execute(query, params).fetchone()

    def get_columns(self, schema: str, table: str) -> list[str]:
        # Columns, empty if missing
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
        # Full refresh with key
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
