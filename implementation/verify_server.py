from __future__ import annotations

import json

from db import SQLiteAdapter, ValidationError
from init_db import seed_connection


def main() -> None:
    adapter = SQLiteAdapter(":memory:")
    seed_connection(adapter.connect())

    checks = {
        "tool_names": ["search", "insert", "aggregate"],
        "resource_uris": ["schema://database", "schema://table/{table_name}"],
        "search_valid": adapter.search(
            table="students",
            filters=[{"column": "cohort", "op": "=", "value": "A1"}],
            order_by="name",
        ),
        "insert_valid": adapter.insert(
            table="students",
            values={
                "name": "Eva Hoang",
                "cohort": "C3",
                "email": "eva.hoang@example.com",
                "age": 23,
            },
        ),
        "aggregate_valid": adapter.aggregate(
            table="enrollments",
            metric="avg",
            column="score",
            group_by="semester",
        ),
        "schema_database": adapter.get_database_schema(),
        "schema_table_students": adapter.get_table_schema("students"),
    }

    invalid_cases: dict[str, str] = {}
    for name, call in {
        "invalid_table": lambda: adapter.search(table="missing_table"),
        "invalid_column": lambda: adapter.search(table="students", columns=["bad_column"]),
        "invalid_operator": lambda: adapter.search(
            table="students",
            filters=[{"column": "cohort", "op": "contains", "value": "A"}],
        ),
        "invalid_aggregate": lambda: adapter.aggregate(table="students", metric="median"),
        "empty_insert": lambda: adapter.insert(table="students", values={}),
    }.items():
        try:
            call()
        except ValidationError as error:
            invalid_cases[name] = str(error)

    print(json.dumps({"checks": checks, "invalid_cases": invalid_cases}, indent=2))


if __name__ == "__main__":
    main()
