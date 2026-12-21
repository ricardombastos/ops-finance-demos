import pandas as pd
import pytest

from engine.config import repo_root
from engine.sources import (
    CsvUpload,
    SampleDuckDB,
    SchemaError,
    SnowflakeSource,
    check_snowflake_dialect,
)


def test_sample_query():
    src = SampleDuckDB({"t": pd.DataFrame({"a": [1, 2, 3]})})
    assert src.query("SELECT SUM(a) AS s FROM t")["s"].iloc[0] == 6
    assert src.name == "Sample data"


def test_csv_roundtrip():
    src = CsvUpload({"t": b"a,b\n1,2\n"}, {"t": ["a", "b"]})
    assert len(src.query("SELECT * FROM t")) == 1


def test_csv_missing_columns_message():
    with pytest.raises(SchemaError) as err:
        CsvUpload({"t": b"a,b\n1,2\n"}, {"t": ["a", "b", "c"]})
    assert str(err.value) == "Table 't' is missing columns: c"


def test_csv_empty_table():
    with pytest.raises(SchemaError) as err:
        CsvUpload({"t": b"a,b\n"}, {"t": ["a", "b"]})
    assert str(err.value) == "Table 't' has no rows"


def test_csv_missing_file():
    with pytest.raises(SchemaError) as err:
        CsvUpload({}, {"t": ["a"]})
    assert str(err.value) == "Table 't' was not uploaded"


def test_csv_unreadable_bytes():
    with pytest.raises(SchemaError) as err:
        CsvUpload({"t": b""}, {"t": ["a"]})
    assert str(err.value) == "Table 't' could not be read as CSV"


def test_snowflake_source_uses_connection():
    class Fake:
        def query(self, sql, ttl=None):
            self.seen = (sql, ttl)
            return pd.DataFrame({"x": [1]})

    fake = Fake()
    out = SnowflakeSource(fake).query("SELECT 1 AS x")
    assert out["x"].iloc[0] == 1
    assert fake.seen == ("SELECT 1 AS x", 600)


def test_dialect_check_rejects_broken_sql():
    with pytest.raises(ValueError):
        check_snowflake_dialect("SELEC FROM WHERE")


def test_all_sql_parses_as_snowflake():
    files = sorted((repo_root() / "sql").glob("*/*.sql"))
    if not files:
        pytest.skip("no SQL files yet")
    for path in files:
        check_snowflake_dialect(path.read_text(encoding="utf-8"))


def _csv(text: str) -> bytes:
    return text.encode()


def test_csv_unreadable_dates_name_the_table_and_column():
    from engine.sources import CsvUpload, SchemaError

    with pytest.raises(SchemaError) as error:
        CsvUpload({"t": _csv("month,value\nnot a date,1\n2026-01-31,2\n")}, {"t": ["month", "value"]})
    assert "t" in str(error.value) and "month" in str(error.value) and "date" in str(error.value)


def test_csv_text_in_a_number_column_names_the_table_and_column():
    import pandas as pd

    from engine.sources import CsvUpload, SchemaError

    reference = {"t": pd.DataFrame({"month": pd.to_datetime(["2026-01-31"]), "value": [1.5], "team": ["a"]})}
    schema = {"t": ["month", "value", "team"]}
    with pytest.raises(SchemaError) as error:
        CsvUpload({"t": _csv("month,value,team\n2026-01-31,lots,a\n")}, schema, reference=reference)
    assert "t" in str(error.value) and "value" in str(error.value) and "number" in str(error.value)
    ok = CsvUpload({"t": _csv("month,value,team\n2026-01-31,3,a\n")}, schema, reference=reference)
    assert float(ok.query("SELECT SUM(value) AS v FROM t")["v"][0]) == 3.0
