-- Gold layer: transaction-grain and weekly-grain fact tables.
-- Cost is resolved as-of the transaction date via ASOF JOIN so margin
-- reflects the cost that was actually in effect, not today's cost.

create or replace table fact_transactions as
    select
        t.transaction_id, t.basket_id, t.transaction_date, t.store_id, t.customer_id,
        t.product_id, t.quantity, t.unit_price_paid, t.promotion_id, t.markdown_id, t.channel,
        c.unit_cost,
        round(t.quantity * t.unit_price_paid, 2) as revenue,
        round(t.quantity * (t.unit_price_paid - coalesce(c.unit_cost, 0)), 2) as gross_margin_value,
        case when t.unit_price_paid > 0 then round((t.unit_price_paid - coalesce(c.unit_cost, 0)) / t.unit_price_paid, 4) end as gross_margin_pct,
        (t.promotion_id is not null) as is_promoted,
        (t.markdown_id is not null) as is_markdown
    from silver_transactions t
    asof left join silver_costs c
        on t.product_id = c.product_id and t.transaction_date >= c.effective_date;

create or replace table fact_weekly_product_store as
    select
        product_id, store_id,
        (date_trunc('week', transaction_date) + interval 6 day)::date as week_ending,
        sum(quantity) as units_sold,
        sum(revenue) as revenue,
        sum(gross_margin_value) as gross_margin_value,
        sum(case when is_promoted then quantity else 0 end) as promoted_units,
        sum(case when is_markdown then quantity else 0 end) as markdown_units,
        count(distinct transaction_id) as transaction_count,
        count(distinct customer_id) as distinct_customers
    from fact_transactions
    group by 1, 2, 3;

-- Reconciliation between the transactional truth (fact_weekly_product_store)
-- and the independently-sourced finance/POS-extract feeds. This is the
-- executable control behind governance/data_quality_rules.yml's
-- reconciliation checks: a variance beyond tolerance should be investigated
-- before the numbers are trusted in a dashboard.
create or replace table fact_reconciliation as
    select
        f.product_id, f.store_id, f.week_ending,
        f.units_sold as pos_transaction_units,
        s.units_sold as pos_extract_units,
        round(abs(f.units_sold - s.units_sold) / nullif(f.units_sold, 0), 4) as units_variance_pct,
        f.gross_margin_value as computed_margin_value,
        m.gross_margin_value as finance_reported_margin_value,
        round(abs(f.gross_margin_value - m.gross_margin_value) / nullif(abs(f.gross_margin_value), 0), 4) as margin_variance_pct,
        (abs(f.units_sold - s.units_sold) / nullif(f.units_sold, 0)) > 0.05 as units_reconciliation_breach,
        (abs(f.gross_margin_value - m.gross_margin_value) / nullif(abs(f.gross_margin_value), 0)) > 0.05 as margin_reconciliation_breach
    from fact_weekly_product_store f
    left join silver_sales_outcomes s on f.product_id = s.product_id and f.store_id = s.store_id and f.week_ending = s.week_ending
    left join silver_margins m on f.product_id = m.product_id and f.store_id = m.store_id and f.week_ending = m.week_ending;
