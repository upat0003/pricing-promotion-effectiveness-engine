-- Silver layer: cleaning, conformance and data-quality enforcement.
-- Rules applied here map 1:1 to governance/data_quality_rules.yml so the
-- rule catalogue and the executable SQL never drift apart. Records that
-- fail a hard rule are excluded from the conformed table and captured in
-- silver_data_quality_exceptions for audit and reconciliation reporting,
-- rather than silently dropped.

create or replace view silver_categories as
    select
        trim(category_id) as category_id,
        trim(category_name) as category_name,
        trim(department) as department,
        trim(category_manager) as category_manager,
        target_margin_pct
    from bronze_categories;

create or replace view silver_products as
    with deduped as (
        select *,
               row_number() over (partition by sku order by product_id) as sku_rank
        from bronze_products
    )
    select
        product_id,
        sku,
        trim(product_name) as product_name,
        category_id,
        coalesce(nullif(trim(brand), ''), 'Unknown Brand') as brand,
        pack_size,
        base_list_price,
        base_unit_cost,
        cast(launch_date as date) as launch_date,
        status,
        (sku_rank > 1) as is_duplicate_sku
    from deduped;

create or replace view silver_stores as
    select
        store_id, trim(store_name) as store_name, upper(trim(region)) as region,
        city, format, size_sqm, urban_rural, price_zone_multiplier,
        cast(opened_date as date) as opened_date
    from bronze_stores;

create or replace view silver_customers as
    select
        customer_id,
        coalesce(nullif(trim(loyalty_tier), ''), 'None') as loyalty_tier,
        upper(trim(region)) as region,
        coalesce(nullif(trim(age_band), ''), 'Unknown') as age_band,
        email_opt_in,
        cast(join_date as date) as join_date,
        churned_flag
    from bronze_customers;

create or replace view silver_costs as
    select product_id, cast(effective_date as date) as effective_date, unit_cost, cost_type, supplier_id
    from bronze_costs
    where unit_cost is not null and unit_cost > 0;

create or replace view silver_prices as
    select
        product_id, cast(effective_date as date) as effective_date, list_price,
        upper(trim(currency)) as currency, price_change_reason
    from bronze_prices
    where list_price is not null and list_price > 0;

create or replace view silver_promotions as
    select
        promotion_id, product_id, category_id, trim(promotion_name) as promotion_name,
        promo_type, cast(start_date as date) as start_date, cast(end_date as date) as end_date,
        discount_depth_pct, funding_source, approval_status, requested_by, approved_by,
        is_targeted_campaign,
        (approval_status = 'Approved') as is_live
    from bronze_promotions;

create or replace view silver_markdowns as
    select markdown_id, product_id, store_id, cast(start_date as date) as start_date,
           cast(end_date as date) as end_date, markdown_pct, reason
    from bronze_markdowns;

-- competitor_prices arrives with two date formats (ISO and DD/MM/YYYY) and a
-- small number of planted negative-price extract errors.
create or replace view silver_competitor_prices as
    select
        product_id, competitor_name,
        coalesce(
            try_strptime(observed_date, '%Y-%m-%d'),
            try_strptime(observed_date, '%d/%m/%Y')
        )::date as observed_date,
        try_cast(competitor_price as double) as competitor_price
    from bronze_competitor_prices
    where try_cast(competitor_price as double) is not null and try_cast(competitor_price as double) > 0;

create or replace view silver_inventory as
    select product_id, store_id, cast(week_ending as date) as week_ending,
           on_hand_units, stockout_flag
    from bronze_inventory
    where on_hand_units is not null;

-- Transactions: drop exact duplicates, exclude non-positive price errors and
-- orphaned product references, normalise channel labels.
create or replace view silver_transactions as
    with deduped as (
        select *, row_number() over (
            partition by transaction_id, store_id, product_id, quantity, unit_price_paid, transaction_date
            order by transaction_id
        ) as dup_rank
        from bronze_transactions
    )
    select
        d.transaction_id, d.basket_id, cast(d.transaction_date as date) as transaction_date,
        d.store_id, d.customer_id, d.product_id, d.quantity, d.unit_price_paid,
        d.promotion_id, d.markdown_id,
        case
            when upper(trim(d.channel)) in ('IN_STORE', 'IN STORE') then 'In Store'
            when upper(trim(d.channel)) = 'ONLINE' then 'Online'
            else trim(d.channel)
        end as channel
    from deduped d
    where d.dup_rank = 1
      and d.unit_price_paid > 0
      and d.product_id in (select product_id from bronze_products);

create or replace view silver_campaign_exposure as
    select * from bronze_campaign_exposure;

create or replace view silver_coupons as
    select coupon_id, promotion_id, campaign_id, customer_id,
           cast(issued_date as date) as issued_date, discount_value, redeemed_flag,
           cast(redeemed_date as date) as redeemed_date
    from bronze_coupons;

create or replace view silver_sales_outcomes as
    select product_id, store_id, cast(week_ending as date) as week_ending,
           units_sold, revenue, source_system
    from bronze_sales_outcomes;

create or replace view silver_margins as
    select product_id, store_id, cast(week_ending as date) as week_ending,
           gross_margin_value, gross_margin_pct, source_system
    from bronze_margins;

-- Data-quality exception ledger: every record a hard rule rejected, with the
-- rule that rejected it, for governance/data_quality_rules.yml traceability.
create or replace table silver_data_quality_exceptions as
    select 'transactions' as source_table, transaction_id as record_id,
           'non_positive_unit_price' as rule_name, cast(unit_price_paid as varchar) as observed_value
    from bronze_transactions where unit_price_paid <= 0
    union all
    select 'transactions', transaction_id, 'orphan_product_id', product_id
    from bronze_transactions where product_id not in (select product_id from bronze_products)
    union all
    select 'competitor_prices', product_id || '|' || competitor_name || '|' || observed_date, 'non_positive_competitor_price',
           cast(competitor_price as varchar)
    from bronze_competitor_prices where try_cast(competitor_price as double) <= 0
    union all
    select 'costs', product_id || '|' || effective_date, 'missing_unit_cost', 'null'
    from bronze_costs where unit_cost is null
    union all
    select 'products', product_id, 'duplicate_sku', sku
    from (
        select product_id, sku, row_number() over (partition by sku order by product_id) as rn
        from bronze_products
    ) where rn > 1;
