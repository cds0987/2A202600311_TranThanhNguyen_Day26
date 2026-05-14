from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

TESTS_DIR = Path(__file__).resolve().parent
IMPLEMENTATION_DIR = TESTS_DIR.parent
if str(IMPLEMENTATION_DIR) not in sys.path:
    sys.path.insert(0, str(IMPLEMENTATION_DIR))

from db import SQLiteAdapter, ValidationError
from init_db import seed_connection


@pytest.fixture()
def adapter() -> SQLiteAdapter:
    sqlite_adapter = SQLiteAdapter(":memory:")
    seed_connection(sqlite_adapter.connect())
    return sqlite_adapter


def test_list_tables(adapter: SQLiteAdapter) -> None:
    assert adapter.list_tables() == ["courses", "enrollments", "students"]


def test_search_with_filters_ordering_and_pagination(adapter: SQLiteAdapter) -> None:
    result = adapter.search(
        table="students",
        filters=[{"column": "cohort", "op": "=", "value": "A1"}],
        columns=["name", "cohort"],
        order_by="name",
        limit=1,
        offset=0,
    )
    assert result["count"] == 1
    assert result["rows"][0] == {"name": "Alice Nguyen", "cohort": "A1"}


def test_insert_returns_inserted_row(adapter: SQLiteAdapter) -> None:
    result = adapter.insert(
        table="students",
        values={
            "name": "Fiona Vu",
            "cohort": "C1",
            "email": "fiona.vu@example.com",
            "age": 24,
        },
    )
    assert result["row"]["name"] == "Fiona Vu"
    assert result["row"]["id"] > 0


def test_aggregate_avg_grouped(adapter: SQLiteAdapter) -> None:
    result = adapter.aggregate(
        table="enrollments",
        metric="avg",
        column="score",
        group_by="semester",
    )
    assert result["rows"] == [{"semester": "2026-Spring", "value": 85.58333333333333}]


def test_database_schema_contains_all_tables(adapter: SQLiteAdapter) -> None:
    schema = adapter.get_database_schema()
    assert set(schema["tables"]) == {"students", "courses", "enrollments"}


def test_table_schema_contains_foreign_keys(adapter: SQLiteAdapter) -> None:
    schema = adapter.get_table_schema("enrollments")
    by_name = {column["name"]: column for column in schema["columns"]}
    assert by_name["student_id"]["foreign_keys"][0]["references_table"] == "students"


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"table": "missing"}, "unknown table"),
        ({"table": "students", "columns": ["bad_column"]}, "unknown columns"),
        (
            {
                "table": "students",
                "filters": [{"column": "cohort", "op": "contains", "value": "A"}],
            },
            "unsupported filter operator",
        ),
    ],
)
def test_search_rejects_invalid_requests(
    adapter: SQLiteAdapter, kwargs: dict[str, object], message: str
) -> None:
    with pytest.raises(ValidationError, match=message):
        adapter.search(**kwargs)


def test_insert_rejects_empty_values(adapter: SQLiteAdapter) -> None:
    with pytest.raises(ValidationError, match="non-empty object"):
        adapter.insert("students", {})


def test_aggregate_rejects_invalid_metric(adapter: SQLiteAdapter) -> None:
    with pytest.raises(ValidationError, match="metric must be one of"):
        adapter.aggregate("students", "median")


def test_schema_is_json_serializable(adapter: SQLiteAdapter) -> None:
    payload = json.dumps(adapter.get_database_schema())
    assert "students" in payload
