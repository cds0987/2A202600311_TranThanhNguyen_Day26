from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any


class ValidationError(Exception):
    """Raised when a request cannot be safely executed."""


class SQLiteAdapter:
    """SQLite-backed data access layer for the MCP server."""

    SUPPORTED_OPERATORS = {
        "=",
        "!=",
        ">",
        ">=",
        "<",
        "<=",
        "like",
        "in",
    }
    SUPPORTED_METRICS = {"count", "avg", "sum", "min", "max"}

    def __init__(self, db_path: str | Path):
        self.db_path = str(Path(db_path))
        self._memory_connection: sqlite3.Connection | None = None

    def connect(self) -> sqlite3.Connection:
        if self.db_path == ":memory:":
            if self._memory_connection is None:
                self._memory_connection = sqlite3.connect(":memory:")
                self._memory_connection.row_factory = sqlite3.Row
                self._memory_connection.execute("PRAGMA foreign_keys = ON")
            return self._memory_connection

        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def list_tables(self) -> list[str]:
        with self.connect() as connection:
            rows = connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table' AND name NOT LIKE 'sqlite_%'
                ORDER BY name
                """
            ).fetchall()
        return [row["name"] for row in rows]

    def get_table_schema(self, table: str) -> dict[str, Any]:
        table_name = self._validate_table(table)
        with self.connect() as connection:
            pragma_rows = connection.execute(f'PRAGMA table_info("{table_name}")').fetchall()
            fk_rows = connection.execute(f'PRAGMA foreign_key_list("{table_name}")').fetchall()

        foreign_keys: dict[str, list[dict[str, Any]]] = {}
        for row in fk_rows:
            foreign_keys.setdefault(row["from"], []).append(
                {
                    "references_table": row["table"],
                    "references_column": row["to"],
                    "on_update": row["on_update"],
                    "on_delete": row["on_delete"],
                }
            )

        return {
            "table": table_name,
            "columns": [
                {
                    "name": row["name"],
                    "type": row["type"],
                    "notnull": bool(row["notnull"]),
                    "default": row["dflt_value"],
                    "primary_key": bool(row["pk"]),
                    "foreign_keys": foreign_keys.get(row["name"], []),
                }
                for row in pragma_rows
            ],
        }

    def get_database_schema(self) -> dict[str, Any]:
        tables = self.list_tables()
        return {
            "tables": {table: self.get_table_schema(table)["columns"] for table in tables}
        }

    def search(
        self,
        table: str,
        columns: list[str] | None = None,
        filters: list[dict[str, Any]] | None = None,
        limit: int = 20,
        offset: int = 0,
        order_by: str | None = None,
        descending: bool = False,
    ) -> dict[str, Any]:
        table_name = self._validate_table(table)
        if limit < 1 or limit > 100:
            raise ValidationError("limit must be between 1 and 100")
        if offset < 0:
            raise ValidationError("offset must be >= 0")

        selected_columns = self._normalize_columns(table_name, columns)
        select_sql = ", ".join(f'"{column}"' for column in selected_columns)
        where_sql, params = self._build_where_clause(table_name, filters)

        order_sql = ""
        if order_by:
            self._validate_columns(table_name, [order_by])
            direction = "DESC" if descending else "ASC"
            order_sql = f' ORDER BY "{order_by}" {direction}'

        sql = (
            f'SELECT {select_sql} FROM "{table_name}"'
            f"{where_sql}"
            f"{order_sql}"
            " LIMIT ? OFFSET ?"
        )
        query_params = [*params, limit, offset]

        with self.connect() as connection:
            rows = connection.execute(sql, query_params).fetchall()

        return {
            "table": table_name,
            "columns": selected_columns,
            "rows": [dict(row) for row in rows],
            "count": len(rows),
            "limit": limit,
            "offset": offset,
        }

    def insert(self, table: str, values: dict[str, Any]) -> dict[str, Any]:
        table_name = self._validate_table(table)
        if not isinstance(values, dict) or not values:
            raise ValidationError("values must be a non-empty object")

        columns = list(values.keys())
        self._validate_columns(table_name, columns)

        placeholders = ", ".join("?" for _ in columns)
        column_sql = ", ".join(f'"{column}"' for column in columns)
        sql = f'INSERT INTO "{table_name}" ({column_sql}) VALUES ({placeholders})'

        with self.connect() as connection:
            cursor = connection.execute(sql, [values[column] for column in columns])
            connection.commit()
            inserted_id = cursor.lastrowid
            row = connection.execute(
                f'SELECT * FROM "{table_name}" WHERE id = ?',
                [inserted_id],
            ).fetchone()

        return {
            "table": table_name,
            "inserted_id": inserted_id,
            "row": dict(row) if row else values,
        }

    def aggregate(
        self,
        table: str,
        metric: str,
        column: str | None = None,
        filters: list[dict[str, Any]] | None = None,
        group_by: str | list[str] | None = None,
    ) -> dict[str, Any]:
        table_name = self._validate_table(table)
        metric_name = metric.lower()
        if metric_name not in self.SUPPORTED_METRICS:
            raise ValidationError(
                f"metric must be one of {sorted(self.SUPPORTED_METRICS)}"
            )

        target_expression = self._build_metric_target(table_name, metric_name, column)
        group_columns = self._normalize_group_by(table_name, group_by)
        where_sql, params = self._build_where_clause(table_name, filters)

        group_select = ""
        group_sql = ""
        if group_columns:
            group_select = ", ".join(f'"{column_name}"' for column_name in group_columns) + ", "
            group_sql = " GROUP BY " + ", ".join(f'"{column_name}"' for column_name in group_columns)

        sql = (
            f'SELECT {group_select}{metric_name.upper()}({target_expression}) AS value '
            f'FROM "{table_name}"{where_sql}{group_sql}'
        )

        with self.connect() as connection:
            rows = connection.execute(sql, params).fetchall()

        return {
            "table": table_name,
            "metric": metric_name,
            "column": column,
            "group_by": group_columns,
            "rows": [dict(row) for row in rows],
        }

    def _validate_table(self, table: str) -> str:
        if not isinstance(table, str) or not table.strip():
            raise ValidationError("table must be a non-empty string")
        tables = self.list_tables()
        if table not in tables:
            raise ValidationError(f"unknown table: {table}")
        return table

    def _get_column_names(self, table: str) -> list[str]:
        schema = self.get_table_schema(table)
        return [column["name"] for column in schema["columns"]]

    def _validate_columns(self, table: str, columns: list[str]) -> list[str]:
        valid_columns = set(self._get_column_names(table))
        invalid = [column for column in columns if column not in valid_columns]
        if invalid:
            raise ValidationError(f"unknown columns for {table}: {invalid}")
        return columns

    def _normalize_columns(self, table: str, columns: list[str] | None) -> list[str]:
        if columns is None:
            return self._get_column_names(table)
        if not isinstance(columns, list) or not columns:
            raise ValidationError("columns must be a non-empty list when provided")
        return self._validate_columns(table, columns)

    def _normalize_group_by(
        self, table: str, group_by: str | list[str] | None
    ) -> list[str]:
        if group_by is None:
            return []
        group_columns = [group_by] if isinstance(group_by, str) else list(group_by)
        if not group_columns:
            raise ValidationError("group_by cannot be empty")
        return self._validate_columns(table, group_columns)

    def _build_metric_target(self, table: str, metric: str, column: str | None) -> str:
        if metric == "count":
            if column is None:
                return "*"
            self._validate_columns(table, [column])
            return f'"{column}"'

        if column is None:
            raise ValidationError(f"column is required for metric '{metric}'")
        self._validate_columns(table, [column])
        return f'"{column}"'

    def _build_where_clause(
        self, table: str, filters: list[dict[str, Any]] | None
    ) -> tuple[str, list[Any]]:
        if filters is None:
            return "", []
        if not isinstance(filters, list):
            raise ValidationError("filters must be a list of filter objects")

        parts: list[str] = []
        params: list[Any] = []
        for item in filters:
            if not isinstance(item, dict):
                raise ValidationError("each filter must be an object")

            column = item.get("column")
            operator = str(item.get("op", "=")).lower()
            value = item.get("value")

            if column is None:
                raise ValidationError("filter.column is required")
            self._validate_columns(table, [column])
            if operator not in self.SUPPORTED_OPERATORS:
                raise ValidationError(f"unsupported filter operator: {operator}")

            if operator == "in":
                if not isinstance(value, list) or not value:
                    raise ValidationError("operator 'in' requires a non-empty list value")
                placeholders = ", ".join("?" for _ in value)
                parts.append(f'"{column}" IN ({placeholders})')
                params.extend(value)
                continue

            sql_operator = "LIKE" if operator == "like" else operator
            parts.append(f'"{column}" {sql_operator} ?')
            params.append(value)

        if not parts:
            return "", []
        return " WHERE " + " AND ".join(parts), params
