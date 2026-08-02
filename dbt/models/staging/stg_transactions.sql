-- Staging: typed, conformed transaction lines. Mirrors sql/silver/01_cleaned_conformed.sql's
-- silver_transactions logic so the dbt lineage graph and the hand-written
-- Medallion SQL never diverge on business rules.
with source as (
    select * from {{ source('raw', 'transactions') }}
),
deduped as (
    select *,
        row_number() over (
            partition by transaction_id, store_id, product_id, quantity, unit_price_paid, transaction_date
            order by transaction_id
        ) as dup_rank
    from source
)
select
    transaction_id,
    basket_id,
    cast(transaction_date as date) as transaction_date,
    store_id,
    customer_id,
    product_id,
    quantity,
    unit_price_paid,
    promotion_id,
    markdown_id,
    case
        when upper(trim(channel)) in ('IN_STORE', 'IN STORE') then 'In Store'
        when upper(trim(channel)) = 'ONLINE' then 'Online'
        else trim(channel)
    end as channel
from deduped
where dup_rank = 1
  and unit_price_paid > 0
