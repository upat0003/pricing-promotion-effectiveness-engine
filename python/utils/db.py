"""DuckDB connection helpers.

DuckDB stands in for the Fabric Warehouse / Lakehouse SQL endpoint that this
solution would use in production. Bronze, silver and gold layers are all
materialised as tables inside a single local DuckDB file so the whole
Medallion pipeline runs reproducibly offline.
"""
from __future__ import annotations

from pathlib import Path

import duckdb

from python.utils.config import get_path


def get_connection(read_only: bool = False) -> duckdb.DuckDBPyConnection:
    """Return a connection to the project's DuckDB warehouse file."""
    db_path: Path = get_path("warehouse_db")
    db_path.parent.mkdir(parents=True, exist_ok=True)
    return duckdb.connect(str(db_path), read_only=read_only)


def run_sql_file(con: duckdb.DuckDBPyConnection, sql_path: Path) -> None:
    """Execute a .sql file that may contain multiple ';'-separated statements."""
    sql_text = sql_path.read_text(encoding="utf-8")
    con.execute(sql_text)


def table_exists(con: duckdb.DuckDBPyConnection, table_name: str) -> bool:
    result = con.execute(
        "select count(*) from information_schema.tables where table_name = ?",
        [table_name],
    ).fetchone()
    return bool(result and result[0] > 0)
