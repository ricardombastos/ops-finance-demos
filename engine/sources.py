"""Data sources. The same SQL runs on bundled sample data, uploaded CSVs, or Snowflake."""
from __future__ import annotations

import io
import threading
from typing import Protocol

import duckdb
import pandas as pd
import sqlglot

from engine.config import repo_root


class DataSource(Protocol):
    name: str

    def query(self, sql: str) -> pd.DataFrame: ...


class SchemaError(ValueError):
    def __init__(self, table: str, problem: str):
        self.table = table
        super().__init__(f"Table '{table}' {problem}")


class SampleDuckDB:
    name = "Sample data"

    def __init__(self, tables: dict[str, pd.DataFrame]):
        self._con = duckdb.connect(":memory:")
        self._lock = threading.Lock()  # one copy may serve several visitors at once
        self.tables = tables
        for table, frame in tables.items():
            self._con.register(table, frame)

    def query(self, sql: str) -> pd.DataFrame:
        with self._lock:
            return self._con.execute(sql).df()


class CsvUpload(SampleDuckDB):
    name = "CSV upload"

    def __init__(self, files: dict[str, bytes], schema: dict[str, list[str]],
                 reference: dict[str, pd.DataFrame] | None = None):
        """reference: tables of the expected shape (the sample data). A column that is numeric
        there must be numeric in the upload."""
        tables: dict[str, pd.DataFrame] = {}
        for table, columns in schema.items():
            if table not in files:
                raise SchemaError(table, "was not uploaded")
            try:
                frame = pd.read_csv(io.BytesIO(files[table]))
            except Exception as error:  # empty or malformed file
                raise SchemaError(table, "could not be read as CSV") from error
            missing = [column for column in columns if column not in frame.columns]
            if missing:
                raise SchemaError(table, "is missing columns: " + ", ".join(missing))
            if frame.empty:
                raise SchemaError(table, "has no rows")
            expected = (reference or {}).get(table)
            for column in columns:
                if column == "month" or column.endswith("_month") or column.endswith("_date"):
                    parsed = pd.to_datetime(frame[column], errors="coerce", format="mixed")
                    # A date the sample leaves blank (not live yet) may be blank in the upload too.
                    may_be_blank = expected is not None and column in expected and expected[column].isna().any()
                    unread = parsed.isna() & frame[column].notna() if may_be_blank else parsed.isna()
                    if unread.any():
                        raise SchemaError(table, f"has values in column {column} that are not dates")
                    frame[column] = parsed
                elif expected is not None and column in expected and pd.api.types.is_numeric_dtype(expected[column]):
                    numbers = pd.to_numeric(frame[column], errors="coerce")
                    if numbers.isna().any():
                        raise SchemaError(table, f"has values in column {column} that are not numbers")
                    frame[column] = numbers
            tables[table] = frame
        super().__init__(tables)


class SnowflakeSource:
    """Wraps st.connection("snowflake"). Not connected in the public demo."""

    name = "Snowflake"

    def __init__(self, connection):
        self._connection = connection

    def query(self, sql: str) -> pd.DataFrame:
        frame = self._connection.query(sql, ttl=600)
        frame.columns = [str(column).lower() for column in frame.columns]
        return frame


def sql_dir(app: str):
    return repo_root() / "sql" / app


def load_sql(app: str, name: str) -> str:
    return (sql_dir(app) / f"{name}.sql").read_text(encoding="utf-8")


def list_sql(app: str) -> dict[str, str]:
    return {path.stem: path.read_text(encoding="utf-8") for path in sorted(sql_dir(app).glob("*.sql"))}


def check_snowflake_dialect(sql: str) -> None:
    """Raise ValueError unless the SQL parses as Snowflake SQL."""
    try:
        parsed = sqlglot.parse(sql, read="snowflake")
    except Exception as error:
        raise ValueError(f"Not valid Snowflake SQL: {error}") from error
    if not parsed or any(statement is None for statement in parsed):
        raise ValueError("Not valid Snowflake SQL: empty statement")
