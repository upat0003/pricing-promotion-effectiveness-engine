-- Intermediate: transaction lines rolled up to the product/store/week grain
-- that promotion, elasticity and margin features are built on.
with txn as (
    select * from {{ ref('stg_transactions') }}
),
costed as (
    select
        t.*,
        c.unit_cost
    from txn t
    asof left join {{ source('raw', 'costs') }} c
        on t.product_id = c.product_id and t.transaction_date >= cast(c.effective_date as date)
)
select
    product_id,
    store_id,
    (date_trunc('week', transaction_date) + interval 6 day)::date as week_ending,
    sum(quantity) as units_sold,
    sum(quantity * unit_price_paid) as revenue,
    sum(quantity * (unit_price_paid - coalesce(unit_cost, 0))) as gross_margin_value,
    sum(case when promotion_id is not null then quantity else 0 end) as promoted_units
from costed
group by 1, 2, 3
