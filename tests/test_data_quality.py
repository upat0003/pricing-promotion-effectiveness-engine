"""Validates the data-quality rule catalogue is well-formed and exercises
the silver-layer conformance SQL directly against a tiny in-memory fixture,
independent of the full synthetic data generator.
"""

import duckdb
import yaml

from python.utils.config import REPO_ROOT


def test_data_quality_rules_yaml_is_well_formed():
    path = REPO_ROOT / "governance" / "data_quality_rules.yml"
    spec = yaml.safe_load(path.read_text())
    assert "rules" in spec and len(spec["rules"]) >= 10
    for rule in spec["rules"]:
        assert rule["id"].startswith("DQ-")
        assert rule["severity"] in {"low", "medium", "high"}
        assert "description" in rule and len(rule["description"]) > 5


def test_silver_transactions_excludes_non_positive_price_and_orphan_product():
    con = duckdb.connect(":memory:")
    con.execute("""
        create table bronze_products as select * from (values
            ('PRD-001', 'SKU1'), ('PRD-002', 'SKU2')
        ) as t(product_id, sku)
    """)
    con.execute("""
        create table bronze_transactions as select * from (values
            ('TXN-1', 'BSK-1', '2025-01-01', 'STR-1', 'CUS-1', 'PRD-001', 2, 10.0, NULL, NULL, 'In Store'),
            ('TXN-2', 'BSK-2', '2025-01-01', 'STR-1', 'CUS-1', 'PRD-001', 1, -5.0, NULL, NULL, 'Online'),
            ('TXN-3', 'BSK-3', '2025-01-01', 'STR-1', 'CUS-1', 'PRD-999', 1, 8.0, NULL, NULL, 'in_store')
        ) as t(transaction_id, basket_id, transaction_date, store_id, customer_id, product_id,
               quantity, unit_price_paid, promotion_id, markdown_id, channel)
    """)

    silver_sql = """
    create or replace view silver_transactions as
        with deduped as (
            select *, row_number() over (
                partition by transaction_id, store_id, product_id, quantity, unit_price_paid, transaction_date
                order by transaction_id
            ) as dup_rank
            from bronze_transactions
        )
        select d.transaction_id, d.product_id, d.unit_price_paid,
            case
                when upper(trim(d.channel)) in ('IN_STORE', 'IN STORE') then 'In Store'
                when upper(trim(d.channel)) = 'ONLINE' then 'Online'
                else trim(d.channel)
            end as channel
        from deduped d
        where d.dup_rank = 1
          and d.unit_price_paid > 0
          and d.product_id in (select product_id from bronze_products);
    """
    con.execute(silver_sql)
    result = con.execute("select * from silver_transactions order by transaction_id").fetchdf()

    assert len(result) == 1
    assert result.iloc[0]["transaction_id"] == "TXN-1"
    assert result.iloc[0]["channel"] == "In Store"
