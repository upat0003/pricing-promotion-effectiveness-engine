-- Mart: the same weekly product/store fact used across the AI layer and
-- the Power BI semantic model, exposed as a dbt-managed table so BI tools
-- can point at either the dbt build or the Python-orchestrated DuckDB
-- warehouse interchangeably.
select
    product_id,
    store_id,
    week_ending,
    units_sold,
    revenue,
    gross_margin_value,
    {{ safe_divide('gross_margin_value', 'revenue') }} as gross_margin_pct,
    promoted_units
from {{ ref('int_weekly_product_store') }}
