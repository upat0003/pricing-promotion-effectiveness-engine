"""Build the bronze -> silver -> gold DuckDB warehouse from raw synthetic data.

DuckDB stands in for the Fabric Warehouse/Lakehouse SQL endpoint this
solution would target in production. Each layer is a plain .sql file under
sql/{bronze,silver,gold}/ so the transformation logic reviews the same way
Fabric pipelines or dbt models would - no logic is hidden inside Python.
"""
from __future__ import annotations

from pathlib import Path

from python.utils.config import REPO_ROOT, get_path
from python.utils.db import get_connection
from python.utils.logging_setup import get_logger

logger = get_logger("transformation.build_warehouse")

SQL_DIRS = ["sql/bronze", "sql/silver", "sql/gold"]


def _run_sql_dir(con, sql_dir: Path, raw_dir: Path) -> None:
    for sql_file in sorted(sql_dir.glob("*.sql")):
        text = sql_file.read_text(encoding="utf-8").replace("{{raw_dir}}", str(raw_dir).replace("\\", "/"))
        logger.info("Executing %s", sql_file.relative_to(REPO_ROOT))
        con.execute(text)


def build(rebuild: bool = True) -> dict:
    raw_dir = get_path("raw")
    con = get_connection()
    try:
        for sql_dir_name in SQL_DIRS:
            _run_sql_dir(con, REPO_ROOT / sql_dir_name, raw_dir)

        summary = {}
        for table in ["dim_product", "dim_store", "dim_customer", "dim_promotion", "dim_date",
                      "fact_transactions", "fact_weekly_product_store", "fact_reconciliation",
                      "silver_data_quality_exceptions"]:
            summary[table] = con.execute(f"select count(*) from {table}").fetchone()[0]
        logger.info("Warehouse build complete: %s", summary)
        return summary
    finally:
        con.close()


if __name__ == "__main__":
    build()
